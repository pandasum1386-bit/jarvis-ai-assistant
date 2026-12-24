"""Sandboxed desktop tools for J.A.R.V.I.S. (files, web, screen)."""

from __future__ import annotations

import html
import os
import re
import subprocess
import sys
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

MAX_READ_CHARS = 30_000
MAX_LIST_ITEMS = 200
MAX_SEARCH_RESULTS = 60
MAX_WEBPAGE_CHARS = 18_000


TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "name": "capture_screen",
        "description": (
            "Capture a screenshot of the user's current screen so you can inspect "
            "what they are seeing (apps, errors, websites, documents)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "monitor_index": {
                    "type": "integer",
                    "description": "Monitor index (1 for primary, 0 for all monitors combined). Default 1.",
                }
            },
            "required": [],
        },
    },
    {
        "name": "open_website",
        "description": "Open a website URL (http or https) in the user's default web browser.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Full URL starting with http:// or https:// (e.g. https://www.youtube.com).",
                }
            },
            "required": ["url"],
        },
    },
    {
        "name": "search_web",
        "description": "Open a web search in the user's default browser using the given query.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query text."},
                "engine": {
                    "type": "string",
                    "enum": ["google", "bing", "duckduckgo", "youtube"],
                    "description": "Search engine to use. Default is google.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "fetch_webpage",
        "description": "Fetch the readable text content of a public http/https webpage to summarize or answer questions.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "The http/https URL to fetch."}
            },
            "required": ["url"],
        },
    },
    {
        "name": "list_files",
        "description": "List files and subfolders inside the user's currently selected (mounted) folder.",
        "parameters": {
            "type": "object",
            "properties": {
                "subpath": {
                    "type": "string",
                    "description": "Relative subfolder path inside the mounted folder. Use '.' or '' for root.",
                }
            },
            "required": [],
        },
    },
    {
        "name": "search_files",
        "description": "Search for files by filename substring (and optionally text content) inside the mounted folder.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keyword or filename fragment to search for."},
                "search_content": {
                    "type": "boolean",
                    "description": "If true, also search inside small text files.",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_file",
        "description": "Read the text contents of a file inside the mounted folder (supports text, code, json, csv, md, pdf).",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path of the file inside the mounted folder.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a text file inside the mounted folder. Ask only for safe, user-requested edits.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path of the file inside the mounted folder.",
                },
                "content": {
                    "type": "string",
                    "description": "Full text content to write to the file.",
                },
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "open_file",
        "description": "Open a file or folder inside the mounted folder with the operating system's default application.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path inside the mounted folder.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "delete_file",
        "description": "Delete a file inside the mounted folder. Always requires user confirmation.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path of the file to delete inside the mounted folder.",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "save_memory",
        "description": "Save a persistent fact, user preference, or note into the user's Second Brain MEMORY.md so you remember it across sessions.",
        "parameters": {
            "type": "object",
            "properties": {
                "note": {"type": "string", "description": "Short fact or preference to remember."},
                "category": {
                    "type": "string",
                    "description": "Optional category tag such as preference, project, profile, or fact.",
                },
            },
            "required": ["note"],
        },
    },
    {
        "name": "load_skill",
        "description": "Load the full instructions for a custom skill markdown file from the user's Second Brain skills folder.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Name of the skill to load."}
            },
            "required": ["name"],
        },
    },
]


def validate_http_url(url: str) -> str:
    """Validate and normalize an http/https URL."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("URL cannot be empty.")
    if not re.match(r"^https?://", cleaned, flags=re.IGNORECASE):
        if "." in cleaned and " " not in cleaned:
            cleaned = "https://" + cleaned
        else:
            raise ValueError(f"Only http:// and https:// URLs are allowed (got: {cleaned!r}).")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid URL: {cleaned!r}")
    return cleaned


def resolve_safe_path(workspace_dir: str, relative_path: str) -> Path:
    """Resolve a user-relative path strictly inside workspace_dir."""
    if not workspace_dir:
        raise PermissionError(
            "No folder is mounted yet. Click 'MOUNT FOLDER' in JARVIS to select a folder first."
        )
    root = Path(os.path.realpath(workspace_dir))
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Mounted folder does not exist: {root}")

    rel = (relative_path or ".").strip()
    if rel in ("", ".", "/"):
        return root

    candidate = Path(rel)
    if candidate.is_absolute():
        resolved = Path(os.path.realpath(candidate))
    else:
        resolved = Path(os.path.realpath(root / candidate))

    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise PermissionError(
            f"Access denied: '{relative_path}' is outside the selected folder ({root})."
        ) from exc
    return resolved


def strip_html_to_text(raw_html: str) -> str:
    """Extract clean readable text from HTML without heavy dependencies."""
    cleaned = re.sub(r"(?is)<(script|style|noscript|svg).*?>.*?</\1>", " ", raw_html)
    cleaned = re.sub(r"(?s)<br\s*/?>", "\n", cleaned)
    cleaned = re.sub(r"(?s)</(p|div|li|h[1-6]|tr)>", "\n", cleaned)
    cleaned = re.sub(r"(?s)<[^>]+>", " ", cleaned)
    cleaned = html.unescape(cleaned)
    lines = [re.sub(r"\s+", " ", line).strip() for line in cleaned.splitlines()]
    return "\n".join(line for line in lines if line)


def open_path_with_os(target: Path) -> None:
    """Open a file or directory using the platform's default handler."""
    if sys.platform.startswith("win"):
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])


