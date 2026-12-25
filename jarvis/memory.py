"""Second Brain memory, persistent chat history, working task scratchpad, and skills loader."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from .config import APP_DIR, JarvisConfig

DEFAULT_MEMORY_FILE = APP_DIR / "MEMORY.md"
CHAT_HISTORY_FILE = APP_DIR / "chat_history.json"
TASK_MEMORY_FILE = APP_DIR / "current_task.json"
ACTION_JOURNAL_FILE = APP_DIR / "action_journal.jsonl"

MAX_MEMORY_CHARS = 16_000
MAX_SAVED_CHAT_TURNS = 120
MAX_JOURNAL_ITEMS = 12


def _base_memory_dir(cfg: JarvisConfig) -> Path:
    if cfg.brain_wiki_dir and Path(cfg.brain_wiki_dir).is_dir():
        return Path(cfg.brain_wiki_dir)
    return APP_DIR


def _memory_path(cfg: JarvisConfig) -> Path:
    """Store MEMORY.md inside brain_wiki_dir if configured, else ~/.jarvis_ai/MEMORY.md."""
    return _base_memory_dir(cfg) / "MEMORY.md"


def _task_path(cfg: JarvisConfig) -> Path:
    return _base_memory_dir(cfg) / "current_task.json"


def _journal_path(cfg: JarvisConfig) -> Path:
    return _base_memory_dir(cfg) / "action_journal.jsonl"


def read_memory(cfg: JarvisConfig) -> str:
    """Read saved persistent memory markdown."""
    p = _memory_path(cfg)
    if not p.exists():
        return ""
    try:
        text = p.read_text(encoding="utf-8", errors="replace").strip()
        if len(text) > MAX_MEMORY_CHARS:
            # Keep newest entries at the end when trimming
            return "...[older memory omitted]\n" + text[-MAX_MEMORY_CHARS:]
        return text
    except OSError:
        return ""


def append_memory(cfg: JarvisConfig, note: str, category: str = "note") -> Path:
    """Append a dated fact/preference to MEMORY.md."""
    cleaned = (note or "").strip()
    if not cleaned:
        raise ValueError("Memory note cannot be empty.")
    p = _memory_path(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        p.write_text("# J.A.R.V.I.S. Memory\n\n", encoding="utf-8")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    line = f"- [{ts}] ({category}) {cleaned}\n"
    with p.open("a", encoding="utf-8") as fh:
        fh.write(line)
    return p


# ------------------------------------------------------------------
# Persistent Working Memory ("what he is currently doing")
# ------------------------------------------------------------------
def read_task_memory(cfg: JarvisConfig) -> Dict[str, object]:
    p = _task_path(cfg)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_task_memory(
    cfg: JarvisConfig,
    goal: str,
    completed_steps: List[str] | None = None,
    next_step: str = "",
    notes: str = "",
) -> Path:
    p = _task_path(cfg)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "goal": (goal or "").strip(),
        "completed_steps": [str(s).strip() for s in (completed_steps or []) if str(s).strip()][-20:],
        "next_step": (next_step or "").strip(),
        "notes": (notes or "").strip()[:2000],
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def clear_task_memory(cfg: JarvisConfig) -> None:
    p = _task_path(cfg)
    try:
        if p.exists():
            p.unlink()
    except OSError:
        pass


# ------------------------------------------------------------------
# Rolling Recent Action Journal (remembers recent tool actions)
# ------------------------------------------------------------------
def record_action(cfg: JarvisConfig, tool_name: str, summary: str) -> None:
    p = _journal_path(cfg)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": datetime.now().strftime("%H:%M:%S"),
            "tool": str(tool_name),
            "summary": str(summary).replace("\n", " ")[:200],
        }
        existing: List[str] = []
        if p.exists():
            existing = [ln for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
        existing.append(json.dumps(entry, ensure_ascii=False))
        existing = existing[-40:]
        p.write_text("\n".join(existing) + "\n", encoding="utf-8")
    except OSError:
        pass


def read_recent_actions(cfg: JarvisConfig, limit: int = MAX_JOURNAL_ITEMS) -> List[str]:
    p = _journal_path(cfg)
    if not p.exists():
        return []
    try:
        lines = [ln for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
        out: List[str] = []
        for ln in lines[-limit:]:
            try:
                obj = json.loads(ln)
                out.append(f"- [{obj.get('ts', '')}] {obj.get('tool', '')}: {obj.get('summary', '')}")
            except Exception:
                continue
        return out
    except OSError:
        return []


def clear_action_journal(cfg: JarvisConfig) -> None:
    p = _journal_path(cfg)
    try:
        if p.exists():
            p.unlink()
    except OSError:
        pass


# ------------------------------------------------------------------
# Persistent Conversation History (survives restarting JARVIS.exe)
# ------------------------------------------------------------------
def load_chat_history(path: Path = CHAT_HISTORY_FILE) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        cleaned: List[Dict[str, str]] = []
        for item in raw[-MAX_SAVED_CHAT_TURNS:]:
            if isinstance(item, dict) and item.get("role") in ("user", "assistant") and "content" in item:
                cleaned.append({"role": str(item["role"]), "content": str(item["content"])})
        return cleaned
    except Exception:
        return []


def save_chat_history(history: List[Dict[str, str]], path: Path = CHAT_HISTORY_FILE) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        trimmed = history[-MAX_SAVED_CHAT_TURNS:]
        path.write_text(json.dumps(trimmed, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def clear_chat_history_file(path: Path = CHAT_HISTORY_FILE) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


# ------------------------------------------------------------------
# Skills Discovery & Prompt Context Block
# ------------------------------------------------------------------
def discover_skills(cfg: JarvisConfig) -> List[Tuple[str, str, Path]]:
    """Discover SKILL.md or *.md skill files inside brain_skills_dir."""
    skills_dir = cfg.brain_skills_dir
    if not skills_dir:
        return []
    root = Path(skills_dir)
    if not root.exists() or not root.is_dir():
        return []

    found: List[Tuple[str, str, Path]] = []
    for skill_md in sorted(root.glob("*/SKILL.md")):
        name, desc = _parse_skill_header(skill_md, fallback_name=skill_md.parent.name)
        found.append((name, desc, skill_md))
    for md_file in sorted(root.glob("*.md")):
        if md_file.name.upper() == "README.MD":
            continue
        name, desc = _parse_skill_header(md_file, fallback_name=md_file.stem)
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


def build_context_block(cfg: JarvisConfig) -> str:
    """Build Personal Profile + Working Task Memory + Recent Actions + Second Brain + Skills block."""
    parts: List[str] = []

    if cfg.user_name.strip() or cfg.user_profile.strip() or (
        cfg.preferred_language and not cfg.preferred_language.startswith("Auto")
    ):
        parts.append("[Personal AI Profile — Who You Assist]")
        if cfg.user_name.strip():
            parts.append(f"- User Name: {cfg.user_name.strip()}")
        if cfg.preferred_language and not cfg.preferred_language.startswith("Auto"):
            parts.append(f"- Preferred Language: {cfg.preferred_language}")
        if cfg.user_profile.strip():
            parts.append(f"- About User: {cfg.user_profile.strip()}")
        parts.append("")

    if cfg.memory_enabled:
        task = read_task_memory(cfg)
        if task.get("goal"):
            parts.append("[Current Working Memory — What You Are Doing]")
            parts.append(f"- Goal: {task.get('goal')}")
            done = task.get("completed_steps") or []
            if done:
                parts.append("- Completed: " + " | ".join(str(x) for x in done[-10:]))
            if task.get("next_step"):
                parts.append(f"- Next Step: {task.get('next_step')}")
            if task.get("notes"):
                parts.append(f"- Notes: {task.get('notes')}")
            if task.get("updated_at"):
                parts.append(f"- Updated: {task.get('updated_at')}")
            parts.append("")

        recent = read_recent_actions(cfg)
        if recent:
            parts.append("[Recent Actions You Just Performed]")
            parts.extend(recent)
            parts.append("")

    parts.append("[Mounted Folders / Second Brain]")
    bmap: Dict[str, str] = cfg.brain_map()
    any_dir = False
    for label, path in bmap.items():
        if path:
            parts.append(f"- {label}: {path}")
            any_dir = True
    if not any_dir:
        parts.append("- (no folders mounted yet)")

    if cfg.memory_enabled:
        mem = read_memory(cfg)
        if mem:
            parts.append("\n[Long-Term User Memory (MEMORY.md)]")
            parts.append(mem)

    skills = discover_skills(cfg)
    if skills:
        parts.append("\n[Available Custom Skills (use load_skill to read)]")
        for name, desc, _p in skills:
            parts.append(f"- {name}: {desc}")

    return "\n".join(parts)
