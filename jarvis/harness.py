"""DeepSeek Harness (dsh) Core Runtime for J.A.R.V.I.S.

Provides modular DeepSeek Harness parity:
- 4 Runtime Modes: Standard, PTC (Programmatic Tool Calling), Minimal, Creator
- 3 Sandbox Policies: read_only, workspace_write, full_access
- Composable Plugin Registry (toggleable tool groups)
- Append-only SQLite Session & Trajectory Store (resume, fork, search, export, compact)
- Live Telemetry (turns, tok/s, cache hit %, elapsed)
- Watchdog (loop & failure drift detection)
- Background Task Scheduler
- MCP Client Bridge (Streamable HTTP & stdio JSON-RPC)
"""

from __future__ import annotations

import contextlib
import json
import sqlite3
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

HARNESS_MODES: Dict[str, Dict[str, str]] = {
    "standard": {
        "label": "Standard",
        "desc": "Full tool & skill catalog for daily coding, desktop, and research tasks.",
    },
    "ptc": {
        "label": "PTC (Code)",
        "desc": "Programmatic Tool Calling: batch file/grep/shell ops in Python for high speed & low tokens.",
    },
    "minimal": {
        "label": "Minimal",
        "desc": "Ultra-light preset (shell + file read/edit + screen) for fast local/benchmark runs.",
    },
    "creator": {
        "label": "Creator",
        "desc": "Self-inspecting mode with skill/plugin authoring and runtime diagnostics.",
    },
}

SANDBOX_POLICIES: Dict[str, Dict[str, str]] = {
    "read_only": {
        "label": "Read Only",
        "desc": "Inspect files and run read-only checks; blocks writes, deletes, and mutating commands.",
    },
    "workspace_write": {
        "label": "Workspace Write",
        "desc": "Allow edits and commands scoped to mounted workspace folders.",
    },
    "full_access": {
        "label": "Full Access",
        "desc": "Broad PC & filesystem access (respects confirmation & password rules).",
    },
}

HARNESS_PLUGINS: Dict[str, Dict[str, Any]] = {
    "filesystem": {
        "label": "Filesystem & Editor",
        "tools": [
            "list_files",
            "search_files",
            "read_file",
            "write_file",
            "edit_file",
            "open_file",
            "delete_file",
            "move_file",
            "grep_search",
            "glob_files",
            "explorer_find_and_inspect",
        ],
    },
    "terminal": {
        "label": "Terminal & PTC",
        "tools": ["run_shell", "run_python_ptc"],
    },
    "web": {
        "label": "Web & Search",
        "tools": ["search_web", "fetch_webpage", "open_website"],
    },
    "computer_use": {
        "label": "Computer Use (CUA)",
        "tools": [
            "capture_screen",
            "wait_seconds",
            "launch_app",
            "move_mouse",
            "click_mouse",
            "drag_mouse",
            "type_text",
            "press_hotkey",
            "scroll_screen",
        ],
    },
    "memory": {
        "label": "Memory & Plan",
        "tools": [
            "save_memory",
            "update_task_memory",
            "clear_task_memory",
            "load_skill",
            "update_task_plan",
        ],
    },
    "google_workspace": {
        "label": "Gmail & Calendar",
        "tools": ["check_gmail", "check_google_calendar"],
    },
    "subagents": {
        "label": "Subagents & Comms",
        "tools": ["spawn_subagent", "send_external_action"],
    },
    "scheduler": {
        "label": "Scheduler & Cron",
        "tools": ["schedule_task", "list_schedules", "cancel_schedule"],
    },
    "mcp": {
        "label": "MCP Client Bridge",
        "tools": ["mcp_list_tools", "mcp_call"],
    },
    "creator": {
        "label": "Creator & Runtime",
        "tools": ["create_skill_plugin", "inspect_harness_runtime"],
    },
}

MUTATING_TOOLS = {
    "write_file",
    "edit_file",
    "delete_file",
    "move_file",
    "create_skill_plugin",
}

MINIMAL_TOOLS = {
    "run_shell",
    "read_file",
    "edit_file",
    "list_files",
    "grep_search",
    "glob_files",
    "capture_screen",
    "wait_seconds",
    "update_task_plan",
}

