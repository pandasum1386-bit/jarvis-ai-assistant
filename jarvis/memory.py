"""SQLite Database Memory Engine, persistent chat history, working task scratchpad, and skills loader."""

from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterator, List, Tuple

from .config import APP_DIR, JarvisConfig

DEFAULT_MEMORY_FILE = APP_DIR / "MEMORY.md"
CHAT_HISTORY_FILE = APP_DIR / "chat_history.json"
TASK_MEMORY_FILE = APP_DIR / "current_task.json"
ACTION_JOURNAL_FILE = APP_DIR / "action_journal.jsonl"
MEMORY_DB_NAME = "jarvis_memory.db"

MAX_MEMORY_CHARS = 16_000
MAX_SAVED_CHAT_TURNS = 120
MAX_JOURNAL_ITEMS = 12
MAX_MEMORY_PROMPT_CHARS = 1_800


def _base_memory_dir(cfg: JarvisConfig) -> Path:
    if cfg.brain_wiki_dir and Path(cfg.brain_wiki_dir).is_dir():
        return Path(cfg.brain_wiki_dir)
    return APP_DIR


def _db_path_for_cfg(cfg: JarvisConfig) -> Path:
    return _base_memory_dir(cfg) / MEMORY_DB_NAME


@contextmanager
def _connect_db(db_path: Path) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                category TEXT NOT NULL,
                note TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS task_memory (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                goal TEXT NOT NULL,
                completed_steps TEXT NOT NULL,
                next_step TEXT NOT NULL,
                notes TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS action_journal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                tool TEXT NOT NULL,
                summary TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        yield conn
    finally:
        conn.close()


def _maybe_migrate_legacy_memory(cfg: JarvisConfig, conn: sqlite3.Connection) -> None:
    """One-time migration of legacy MEMORY.md into SQLite memories table if table is empty."""
    count = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    if count > 0:
        return
    legacy = _base_memory_dir(cfg) / "MEMORY.md"
    if not legacy.exists():
        return
    try:
        for line in legacy.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("- "):
                s = s[2:].strip()
            conn.execute(
                "INSERT INTO memories (created_at, category, note) VALUES (?, ?, ?)",
                (datetime.now().strftime("%Y-%m-%d %H:%M"), "migrated", s),
            )
        conn.commit()
    except OSError:
        pass


def read_memory(cfg: JarvisConfig) -> str:
    """Read saved persistent memory from SQLite."""
    db_path = _db_path_for_cfg(cfg)
    try:
        with _connect_db(db_path) as conn:
            _maybe_migrate_legacy_memory(cfg, conn)
            rows = conn.execute(
                "SELECT created_at, category, note FROM memories ORDER BY id ASC"
            ).fetchall()
        if not rows:
            return ""
        text = "\n".join(f"- [{ts}] ({cat}) {note}" for ts, cat, note in rows)
        if len(text) > MAX_MEMORY_CHARS:
            return "...[older memory omitted]\n" + text[-MAX_MEMORY_CHARS:]
        return text
    except Exception:
        return ""


def append_memory(cfg: JarvisConfig, note: str, category: str = "note") -> Path:
    """Save a dated fact/preference into the SQLite memory database."""
    cleaned = (note or "").strip()
    if not cleaned:
        raise ValueError("Memory note cannot be empty.")
    db_path = _db_path_for_cfg(cfg)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    with _connect_db(db_path) as conn:
        _maybe_migrate_legacy_memory(cfg, conn)
        conn.execute(
            "INSERT INTO memories (created_at, category, note) VALUES (?, ?, ?)",
            (ts, (category or "note").strip(), cleaned),
        )
        conn.commit()
    return db_path


# ------------------------------------------------------------------
# Persistent Working Memory ("what he is currently doing")
# ------------------------------------------------------------------
def read_task_memory(cfg: JarvisConfig) -> Dict[str, object]:
    db_path = _db_path_for_cfg(cfg)
    if not db_path.exists():
        return {}
    try:
        with _connect_db(db_path) as conn:
            row = conn.execute(
                "SELECT goal, completed_steps, next_step, notes, updated_at FROM task_memory WHERE id = 1"
            ).fetchone()
        if not row:
            return {}
        return {
            "goal": row[0],
            "completed_steps": json.loads(row[1]) if row[1] else [],
            "next_step": row[2],
            "notes": row[3],
            "updated_at": row[4],
        }
    except Exception:
        return {}


def save_task_memory(
    cfg: JarvisConfig,
    goal: str,
    completed_steps: List[str] | None = None,
    next_step: str = "",
    notes: str = "",
) -> Path:
    db_path = _db_path_for_cfg(cfg)
    steps_json = json.dumps(
        [str(s).strip() for s in (completed_steps or []) if str(s).strip()][-20:],
        ensure_ascii=False,
    )
    updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO task_memory (id, goal, completed_steps, next_step, notes, updated_at)
            VALUES (1, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                goal = excluded.goal,
                completed_steps = excluded.completed_steps,
                next_step = excluded.next_step,
                notes = excluded.notes,
                updated_at = excluded.updated_at
            """,
            (
                (goal or "").strip(),
                steps_json,
                (next_step or "").strip(),
                (notes or "").strip()[:2000],
                updated_at,
            ),
        )
        conn.commit()
    return db_path


def clear_task_memory(cfg: JarvisConfig) -> None:
    db_path = _db_path_for_cfg(cfg)
    if not db_path.exists():
        return
    try:
        with _connect_db(db_path) as conn:
            conn.execute("DELETE FROM task_memory WHERE id = 1")
            conn.commit()
    except Exception:
        pass


# ------------------------------------------------------------------
# Rolling Recent Action Journal (remembers recent tool actions)
# ------------------------------------------------------------------
def record_action(cfg: JarvisConfig, tool_name: str, summary: str) -> None:
    db_path = _db_path_for_cfg(cfg)
    ts = datetime.now().strftime("%H:%M:%S")
    try:
        with _connect_db(db_path) as conn:
            conn.execute(
                "INSERT INTO action_journal (ts, tool, summary) VALUES (?, ?, ?)",
                (ts, str(tool_name), str(summary).replace("\n", " ")[:200]),
            )
            conn.execute(
                "DELETE FROM action_journal WHERE id NOT IN (SELECT id FROM action_journal ORDER BY id DESC LIMIT 40)"
            )
            conn.commit()
    except Exception:
        pass


def read_recent_actions(cfg: JarvisConfig, limit: int = MAX_JOURNAL_ITEMS) -> List[str]:
    db_path = _db_path_for_cfg(cfg)
    if not db_path.exists():
        return []
    try:
        with _connect_db(db_path) as conn:
            rows = conn.execute(
                "SELECT ts, tool, summary FROM action_journal ORDER BY id DESC LIMIT ?",
                (int(limit),),
            ).fetchall()
        rows.reverse()
        return [f"- [{ts}] {tool}: {summary}" for ts, tool, summary in rows]
    except Exception:
        return []


def clear_action_journal(cfg: JarvisConfig) -> None:
    db_path = _db_path_for_cfg(cfg)
    if not db_path.exists():
        return
    try:
        with _connect_db(db_path) as conn:
            conn.execute("DELETE FROM action_journal")
            conn.commit()
    except Exception:
        pass


# ------------------------------------------------------------------
# Persistent Conversation History (SQLite-backed)
# ------------------------------------------------------------------
def _chat_db_path(path: Path) -> Path:
    return path.parent / MEMORY_DB_NAME


def load_chat_history(path: Path = CHAT_HISTORY_FILE) -> List[Dict[str, str]]:
    db_path = _chat_db_path(path)
    try:
        if db_path.exists():
            with _connect_db(db_path) as conn:
                rows = conn.execute(
                    "SELECT role, content FROM chat_history ORDER BY id DESC LIMIT ?",
                    (MAX_SAVED_CHAT_TURNS,),
                ).fetchall()
            if rows:
                rows.reverse()
                return [{"role": str(r), "content": str(c)} for r, c in rows]
        # Legacy JSON fallback + one-time import if present
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                cleaned = [
                    {"role": str(item["role"]), "content": str(item["content"])}
                    for item in raw[-MAX_SAVED_CHAT_TURNS:]
                    if isinstance(item, dict) and item.get("role") in ("user", "assistant") and "content" in item
                ]
                if cleaned:
                    save_chat_history(cleaned, path)
                return cleaned
        return []
    except Exception:
        return []


def save_chat_history(history: List[Dict[str, str]], path: Path = CHAT_HISTORY_FILE) -> None:
    db_path = _chat_db_path(path)
    trimmed = history[-MAX_SAVED_CHAT_TURNS:]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with _connect_db(db_path) as conn:
            conn.execute("DELETE FROM chat_history")
            conn.executemany(
                "INSERT INTO chat_history (role, content, created_at) VALUES (?, ?, ?)",
                [
                    (str(t.get("role", "user")), str(t.get("content", "")), now)
                    for t in trimmed
                    if t.get("role") in ("user", "assistant")
                ],
            )
            conn.commit()
    except Exception:
        pass


def clear_chat_history_file(path: Path = CHAT_HISTORY_FILE) -> None:
    db_path = _chat_db_path(path)
    try:
        if db_path.exists():
            with _connect_db(db_path) as conn:
                conn.execute("DELETE FROM chat_history")
                conn.commit()
        if path.exists():
            path.unlink()
    except Exception:
        pass


# ------------------------------------------------------------------
# Skills Discovery & Prompt Context Block
# ------------------------------------------------------------------
def _builtin_guides_dir() -> Path:
    import sys

    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "guides"


def discover_skills(cfg: JarvisConfig, include_disabled: bool = False) -> List[Tuple[str, str, Path]]:
    """Discover SKILL.md or *.md skill files inside brain_skills_dir, APP_DIR/skills, and built-in guides/."""
    roots: List[Path] = []
    if cfg.brain_skills_dir:
        r = Path(cfg.brain_skills_dir)
        if r.exists() and r.is_dir():
            roots.append(r)
    user_skills = APP_DIR / "skills"
    if user_skills.exists() and user_skills.is_dir() and user_skills not in roots:
        roots.append(user_skills)
    builtin = _builtin_guides_dir()
    if builtin.exists() and builtin.is_dir() and builtin not in roots:
        roots.append(builtin)

    disabled = {s.lower() for s in (getattr(cfg, "disabled_skills", None) or [])}
    found: List[Tuple[str, str, Path]] = []
    seen_names: set[str] = set()
    for root in roots:
        for skill_md in sorted(root.glob("*/SKILL.md")):
            name, desc = _parse_skill_header(skill_md, fallback_name=skill_md.parent.name)
            if name not in seen_names:
                seen_names.add(name)
                if include_disabled or name.lower() not in disabled:
                    found.append((name, desc, skill_md))
        for md_file in sorted(root.glob("*.md")):
            if md_file.name.upper() == "README.MD":
                continue
            name, desc = _parse_skill_header(md_file, fallback_name=md_file.stem)
            if name not in seen_names:
                seen_names.add(name)
                if include_disabled or name.lower() not in disabled:
                    found.append((name, desc, md_file))
    return found[:40]


def _parse_skill_header(path: Path, fallback_name: str) -> Tuple[str, str]:
    name = fallback_name
    desc = ""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[:30]
    except OSError:
        return name, desc

    in_frontmatter = False
    for i, raw in enumerate(lines):
        s = raw.strip()
        if i == 0 and s == "---":
            in_frontmatter = True
            continue
        if in_frontmatter:
            if s == "---":
                break
            if s.lower().startswith("name:"):
                val = s.split(":", 1)[1].strip().strip("\"'")
                if val:
                    name = val
            elif s.lower().startswith("description:"):
                val = s.split(":", 1)[1].strip().strip("\"'")
                if val:
                    desc = val
        elif s and not s.startswith("#") and not desc:
            desc = s[:120]
            break
    return name, desc or "Custom skill instructions"


def load_skill_content(cfg: JarvisConfig, skill_name: str) -> str:
    """Return full markdown instructions for the named skill."""
    target = (skill_name or "").strip().lower()
    if not target:
        raise ValueError("Skill name cannot be empty.")
    for name, _desc, path in discover_skills(cfg):
        if name.lower() == target or path.stem.lower() == target or path.parent.name.lower() == target:
            return path.read_text(encoding="utf-8", errors="replace")[:16_000]
    available = ", ".join(n for n, _, _ in discover_skills(cfg)) or "(none found)"
    raise FileNotFoundError(f"Skill '{skill_name}' not found. Available skills: {available}")


def build_context_block(cfg: JarvisConfig, compact: bool = False) -> str:
    """Build Profile + Task + Recent Actions + SQLite Memory + Skills block (compact for local AI)."""
    parts: List[str] = []

    if cfg.user_name.strip() or cfg.user_profile.strip() or (
        cfg.preferred_language and not cfg.preferred_language.startswith("Auto")
    ):
        bits: List[str] = []
        if cfg.user_name.strip():
            bits.append(f"User:{cfg.user_name.strip()}")
        if cfg.preferred_language and not cfg.preferred_language.startswith("Auto"):
            bits.append(f"Lang:{cfg.preferred_language}")
        if cfg.user_profile.strip():
            bits.append(cfg.user_profile.strip()[: (100 if compact else 220)])
        parts.append("[Profile] " + " | ".join(bits))

    if cfg.memory_enabled:
        task = read_task_memory(cfg)
        if task.get("goal"):
            t_bits = [f"Goal:{task.get('goal')}"]
            done = task.get("completed_steps") or []
            if done:
                t_bits.append("Done:" + "; ".join(str(x) for x in done[-3 if compact else -5:]))
            if task.get("next_step"):
                t_bits.append(f"Next:{task.get('next_step')}")
            if task.get("notes"):
                t_bits.append(f"Note:{str(task.get('notes'))[: (120 if compact else 260)]}")
            parts.append("[Task] " + " | ".join(t_bits))

        j_lim = 2 if compact else MAX_JOURNAL_ITEMS
        recent = read_recent_actions(cfg, limit=j_lim)
        if recent:
            compact_recent = [ln[: (70 if compact else 95)] for ln in recent[-j_lim:]]
            parts.append("[Recent]\n" + "\n".join(compact_recent))

    bmap: Dict[str, str] = cfg.brain_map()
    mounted = [f"{k}:{v}" for k, v in bmap.items() if v]
    if mounted:
        parts.append("[Folders] " + " | ".join(mounted))

    if cfg.memory_enabled:
        mem = read_memory(cfg)
        if mem:
            mem_lim = 450 if compact else MAX_MEMORY_PROMPT_CHARS
            if len(mem) > mem_lim:
                mem = "..." + mem[-mem_lim:]
            parts.append("[Memory]\n" + mem)

    skills = discover_skills(cfg)
    if skills:
        parts.append("[Skills] " + ", ".join(n for n, _d, _p in skills[: (4 if compact else 16)]))

    if not compact:
        parts.append(
            "[CoreRules] You are the best AI for your user—always respect him. "
            "Prefer Skydive visual mouse/keyboard & direct tools over PowerShell/run_shell. "
            "Inside workspace & Second Brain folders, manage files directly without asking permission."
        )

    return "\n".join(parts)
