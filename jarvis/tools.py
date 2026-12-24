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
    {
        "name": "launch_app",
        "description": "Open a desktop application (e.g. chrome, edge, notepad, calc, explorer, code) if allowed by the user's permission rules.",
        "parameters": {
            "type": "object",
            "properties": {
                "app_name": {"type": "string", "description": "Application name, alias, or executable path."}
            },
            "required": ["app_name"],
        },
    },
    {
        "name": "move_mouse",
        "description": "Move the PC mouse cursor smoothly to screen coordinates (x, y). Requires PC Control enabled in Settings.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Horizontal pixel coordinate on primary screen."},
                "y": {"type": "integer", "description": "Vertical pixel coordinate on primary screen."},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "click_mouse",
        "description": "Move to (x, y) and click the mouse button. Requires PC Control enabled in Settings.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Optional X coordinate."},
                "y": {"type": "integer", "description": "Optional Y coordinate."},
                "button": {"type": "string", "enum": ["left", "right", "middle"], "description": "Mouse button."},
                "double": {"type": "boolean", "description": "Double-click if true."},
            },
            "required": [],
        },
    },
    {
        "name": "type_text",
        "description": "Type text (English or Chinese) into the currently focused window. Requires PC Control enabled in Settings.",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to type."}
            },
            "required": ["text"],
        },
    },
    {
        "name": "press_hotkey",
        "description": "Press a keyboard key or shortcut combo (e.g. 'enter', 'ctrl+t', 'ctrl+l', 'alt+tab'). Requires PC Control enabled.",
        "parameters": {
            "type": "object",
            "properties": {
                "keys": {"type": "string", "description": "Key combo joined with '+'."}
            },
            "required": ["keys"],
        },
    },
    {
        "name": "scroll_screen",
        "description": "Scroll the active window up (positive) or down (negative). Requires PC Control enabled.",
        "parameters": {
            "type": "object",
            "properties": {
                "amount": {"type": "integer", "description": "Scroll steps (positive=up, negative=down)."}
            },
            "required": ["amount"],
        },
    },
    {
        "name": "explorer_find_and_inspect",
        "description": (
            "OpenClaw-style autonomous File Explorer workflow using J.A.R.V.I.S.'s dedicated BLUE AI cursor "
            "(without hijacking the user's real mouse). From ONE prompt it: opens File Explorer at the target "
            "folder/drive, moves the blue cursor to the top-right search bar, searches for the filename (e.g. "
            "xxx.exe), highlights the found file, and right-clicks to open its Properties (內容) dialog (or selects/opens it)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Filename or wildcard to search for (e.g. 'setup.exe', '*.exe', 'report').",
                },
                "search_dir": {
                    "type": "string",
                    "description": "Folder or drive to search in (e.g. 'D:\\', 'C:\\Users', '下載', '桌面', 'Documents', or empty for mounted workspace).",
                },
                "action": {
                    "type": "string",
                    "enum": ["properties", "select", "open"],
                    "description": "What to do after finding the file: 'properties' (open File Properties/內容, default), 'select' (highlight in Explorer), or 'open' (launch/open file).",
                },
            },
            "required": ["query"],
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
        on_cursor_action: Optional[Callable[[int, int, str, str], None]] = None,
    ) -> None:
        self.get_workspace_dir = get_workspace_dir
        self.capture_screen_cb = capture_screen_cb
        self.confirm_cb = confirm_cb
        self.confirm_writes = confirm_writes
        self.confirm_deletes = confirm_deletes
        self.get_config = get_config
        self.on_cursor_action = on_cursor_action
        # Stores the most recent captured screenshot data URL for the AI loop to attach
        self.last_captured_image_b64: Optional[str] = None
        self.last_captured_summary: Optional[str] = None

    def _emit_cursor(self, x: int, y: int, label: str, click: str = "") -> None:
        if self.on_cursor_action is not None:
            try:
                self.on_cursor_action(int(x), int(y), str(label), str(click))
            except Exception:
                pass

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

    def _check_web_allowed(self, url: str) -> Optional[str]:
        if self.get_config is None:
            return None
        from .pc_control import check_domain_permission

        cfg = self.get_config()
        allowed, reason = check_domain_permission(
            url,
            allowed_raw=getattr(cfg, "allowed_domains", ""),
            blocked_raw=getattr(cfg, "blocked_domains", ""),
        )
        return None if allowed else reason

    def _tool_open_website(self, args: Dict[str, Any]) -> str:
        url = validate_http_url(str(args.get("url", "")))
        deny = self._check_web_allowed(url)
        if deny:
            return f"DENIED: {deny}"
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
        deny = self._check_web_allowed(url)
        if deny:
            return f"DENIED: {deny}"
        webbrowser.open(url, new=2)
        return f"Opened {engine} search in browser for '{query}': {url}"

    def _tool_fetch_webpage(self, args: Dict[str, Any]) -> str:
        url = validate_http_url(str(args.get("url", "")))
        deny = self._check_web_allowed(url)
        if deny:
            return f"DENIED: {deny}"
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

    def _require_pc_control(self, action_desc: str) -> Optional[str]:
        if self.get_config is None:
            return "DENIED: PC Control configuration is not connected."
        cfg = self.get_config()
        if not getattr(cfg, "allow_pc_control", False):
            return (
                "DENIED: PC Cursor Control is currently OFF. "
                "Turn on 'PC Control' in the HUD or Settings → PC CONTROL & PERMISSIONS."
            )
        if getattr(cfg, "confirm_pc_actions", True) and self.confirm_cb is not None:
            ok = self.confirm_cb("Allow PC Action?", f"J.A.R.V.I.S. wants to:\n\n{action_desc}")
            if not ok:
                return f"CANCELLED by user: {action_desc}"
        return None

    def _tool_launch_app(self, args: Dict[str, Any]) -> str:
        app_name = str(args.get("app_name", "")).strip()
        if not app_name:
            raise ValueError("app_name cannot be empty.")
        from .pc_control import check_app_permission, launch_application

        if self.get_config is not None:
            cfg = self.get_config()
            allowed, reason = check_app_permission(
                app_name,
                allowed_raw=getattr(cfg, "allowed_apps", ""),
                blocked_raw=getattr(cfg, "blocked_apps", ""),
            )
            if not allowed:
                return f"DENIED: {reason}"
            if getattr(cfg, "confirm_pc_actions", True) and self.confirm_cb is not None:
                if not self.confirm_cb("Launch Application?", f"Open '{app_name}'?"):
                    return f"CANCELLED by user: launching '{app_name}' was declined."
        return launch_application(app_name)

    def _tool_move_mouse(self, args: Dict[str, Any]) -> str:
        x, y = int(args["x"]), int(args["y"])
        deny = self._require_pc_control(f"Move AI blue cursor to ({x}, {y})")
        if deny:
            return deny
        self._emit_cursor(x, y, f"移動游標至 ({x}, {y})", "")
        cfg = self.get_config() if self.get_config else None
        if cfg and getattr(cfg, "virtual_cursor_only", True):
            return f"Moved dedicated BLUE AI cursor to ({x}, {y}) without hijacking your real mouse."
        from .pc_control import move_mouse_smooth

        tx, ty = move_mouse_smooth(x, y)
        return f"Moved mouse cursor to ({tx}, {ty})."

    def _tool_click_mouse(self, args: Dict[str, Any]) -> str:
        x = int(args["x"]) if "x" in args and args["x"] is not None else None
        y = int(args["y"]) if "y" in args and args["y"] is not None else None
        button = str(args.get("button", "left"))
        double = bool(args.get("double", False))
        loc = f"({x}, {y})" if (x is not None and y is not None) else "current cursor position"
        deny = self._require_pc_control(f"{'Double-click' if double else 'Click'} {button} mouse at {loc}")
        if deny:
            return deny
        if x is not None and y is not None:
            action_txt = f"{'雙擊' if double else '點擊'} {'右鍵' if button == 'right' else '左鍵'}"
            self._emit_cursor(x, y, action_txt, button)
        cfg = self.get_config() if self.get_config else None
        if cfg and getattr(cfg, "virtual_cursor_only", True):
            return (
                f"Displayed dedicated BLUE AI cursor {button} click at {loc}. "
                "Real mouse was kept free because 'Virtual Blue Cursor Only' is ON. "
                "For File Explorer searches and Properties, use explorer_find_and_inspect."
            )
        from .pc_control import click_mouse

        return click_mouse(x=x, y=y, button=button, double=double)

    def _tool_type_text(self, args: Dict[str, Any]) -> str:
        text = str(args.get("text", ""))
        preview = text[:120] + ("..." if len(text) > 120 else "")
        deny = self._require_pc_control(f"Type text into active window:\n{preview}")
        if deny:
            return deny
        from .pc_control import type_text_unicode

        return type_text_unicode(text)

    def _tool_press_hotkey(self, args: Dict[str, Any]) -> str:
        keys = str(args.get("keys", "")).strip()
        deny = self._require_pc_control(f"Press keyboard shortcut: {keys}")
        if deny:
            return deny
        from .pc_control import press_hotkey

        return press_hotkey(keys)

    def _tool_scroll_screen(self, args: Dict[str, Any]) -> str:
        amount = int(args.get("amount", -5))
        deny = self._require_pc_control(f"Scroll screen by {amount} step(s)")
        if deny:
            return deny
        from .pc_control import scroll_screen

        return scroll_screen(amount)

    def _tool_explorer_find_and_inspect(self, args: Dict[str, Any]) -> str:
        """OpenClaw-style one-prompt File Explorer search -> select -> right-click Properties."""
        import time as _time

        query = str(args.get("query", "")).strip()
        if not query:
            raise ValueError("query cannot be empty.")
        raw_dir = str(args.get("search_dir", "")).strip()
        action = str(args.get("action", "properties")).strip().lower()
        if action not in ("properties", "select", "open"):
            action = "properties"

        if self.get_config is not None:
            cfg = self.get_config()
            if not getattr(cfg, "allow_pc_control", False):
                return (
                    "DENIED: OpenClaw / PC Control is currently OFF. "
                    "Turn on 'PC CURSOR' in the HUD sidebar or Settings → PC CONTROL & RULES."
                )
            from .pc_control import check_app_permission

            allowed, reason = check_app_permission(
                "explorer",
                allowed_raw=getattr(cfg, "allowed_apps", ""),
                blocked_raw=getattr(cfg, "blocked_apps", ""),
            )
            if not allowed:
                return f"DENIED: {reason}"
            if getattr(cfg, "confirm_pc_actions", True) and self.confirm_cb is not None:
                desc = (
                    f"Run File Explorer autonomous search:\n"
                    f"• Folder: {raw_dir or self.get_workspace_dir() or 'Home'}\n"
                    f"• Search: {query}\n"
                    f"• Action: {action}"
                )
                if not self.confirm_cb("OpenClaw File Explorer", desc):
                    return f"CANCELLED by user: Explorer search for '{query}' was declined."

        from .pc_control import (
            find_files_fast,
            get_explorer_window_rect,
            get_screen_size,
            open_explorer_folder,
            open_explorer_select,
            open_file_properties_windows,
            resolve_search_directory,
        )

        target_dir = resolve_search_directory(raw_dir, fallback_workspace=self.get_workspace_dir())
        if not os.path.isdir(target_dir):
            return f"Folder not found: '{target_dir}'."

        sw, sh = get_screen_size()
        # Step 1: Open File Explorer & animate blue AI cursor
        self._emit_cursor(int(sw * 0.28), int(sh * 0.22), f"正在打開檔案總管：{os.path.basename(target_dir) or target_dir}", "left")
        open_explorer_folder(target_dir)
        _time.sleep(0.95)

        # Step 2: Glide blue AI cursor to Explorer's top-right search bar
        rect = get_explorer_window_rect()
        if rect:
            left, top, right, bottom = rect
            search_x = max(left + 120, right - 150)
            search_y = top + 72
            result_x = left + max(260, int((right - left) * 0.42))
            result_y = top + 185
        else:
            search_x = int(sw * 0.78)
            search_y = int(sh * 0.16)
            result_x = int(sw * 0.42)
            result_y = int(sh * 0.32)

        self._emit_cursor(search_x, search_y, "點擊右上角搜尋欄...", "left")
        _time.sleep(0.65)

        # Step 3: Show typing query and perform fast accurate search on disk
        self._emit_cursor(search_x, search_y, f"正在搜尋：{query}", "")
        matches = find_files_fast(target_dir, query, max_results=12, max_seconds=8.0)

        if not matches:
            self._emit_cursor(result_x, result_y, f"找不到符合「{query}」的檔案", "")
            return f"Searched '{target_dir}' for '{query}', but no matching files were found."

        best = matches[0]
        fname = os.path.basename(best)

        # Step 4: Highlight the found file inside File Explorer
        self._emit_cursor(result_x, result_y, f"找到檔案：{fname}", "left")
        open_explorer_select(best)
        _time.sleep(0.85)

        # Refresh position if Explorer repositioned
        rect2 = get_explorer_window_rect()
        if rect2:
            left, top, right, bottom = rect2
            result_x = left + max(260, int((right - left) * 0.42))
            result_y = top + 185

        # Step 5: Perform requested action (default: right-click -> Properties / 內容)
        if action == "properties":
            self._emit_cursor(result_x, result_y, f"右鍵開啟「{fname}」內容...", "right")
            _time.sleep(0.45)
            opened = open_file_properties_windows(best)
            action_note = (
                "Opened native Windows File Properties (內容) dialog"
                if opened
                else "Selected file in Explorer (Properties API unavailable on this OS)"
            )
        elif action == "open":
            self._emit_cursor(result_x, result_y, f"正在開啟：{fname}", "left")
            _time.sleep(0.35)
            open_path_with_os(Path(best))
            action_note = "Opened file with default application"
        else:
            self._emit_cursor(result_x, result_y, f"已選取：{fname}", "left")
            action_note = "Highlighted file in File Explorer"

        extra = ""
        if len(matches) > 1:
            others = "\n".join(f"  - {m}" for m in matches[1:6])
            extra = f"\nOther matches ({len(matches) - 1} more):\n{others}"

        return (
            f"Completed File Explorer workflow using dedicated blue AI cursor (your real mouse was NOT hijacked).\n"
            f"- Searched folder: {target_dir}\n"
            f"- Query: {query}\n"
            f"- Found file: {best}\n"
            f"- Result: {action_note}{extra}"
        )