READ_ONLY_SHELL_BLOCKLIST = (
    "rm ",
    "del ",
    "rmdir",
    "mv ",
    "move ",
    "cp ",
    "copy ",
    "mkdir",
    "touch ",
    "chmod ",
    "chown ",
    "git commit",
    "git push",
    "git reset",
    "git checkout",
    "pip install",
    "npm install",
    "format ",
    "reg add",
    "reg delete",
    ">",
    ">>",
)


def is_tool_enabled(
    tool_name: str,
    harness_mode: str = "standard",
    disabled_plugins: Optional[List[str]] = None,
) -> bool:
    """Return True if a tool should be exposed under the active Harness mode and plugin config."""
    mode = (harness_mode or "standard").lower()
    disabled = set(disabled_plugins or [])

    for pid, meta in HARNESS_PLUGINS.items():
        if pid in disabled and tool_name in meta["tools"]:
            return False

    if mode == "minimal":
        return tool_name in MINIMAL_TOOLS

    if tool_name in ("create_skill_plugin", "inspect_harness_runtime") and mode != "creator":
        return False

    if tool_name == "run_python_ptc" and mode not in ("ptc", "creator"):
        return False

    return True


def check_sandbox_permission(
    tool_name: str,
    args: Dict[str, Any],
    sandbox_policy: str = "workspace_write",
) -> Tuple[bool, str]:
    """Enforce DeepSeek Harness sandbox policy on tool calls."""
    policy = (sandbox_policy or "workspace_write").lower()
    if policy == "read_only":
        if tool_name in MUTATING_TOOLS:
            return False, f"Blocked by Read-Only sandbox policy: '{tool_name}' cannot modify files."
        if tool_name == "run_shell":
            cmd = f" {str(args.get('command', '')).lower()} "
            for tok in READ_ONLY_SHELL_BLOCKLIST:
                if tok in cmd:
                    return False, f"Blocked by Read-Only sandbox policy: shell command contains '{tok.strip()}'."
        if tool_name == "run_python_ptc":
            code = str(args.get("code", ""))
            if any(k in code for k in ("write_file(", ".write_text(", ".write_bytes(", "os.remove(", "shutil.rmtree(")):
                return False, "Blocked by Read-Only sandbox policy: PTC script attempts file writes."
    return True, ""


# ---------------------------------------------------------------------------
# Live Telemetry
# ---------------------------------------------------------------------------

@dataclass
class HarnessTelemetry:
    turns: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    last_duration_sec: float = 0.0
    total_duration_sec: float = 0.0
    last_tok_per_sec: float = 0.0

    def record(
        self,
        prompt_tokens: int,
        completion_tokens: int,
        cached_tokens: int,
        duration_sec: float,
    ) -> None:
        self.turns += 1
        self.prompt_tokens += max(0, int(prompt_tokens))
        self.completion_tokens += max(0, int(completion_tokens))
        self.cached_tokens += max(0, int(cached_tokens))
        self.last_duration_sec = max(0.01, float(duration_sec))
        self.total_duration_sec += self.last_duration_sec
        if completion_tokens > 0:
            self.last_tok_per_sec = completion_tokens / self.last_duration_sec

    @property
    def cache_hit_pct(self) -> float:
        if self.prompt_tokens <= 0:
            return 0.0
        return min(100.0, (self.cached_tokens / self.prompt_tokens) * 100.0)

    def format_summary(self) -> str:
        return (
            f"TURN {self.turns} • {self.last_tok_per_sec:.1f} tok/s • "
            f"CACHE {self.cache_hit_pct:.0f}% • {self.last_duration_sec:.1f}s"
        )


# ---------------------------------------------------------------------------
# Watchdog (Loop & Failure Drift Detector)
# ---------------------------------------------------------------------------

