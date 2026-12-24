"""Second Brain memory & skills loader for J.A.R.V.I.S."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from .config import APP_DIR, JarvisConfig

DEFAULT_MEMORY_FILE = APP_DIR / "MEMORY.md"
MAX_MEMORY_CHARS = 4500


def _memory_path(cfg: JarvisConfig) -> Path:
    """Store MEMORY.md inside brain_wiki_dir if configured, else ~/.jarvis_ai/MEMORY.md."""
    if cfg.brain_wiki_dir and Path(cfg.brain_wiki_dir).is_dir():
        return Path(cfg.brain_wiki_dir) / "MEMORY.md"
    return DEFAULT_MEMORY_FILE


def read_memory(cfg: JarvisConfig) -> str:
    """Read saved persistent memory markdown."""
    p = _memory_path(cfg)
    if not p.exists():
        return ""
    try:
        text = p.read_text(encoding="utf-8", errors="replace").strip()
        return text[:MAX_MEMORY_CHARS]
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


def discover_skills(cfg: JarvisConfig) -> List[Tuple[str, str, Path]]:
    """Discover SKILL.md or *.md skill files inside brain_skills_dir.

    Returns list of (skill_name, short_description, file_path).
    """
    skills_dir = cfg.brain_skills_dir
    if not skills_dir:
        return []
    root = Path(skills_dir)
    if not root.exists() or not root.is_dir():
        return []

    found: List[Tuple[str, str, Path]] = []
    # Pattern 1: subfolders containing SKILL.md
    for skill_md in sorted(root.glob("*/SKILL.md")):
        name, desc = _parse_skill_header(skill_md, fallback_name=skill_md.parent.name)
        found.append((name, desc, skill_md))
    # Pattern 2: top-level *.md files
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
    """Build the Personal Profile + Second Brain + Memory + Skills block for the system prompt."""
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
            parts.append("\n[User Memory / Context (MEMORY.md)]")
            parts.append(mem)

    skills = discover_skills(cfg)
    if skills:
        parts.append("\n[Available Custom Skills (use load_skill to read)]")
        for name, desc, _p in skills:
            parts.append(f"- {name}: {desc}")

    return "\n".join(parts)