class ToolExecutor:
    """Executes JARVIS tool calls safely with optional user confirmation callbacks."""

    def __init__(
        self,
        get_workspace_dir: Callable[[], str],
        capture_screen_cb: Callable[[int], Tuple[str, str]],
        confirm_cb: Optional[Callable[[str, str], bool]] = None,
        confirm_writes: Callable[[], bool] = lambda: True,
        confirm_deletes: Callable[[], bool] = lambda: True,
        get_config: Optional[Callable[[], Any]] = None,
    ) -> None:
        self.get_workspace_dir = get_workspace_dir
        self.capture_screen_cb = capture_screen_cb
        self.confirm_cb = confirm_cb
        self.confirm_writes = confirm_writes
        self.confirm_deletes = confirm_deletes
        self.get_config = get_config
        # Stores the most recent captured screenshot data URL for the AI loop to attach
        self.last_captured_image_b64: Optional[str] = None
        self.last_captured_summary: Optional[str] = None

    def execute(self, name: str, args: Dict[str, Any]) -> str:
        """Dispatch a tool call and return a text result string."""
        try:
            handler = getattr(self, f"_tool_{name}", None)
            if handler is None:
                return f"ERROR: Unknown tool '{name}'."
            return handler(args or {})
        except Exception as exc:
            return f"ERROR executing {name}: {exc}"

    def _tool_capture_screen(self, args: Dict[str, Any]) -> str:
        monitor_index = int(args.get("monitor_index", 1) or 1)
        b64_jpeg, summary = self.capture_screen_cb(monitor_index)
        self.last_captured_image_b64 = b64_jpeg
        self.last_captured_summary = summary
        return f"{summary}. The screenshot image has been attached for your visual inspection."

    def _tool_open_website(self, args: Dict[str, Any]) -> str:
        url = validate_http_url(str(args.get("url", "")))
        webbrowser.open(url, new=2)
        return f"Opened website in default browser: {url}"

    def _tool_search_web(self, args: Dict[str, Any]) -> str:
        query = str(args.get("query", "")).strip()
        if not query:
            raise ValueError("Search query cannot be empty.")
        engine = str(args.get("engine", "google")).lower().strip()
        encoded = urllib.parse.quote_plus(query)
        urls = {
            "google": f"https://www.google.com/search?q={encoded}",
            "bing": f"https://www.bing.com/search?q={encoded}",
            "duckduckgo": f"https://duckduckgo.com/?q={encoded}",
            "youtube": f"https://www.youtube.com/results?search_query={encoded}",
        }
        url = urls.get(engine, urls["google"])
        webbrowser.open(url, new=2)
        return f"Opened {engine} search in browser for '{query}': {url}"

    def _tool_fetch_webpage(self, args: Dict[str, Any]) -> str:
        url = validate_http_url(str(args.get("url", "")))
        resp = requests.get(
            url,
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (compatible; JARVIS-Desktop/1.0)"},
        )
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        if "html" in content_type.lower():
            text = strip_html_to_text(resp.text)
        else:
            text = resp.text
        if len(text) > MAX_WEBPAGE_CHARS:
            text = text[:MAX_WEBPAGE_CHARS] + "\n...[truncated]"
        return f"Content from {url} (HTTP {resp.status_code}):\n{text}"

    def _tool_list_files(self, args: Dict[str, Any]) -> str:
        workspace = self.get_workspace_dir()
        target = resolve_safe_path(workspace, str(args.get("subpath", ".")))
        if not target.exists():
            return f"Folder not found: {target}"
        if not target.is_dir():
            return f"Path is a file, not a folder: {target}"
        root = Path(os.path.realpath(workspace))
        entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        lines: List[str] = []
        for entry in entries[:MAX_LIST_ITEMS]:
            rel = entry.relative_to(root).as_posix()
            if entry.is_dir():
                lines.append(f"[DIR]  {rel}/")
            else:
                try:
                    size = entry.stat().st_size
                except OSError:
                    size = 0
                lines.append(f"[FILE] {rel} ({size:,} bytes)")
        if len(entries) > MAX_LIST_ITEMS:
            lines.append(f"... ({len(entries) - MAX_LIST_ITEMS} more items omitted)")
        if not lines:
            return f"Folder '{target.relative_to(root).as_posix() if target != root else '.'}' is empty."
        return "\n".join(lines)

    def _tool_search_files(self, args: Dict[str, Any]) -> str:
        workspace = self.get_workspace_dir()
        root = resolve_safe_path(workspace, ".")
        query = str(args.get("query", "")).strip().lower()
        if not query:
            raise ValueError("Search query cannot be empty.")
        search_content = bool(args.get("search_content", False))
        matches: List[str] = []
        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv"}

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in skip_dirs]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                rel = fpath.relative_to(root).as_posix()
                if query in fname.lower() or query in rel.lower():
                    matches.append(f"[NAME] {rel}")
                elif search_content:
                    try:
                        if fpath.stat().st_size <= 512_000:
                            text = fpath.read_text(encoding="utf-8", errors="ignore")
                            if query in text.lower():
                                matches.append(f"[TEXT] {rel}")
                    except OSError:
                        pass
                if len(matches) >= MAX_SEARCH_RESULTS:
                    break
            if len(matches) >= MAX_SEARCH_RESULTS:
                break

        if not matches:
            return f"No files matched '{query}' in {root}."
        return "\n".join(matches)

    def _tool_read_file(self, args: Dict[str, Any]) -> str:
        workspace = self.get_workspace_dir()
        target = resolve_safe_path(workspace, str(args.get("path", "")))
        if not target.exists() or not target.is_file():
            return f"File not found: {args.get('path')}"

        if target.suffix.lower() == ".pdf":
            try:
                from pypdf import PdfReader  # type: ignore

                reader = PdfReader(str(target))
                pages = [p.extract_text() or "" for p in reader.pages[:40]]
                text = "\n\n".join(f"--- Page {i+1} ---\n{t}" for i, t in enumerate(pages))
            except Exception as pdf_exc:
                return f"Could not extract PDF text ({pdf_exc}). Install pypdf to read PDFs."
        else:
            text = target.read_text(encoding="utf-8", errors="replace")

        if len(text) > MAX_READ_CHARS:
            text = text[:MAX_READ_CHARS] + "\n...[truncated]"
        return text

    def _tool_write_file(self, args: Dict[str, Any]) -> str:
        workspace = self.get_workspace_dir()
        rel_path = str(args.get("path", "")).strip()
        if not rel_path:
            raise ValueError("File path cannot be empty.")
        target = resolve_safe_path(workspace, rel_path)
        content = str(args.get("content", ""))

        if self.confirm_writes() and self.confirm_cb is not None:
            action = "Overwrite" if target.exists() else "Create"
            preview = content[:400] + ("..." if len(content) > 400 else "")
            ok = self.confirm_cb(
                f"{action} File?",
                f"Path: {target}\n\nSize: {len(content):,} characters\n\nPreview:\n{preview}",
            )
            if not ok:
                return f"CANCELLED by user: write to '{rel_path}' was declined."

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Saved {len(content):,} characters to '{rel_path}'."

    def _tool_open_file(self, args: Dict[str, Any]) -> str:
        workspace = self.get_workspace_dir()
        target = resolve_safe_path(workspace, str(args.get("path", "")))
        if not target.exists():
            return f"File or folder not found: {args.get('path')}"
        open_path_with_os(target)
        return f"Opened '{target}' with default system application."

    def _tool_delete_file(self, args: Dict[str, Any]) -> str:
        workspace = self.get_workspace_dir()
        rel_path = str(args.get("path", "")).strip()
        target = resolve_safe_path(workspace, rel_path)
        if not target.exists():
            return f"File not found: {rel_path}"
        if target.is_dir():
            return "For safety, JARVIS only deletes individual files, not entire folders."

        if self.confirm_deletes() and self.confirm_cb is not None:
            ok = self.confirm_cb(
                "Confirm Delete",
                f"Permanently delete this file?\n\n{target}",
            )
            if not ok:
                return f"CANCELLED by user: delete of '{rel_path}' was declined."

        target.unlink()
        return f"Deleted file '{rel_path}'."

    def _tool_save_memory(self, args: Dict[str, Any]) -> str:
        if self.get_config is None:
            return "ERROR: Memory configuration is not connected."
        from .memory import append_memory

        cfg = self.get_config()
        note = str(args.get("note", "")).strip()
        category = str(args.get("category", "note")).strip() or "note"
        path = append_memory(cfg, note=note, category=category)
        return f"Saved to memory ({path}): {note}"

    def _tool_load_skill(self, args: Dict[str, Any]) -> str:
        if self.get_config is None:
            return "ERROR: Skills configuration is not connected."
        from .memory import load_skill_content

        cfg = self.get_config()
        name = str(args.get("name", "")).strip()
        return load_skill_content(cfg, name)