class HarnessWatchdog:
    """Detects stuck tool loops or consecutive failures and injects intervention hints."""

    def __init__(self, max_repeat: int = 3, max_errors: int = 3) -> None:
        self.max_repeat = max_repeat
        self.max_errors = max_errors
        self._sigs: List[str] = []
        self._consec_errors: int = 0

    def reset(self) -> None:
        self._sigs.clear()
        self._consec_errors = 0

    def observe(self, tool_name: str, args: Dict[str, Any], result: str) -> Optional[str]:
        sig = f"{tool_name}:{json.dumps(args, sort_keys=True, ensure_ascii=False)}"
        self._sigs.append(sig)
        if len(self._sigs) > 12:
            self._sigs.pop(0)

        low = (result or "").lower()
        is_err = any(k in low[:140] for k in ("error", "blocked", "failed", "not found", "denied", "exception"))
        self._consec_errors = (self._consec_errors + 1) if is_err else 0

        if self._sigs.count(sig) >= self.max_repeat:
            return (
                f"[WATCHDOG] Detected repeated identical call to '{tool_name}'. "
                "Stop repeating the same arguments; inspect the workspace/error or try a different strategy."
            )
        if self._consec_errors >= self.max_errors:
            return (
                f"[WATCHDOG] {self._consec_errors} consecutive tool errors detected. "
                "Pause, read the exact error output, verify paths/permissions, and adjust your approach."
            )
        return None


# ---------------------------------------------------------------------------
# Append-Only SQLite Session & Trajectory Store
# ---------------------------------------------------------------------------

class SessionStore:
    """Append-only event log supporting resume, fork, search, export, compact, and trajectory view."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        if db_path is None:
            db_path = Path.home() / ".jarvis_ai" / "sessions.db"
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS sessions (
                        id TEXT PRIMARY KEY,
                        title TEXT NOT NULL,
                        mode TEXT NOT NULL DEFAULT 'standard',
                        workspace TEXT NOT NULL DEFAULT '',
                        parent_session_id TEXT NOT NULL DEFAULT '',
                        created_at REAL NOT NULL,
                        updated_at REAL NOT NULL
                    )
                    """
                )
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        ts REAL NOT NULL,
                        event_type TEXT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        tool_name TEXT NOT NULL DEFAULT '',
                        tool_args TEXT NOT NULL DEFAULT '',
                        tool_result TEXT NOT NULL DEFAULT '',
                        duration_ms INTEGER NOT NULL DEFAULT 0,
                        tokens_in INTEGER NOT NULL DEFAULT 0,
                        tokens_out INTEGER NOT NULL DEFAULT 0,
                        cached_tokens INTEGER NOT NULL DEFAULT 0
                    )
                    """
                )
                conn.execute("CREATE INDEX IF NOT EXISTS idx_events_sess ON events(session_id, id)")
                conn.commit()
            finally:
                conn.close()

    def create_session(
        self,
        title: str = "New Session",
        mode: str = "standard",
        workspace: str = "",
        parent_session_id: str = "",
    ) -> str:
        sid = uuid.uuid4().hex[:12]
        now = time.time()
        with self._lock, contextlib.closing(self._connect()) as conn:
            conn.execute(
                "INSERT INTO sessions(id, title, mode, workspace, parent_session_id, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                (sid, title[:120] or "New Session", mode, workspace, parent_session_id, now, now),
            )
            conn.commit()
        return sid

    def ensure_session(self, session_id: str = "", mode: str = "standard", workspace: str = "") -> str:
        if session_id:
            with self._lock, contextlib.closing(self._connect()) as conn:
                row = conn.execute("SELECT id FROM sessions WHERE id=?", (session_id,)).fetchone()
                if row:
                    return str(row["id"])
        return self.create_session(title="Session " + time.strftime("%m-%d %H:%M"), mode=mode, workspace=workspace)

    def append_event(
        self,
        session_id: str,
        event_type: str,
        role: str,
        content: str,
        tool_name: str = "",
        tool_args: Optional[Dict[str, Any]] = None,
        tool_result: str = "",
        duration_ms: int = 0,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cached_tokens: int = 0,
    ) -> int:
        now = time.time()
        args_str = json.dumps(tool_args, ensure_ascii=False) if tool_args else ""
        with self._lock, contextlib.closing(self._connect()) as conn:
            cur = conn.execute(
                """
                INSERT INTO events(
                    session_id, ts, event_type, role, content, tool_name, tool_args,
                    tool_result, duration_ms, tokens_in, tokens_out, cached_tokens
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    session_id,
                    now,
                    event_type,
                    role,
                    content,
                    tool_name,
                    args_str,
                    tool_result[:4000],
                    int(duration_ms),
                    int(tokens_in),
                    int(tokens_out),
                    int(cached_tokens),
                ),
            )
            conn.execute("UPDATE sessions SET updated_at=? WHERE id=?", (now, session_id))
            if event_type == "message" and role == "user" and content.strip():
                row = conn.execute("SELECT title FROM sessions WHERE id=?", (session_id,)).fetchone()
                if row and (row["title"].startswith("Session ") or row["title"] == "New Session"):
                    conn.execute(
                        "UPDATE sessions SET title=? WHERE id=?",
                        (content.strip().replace("\n", " ")[:60], session_id),
                    )
            conn.commit()
            return int(cur.lastrowid or 0)

    def list_sessions(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._lock, contextlib.closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT s.*, COUNT(e.id) AS event_count
                FROM sessions s LEFT JOIN events e ON s.id = e.session_id
                GROUP BY s.id
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._lock, contextlib.closing(self._connect()) as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
            return dict(row) if row else None

    def rename_session(self, session_id: str, title: str) -> None:
        with self._lock, contextlib.closing(self._connect()) as conn:
            conn.execute(
                "UPDATE sessions SET title=?, updated_at=? WHERE id=?",
                (title[:120] or "New Session", time.time(), session_id),
            )
            conn.commit()

    def delete_session(self, session_id: str) -> None:
        with self._lock, contextlib.closing(self._connect()) as conn:
            conn.execute("DELETE FROM events WHERE session_id=?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE id=?", (session_id,))
            conn.commit()

    def search_sessions(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        q = f"%{query.strip()}%"
        with self._lock, contextlib.closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT s.*
                FROM sessions s
                LEFT JOIN events e ON s.id = e.session_id
                WHERE s.title LIKE ? OR e.content LIKE ? OR e.tool_name LIKE ?
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (q, q, q, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_events(self, session_id: str, limit: int = 500) -> List[Dict[str, Any]]:
        with self._lock, contextlib.closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE session_id=? ORDER BY id ASC LIMIT ?",
                (session_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def to_chat_history(self, session_id: str, max_turns: int = 24) -> List[Dict[str, str]]:
        events = self.get_events(session_id)
        out: List[Dict[str, str]] = []
        for ev in events:
            if ev["event_type"] == "compact":
                out = [{"role": "assistant", "content": f"[COMPACTED CONTEXT]\n{ev['content']}"}]
            elif ev["event_type"] == "message" and ev["role"] in ("user", "assistant"):
                out.append({"role": ev["role"], "content": ev["content"]})
        return out[-(max_turns * 2):]

    def fork_session(self, session_id: str, up_to_event_id: Optional[int] = None, new_title: str = "") -> str:
        events = self.get_events(session_id)
        if up_to_event_id is not None:
            events = [e for e in events if e["id"] <= up_to_event_id]
        new_id = self.create_session(
            title=new_title or f"Fork of {session_id[:6]}",
            parent_session_id=session_id,
        )
        with self._lock, contextlib.closing(self._connect()) as conn:
            for e in events:
                conn.execute(
                    """
                    INSERT INTO events(
                        session_id, ts, event_type, role, content, tool_name, tool_args,
                        tool_result, duration_ms, tokens_in, tokens_out, cached_tokens
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        new_id,
                        e["ts"],
                        e["event_type"],
                        e["role"],
                        e["content"],
                        e["tool_name"],
                        e["tool_args"],
                        e["tool_result"],
                        e["duration_ms"],
                        e["tokens_in"],
                        e["tokens_out"],
                        e["cached_tokens"],
                    ),
                )
            conn.commit()
        return new_id

    def compact_session(self, session_id: str, summary_text: str) -> None:
        self.append_event(session_id, "compact", "system", summary_text)

    def export_session(self, session_id: str, fmt: str = "markdown") -> str:
        events = self.get_events(session_id)
        if fmt == "json":
            return json.dumps({"session_id": session_id, "events": events}, indent=2, ensure_ascii=False)
        lines = [f"# J.A.R.V.I.S. Harness Session `{session_id}`\n"]
        for e in events:
            ts = time.strftime("%H:%M:%S", time.localtime(e["ts"]))
            if e["event_type"] == "tool":
                lines.append(f"- **[{ts}] TOOL `{e['tool_name']}`** ({e['duration_ms']}ms)\n  - Args: `{e['tool_args'][:300]}`\n  - Result: `{e['tool_result'][:300]}`")
            else:
                lines.append(f"### [{ts}] {e['role'].upper()} ({e['event_type']})\n{e['content']}\n")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Background Task Scheduler
# ---------------------------------------------------------------------------

@dataclass
class ScheduledJob:
    id: str
    name: str
    prompt: str
    interval_sec: int
    next_run_ts: float
    enabled: bool = True
    runs: int = 0


class TaskScheduler:
    """Lightweight interval scheduler for DeepSeek Harness background tasks."""

    def __init__(self, on_trigger: Optional[Callable[[ScheduledJob], None]] = None) -> None:
        self.on_trigger = on_trigger
        self._jobs: Dict[str, ScheduledJob] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="JarvisHarnessScheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def add_job(self, name: str, prompt: str, interval_sec: int = 300) -> ScheduledJob:
        sec = max(10, int(interval_sec))
        jid = uuid.uuid4().hex[:8]
        job = ScheduledJob(
            id=jid,
            name=name.strip() or f"Job-{jid}",
            prompt=prompt.strip(),
            interval_sec=sec,
            next_run_ts=time.time() + sec,
        )
        with self._lock:
            self._jobs[jid] = job
        self.start()
        return job

    def list_jobs(self) -> List[ScheduledJob]:
        with self._lock:
            return list(self._jobs.values())

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            return self._jobs.pop(job_id, None) is not None

    def _loop(self) -> None:
        while not self._stop.is_set():
            now = time.time()
            due: List[ScheduledJob] = []
            with self._lock:
                for j in self._jobs.values():
                    if j.enabled and now >= j.next_run_ts:
                        j.next_run_ts = now + j.interval_sec
                        j.runs += 1
                        due.append(j)
            for j in due:
                if self.on_trigger:
                    try:
                        self.on_trigger(j)
                    except Exception:
                        pass
            self._stop.wait(1.0)


# ---------------------------------------------------------------------------
# MCP Client Bridge (Streamable HTTP & stdio JSON-RPC)
# ---------------------------------------------------------------------------

def _mcp_http_rpc(url: str, method: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> Any:
    payload = {"jsonrpc": "2.0", "id": uuid.uuid4().hex[:8], "method": method, "params": params or {}}
    hdrs = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if headers:
        hdrs.update(headers)
    resp = requests.post(url, headers=hdrs, json=payload, timeout=15)
    resp.raise_for_status()
    text = resp.text.strip()
    if text.startswith("data:"):
        for line in text.splitlines():
            if line.startswith("data:"):
                text = line[5:].strip()
                break
    data = json.loads(text)
    if "error" in data:
        raise RuntimeError(str(data["error"]))
    return data.get("result")


def _mcp_stdio_rpc(command: List[str], method: str, params: Optional[Dict[str, Any]] = None) -> Any:
    init_req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "jarvis-dsh", "version": "1.0"}}})
    call_req = json.dumps({"jsonrpc": "2.0", "id": 2, "method": method, "params": params or {}})
    proc = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out, err = proc.communicate(init_req + "\n" + call_req + "\n", timeout=15)
    for line in reversed(out.splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            if msg.get("id") == 2:
                if "error" in msg:
                    raise RuntimeError(str(msg["error"]))
                return msg.get("result")
        except json.JSONDecodeError:
            continue
    raise RuntimeError(f"MCP stdio did not return a valid response. stderr={err[:300]}")


def mcp_request(server_cfg: Dict[str, Any], method: str, params: Optional[Dict[str, Any]] = None) -> Any:
    transport = str(server_cfg.get("transport", "http")).lower()
    if transport in ("http", "streamable-http", "sse"):
        return _mcp_http_rpc(str(server_cfg["url"]), method, params, server_cfg.get("headers"))
    cmd = server_cfg.get("command")
    if isinstance(cmd, str):
        cmd = cmd.split()
    return _mcp_stdio_rpc(list(cmd or []), method, params)
