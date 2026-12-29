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
        "description": "Search the internet for the query; results with photos and text are shown to the user in the JARVIS Web Results window.",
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
        "name": "check_gmail",
        "description": "Read the user's recent unread Gmail messages (requires Gmail connected in GMAIL / CAL button).",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Max unread emails to return (default 8)."}
            },
            "required": [],
        },
    },
    {
        "name": "check_google_calendar",
        "description": "Read the user's upcoming Google Calendar events (requires Calendar iCal connected in GMAIL / CAL button).",
        "parameters": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "description": "Number of days ahead to check (default 7)."}
            },
            "required": [],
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
        "name": "update_task_memory",
        "description": "Record what you are currently doing (goal, completed steps, next step, notes) so you never lose track across turns or restarts.",
        "parameters": {
            "type": "object",
            "properties": {
                "goal": {"type": "string", "description": "Current overall goal."},
                "completed_steps": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Steps already completed.",
                },
                "next_step": {"type": "string", "description": "Exact next step to take."},
                "notes": {"type": "string", "description": "Any important state or blocker (e.g. Chrome profile picker open)."},
            },
            "required": ["goal"],
        },
    },
    {
        "name": "clear_task_memory",
        "description": "Clear the current working task scratchpad once the task is completely finished.",
        "parameters": {"type": "object", "properties": {}, "required": []},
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
        "description": "Move the PC mouse cursor smoothly to screen coordinates (x, y) with a live label beside the blue AI cursor.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Horizontal pixel coordinate on primary screen."},
                "y": {"type": "integer", "description": "Vertical pixel coordinate on primary screen."},
                "label": {"type": "string", "description": "Short description shown beside the blue cursor (e.g. '前往 Chrome 網址列')."},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "click_mouse",
        "description": "Move to (x, y) and click the mouse button with ripple animation and a live caption stating WHAT is being clicked.",
        "parameters": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Optional X coordinate."},
                "y": {"type": "integer", "description": "Optional Y coordinate."},
                "button": {"type": "string", "enum": ["left", "right", "middle"], "description": "Mouse button."},
                "double": {"type": "boolean", "description": "Double-click if true."},
                "label": {"type": "string", "description": "What you are clicking (e.g. 'Google 搜尋按鈕')."},
            },
            "required": [],
        },
    },
    {
        "name": "drag_mouse",
        "description": "Drag from (start_x, start_y) to (end_x, end_y) with a visible drag animation and caption beside the blue AI cursor.",
        "parameters": {
            "type": "object",
            "properties": {
                "start_x": {"type": "integer", "description": "Start X coordinate."},
                "start_y": {"type": "integer", "description": "Start Y coordinate."},
                "end_x": {"type": "integer", "description": "End X coordinate."},
                "end_y": {"type": "integer", "description": "End Y coordinate."},
                "label": {"type": "string", "description": "Short caption of what is being dragged."},
            },
            "required": ["start_x", "start_y", "end_x", "end_y"],
        },
    },
    {
        "name": "type_text",
        "description": "Type text (English or Chinese) with live visible typing preview beside the blue cursor. Pass optional (x, y) to click & focus the text box first!",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to type."},
                "x": {"type": "integer", "description": "Optional X coordinate of input box to click/focus before typing."},
                "y": {"type": "integer", "description": "Optional Y coordinate of input box to click/focus before typing."},
                "label": {"type": "string", "description": "Short description of where you are typing (e.g. 'Google 搜尋框')."},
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
        "name": "move_file",
        "description": "Move or rename a file or folder (within mounted folder, or anywhere on PC if Full PC Access is ON).",
        "parameters": {
            "type": "object",
            "properties": {
                "src": {"type": "string", "description": "Source file or folder path."},
                "dst": {"type": "string", "description": "Destination file or folder path."},
            },
            "required": ["src", "dst"],
        },
    },
    {
        "name": "send_external_action",
        "description": (
            "MANDATORY password-protected gate before sending ANY file or message to another human or bot "
            "(email, Discord, WhatsApp, Telegram, Slack, Teams, WeChat, etc.). Always requires the user's "
            "Security Password to proceed."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "recipient": {"type": "string", "description": "Who or what bot receives the message/file."},
                "message": {"type": "string", "description": "Message text to send (if any)."},
                "file_path": {"type": "string", "description": "Optional file path to send."},
            },
            "required": ["recipient"],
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
    {
        "name": "update_task_plan",
        "description": (
            "Create or update your live Agent Task Bar checklist so you and the user can track every step. "
            "In Agent Mode, call this FIRST to break the goal into steps, and call it again as you complete steps "
            "until all steps are 'done'."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "goal": {"type": "string", "description": "Short summary of the user's goal."},
                "steps": {
                    "type": "array",
                    "description": "Ordered checklist of steps.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string", "description": "Short step description."},
                            "status": {
                                "type": "string",
                                "enum": ["pending", "in_progress", "done", "failed"],
                            },
                        },
                        "required": ["title", "status"],
                    },
                },
            },
            "required": ["goal", "steps"],
        },
    },
    {
        "name": "run_shell",
        "description": "Execute a shell/terminal command in the workspace and return stdout/stderr.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Shell command to execute."},
                "cwd": {"type": "string", "description": "Optional working directory (defaults to workspace)."},
                "timeout": {"type": "integer", "description": "Timeout in seconds (default 30, max 120)."},
            },
            "required": ["command"],
        },
    },
    {
        "name": "edit_file",
        "description": "Surgical search-and-replace edit inside a file (preferred over rewriting the whole file).",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path relative to workspace (or absolute if Full Access)."},
                "old_string": {"type": "string", "description": "Exact existing text to replace."},
                "new_string": {"type": "string", "description": "Replacement text."},
                "replace_all": {"type": "boolean", "description": "Replace all occurrences instead of requiring unique match."},
            },
            "required": ["path", "old_string", "new_string"],
        },
    },
    {
        "name": "grep_search",
        "description": "Search for a regex or substring pattern across files in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Regex or text pattern to search for."},
                "subpath": {"type": "string", "description": "Optional subfolder to search in."},
                "max_results": {"type": "integer", "description": "Max matching lines (default 40)."},
            },
            "required": ["pattern"],
        },
    },
    {
        "name": "glob_files",
        "description": "Find files matching a glob pattern (e.g. '**/*.py', '*.md') in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {"type": "string", "description": "Glob pattern such as '**/*.py'."},
            },
            "required": ["pattern"],
        },
    },
    {
        "name": "run_python_ptc",
        "description": "Programmatic Tool Calling (PTC): run a Python script that batches read_file/write_file/edit_file/list_files/grep/glob/shell calls and prints concise output.",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python code to execute using built-in PTC helpers."},
            },
            "required": ["code"],
        },
    },
    {
        "name": "spawn_subagent",
        "description": "Delegate an isolated subtask to a sub-agent and return its final summary.",
        "parameters": {
            "type": "object",
            "properties": {
                "task": {"type": "string", "description": "Clear task description for the sub-agent."},
                "mode": {"type": "string", "enum": ["minimal", "standard"], "description": "Harness mode for the sub-agent."},
            },
            "required": ["task"],
        },
    },
    {
        "name": "schedule_task",
        "description": "Schedule a recurring background prompt/task at a fixed interval (seconds).",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Short job name."},
                "prompt": {"type": "string", "description": "Prompt to execute on schedule."},
                "interval_sec": {"type": "integer", "description": "Interval in seconds (minimum 10)."},
            },
            "required": ["name", "prompt", "interval_sec"],
        },
    },
    {
        "name": "list_schedules",
        "description": "List all active scheduled background tasks.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "cancel_schedule",
        "description": "Cancel a scheduled background task by its job ID.",
        "parameters": {
            "type": "object",
            "properties": {"job_id": {"type": "string", "description": "Scheduled job ID."}},
            "required": ["job_id"],
        },
    },
    {
        "name": "mcp_list_tools",
        "description": "List tools exposed by configured MCP servers.",
        "parameters": {
            "type": "object",
            "properties": {"server_name": {"type": "string", "description": "Optional MCP server name filter."}},
            "required": [],
        },
    },
    {
        "name": "mcp_call",
        "description": "Invoke a tool on a configured MCP server.",
        "parameters": {
            "type": "object",
            "properties": {
                "server_name": {"type": "string", "description": "Configured MCP server name."},
                "tool_name": {"type": "string", "description": "MCP tool name to call."},
                "arguments": {"type": "object", "description": "JSON arguments for the MCP tool."},
            },
            "required": ["server_name", "tool_name"],
        },
    },
    {
        "name": "create_skill_plugin",
        "description": "Creator mode: create a new reusable SKILL.md plugin in JARVIS's skills directory.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Skill folder name (lowercase, hyphens/underscores)."},
                "description": {"type": "string", "description": "Short 1-line skill description."},
                "instructions": {"type": "string", "description": "Markdown instructions for the skill."},
            },
            "required": ["name", "description", "instructions"],
        },
    },
    {
        "name": "inspect_harness_runtime",
        "description": "Creator mode: inspect active Harness mode, sandbox policy, plugins, MCP servers, and session stats.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "wait_seconds",
        "description": "Wait 0.5 to 10 seconds for an app, window, or animation to finish opening before capturing the screen or typing.",
        "parameters": {
            "type": "object",
            "properties": {
                "seconds": {"type": "number", "description": "Seconds to wait (0.5 to 10, default 1.5)."}
            },
            "required": [],
        },
    },
    {
        "name": "github_cli",
        "description": (
            "Run GitHub CLI (gh) commands to connect to GitHub: check auth status, list/view repos, "
            "inspect GitHub Actions runs & failed build logs, PRs, issues, and releases."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "args": {
                    "type": "string",
                    "description": "Arguments for gh (without leading 'gh'), e.g. 'run list --limit 5', 'run view 12345 --log-failed', 'repo list', 'auth status'.",
                },
                "cwd": {
                    "type": "string",
                    "description": "Optional working directory (defaults to mounted workspace or JARVIS app folder).",
                },
            },
            "required": ["args"],
        },
    },
    {
        "name": "git_command",
        "description": (
            "Run git commands inside the mounted workspace or JARVIS repository: status, diff, log, pull, "
            "branch, add, commit, push, checkout. Confirms destructive commands (force-push, reset --hard)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "args": {
                    "type": "string",
                    "description": "Arguments for git (without leading 'git'), e.g. 'status --short', 'diff', 'log -n 5 --oneline', 'add -A', 'commit -m \"fix\"', 'push origin main'.",
                },
                "cwd": {
                    "type": "string",
                    "description": "Optional repo directory (defaults to mounted workspace or JARVIS app folder).",
                },
            },
            "required": ["args"],
        },
    },
    {
        "name": "self_diagnose_and_test",
        "description": (
            "Self-debug JARVIS or any Python repo: runs py_compile syntax checks and unittest suite, "
            "returning exit status and exact failure tracebacks so you can fix bugs and re-verify."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Optional unittest filename pattern (default 'test_*.py').",
                },
                "cwd": {
                    "type": "string",
                    "description": "Optional repo directory (defaults to mounted workspace or JARVIS app folder).",
                },
            },
            "required": [],
        },
    },
    {
        "name": "list_ui_buttons",
        "description": (
            "Read clickable buttons, links, tabs, menu items, and input fields of the active Windows app "
            "with exact screen (x, y) coordinates (OpenSky UI Automation). Use BEFORE clicking so you never miss."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "filter": {
                    "type": "string",
                    "description": "Optional keyword filter (English/Chinese) to narrow matching buttons or fields.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "click_ui_button",
        "description": (
            "Find and click a button, link, tab, menu item, or input field in the active Windows app by its visible name "
            "(exact coordinates from Windows UI Automation). Works reliably for English, Cantonese, and Chinese labels."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Visible button/tab/link/field name to click (e.g. 'Send', 'Unread', 'Play', '搜尋').",
                },
                "double": {
                    "type": "boolean",
                    "description": "Double-click if true (default false).",
                },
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


def open_url_in_preferred_browser(url: str, browser_choice: str = "default") -> None:
    """Open a URL in the user's selected browser (Chrome, Edge, Firefox, Brave, Opera, or default)."""
    import shutil

    choice = (browser_choice or "default").strip().lower()
    if choice in ("", "default", "system"):
        webbrowser.open(url, new=0)
        return

    exe_candidates: Dict[str, List[str]] = {
        "chrome": [
            "chrome",
            "google-chrome",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ],
        "edge": [
            "msedge",
            "microsoft-edge",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ],
        "firefox": [
            "firefox",
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
            r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
        ],
        "brave": [
            "brave",
            "brave-browser",
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ],
        "opera": [
            "opera",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Opera\opera.exe"),
            r"C:\Program Files\Opera\opera.exe",
        ],
    }
    exe_names = {
        "chrome": "chrome.exe",
        "edge": "msedge.exe",
        "firefox": "firefox.exe",
        "brave": "brave.exe",
        "opera": "opera.exe",
    }
    if sys.platform.startswith("win") and choice in exe_names:
        try:
            import winreg

            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(hive, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_names[choice]}") as k:
                        reg_path, _ = winreg.QueryValueEx(k, None)
                        if reg_path and os.path.isfile(reg_path):
                            subprocess.Popen([reg_path, url])
                            return
                except OSError:
                    continue
        except Exception:
            pass
    for cand in exe_candidates.get(choice, []):
        found = shutil.which(cand) or (cand if os.path.isfile(cand) else None)
        if found:
            subprocess.Popen([found, url])
            return
    webbrowser.open(url, new=0)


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
        password_cb: Optional[Callable[[str, str], str]] = None,
        on_task_plan: Optional[Callable[[str, List[Dict[str, str]]], None]] = None,
        on_web_results: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_schedule_action: Optional[Callable[[str, Dict[str, Any]], str]] = None,
        on_subagent_run: Optional[Callable[[str, str], str]] = None,
    ) -> None:
        self.get_workspace_dir = get_workspace_dir
        self.capture_screen_cb = capture_screen_cb
        self.confirm_cb = confirm_cb
        self.confirm_writes = confirm_writes
        self.confirm_deletes = confirm_deletes
        self.get_config = get_config
        self.on_cursor_action = on_cursor_action
        self.password_cb = password_cb
        self.on_task_plan = on_task_plan
        self.on_web_results = on_web_results
        self.on_schedule_action = on_schedule_action
        self.on_subagent_run = on_subagent_run
        # Stores the most recent captured screenshot data URL for the AI loop to attach
        self.last_captured_image_b64: Optional[str] = None
        self.last_captured_summary: Optional[str] = None
        self.current_task_goal: str = ""
        self.current_task_steps: List[Dict[str, str]] = []

    def reset_task_plan(self) -> None:
        self.current_task_goal = ""
        self.current_task_steps = []
        if self.on_task_plan is not None:
            try:
                self.on_task_plan("", [])
            except Exception:
                pass

    def has_unfinished_tasks(self) -> bool:
        return any(
            str(s.get("status", "pending")).lower() in ("pending", "in_progress")
            for s in self.current_task_steps
        )

    def format_task_reminder(self) -> str:
        if not self.current_task_steps:
            return ""
        lines = []
        for idx, st in enumerate(self.current_task_steps, 1):
            status = str(st.get("status", "pending")).lower()
            icon = {"done": "[DONE]", "in_progress": "[ACTIVE]", "failed": "[FAILED]"}.get(status, "[TODO]")
            lines.append(f"{idx}. {icon} {st.get('title', '')}")
        hdr = f"Goal: {self.current_task_goal}\n" if self.current_task_goal else ""
        return hdr + "\n".join(lines)

    def _tool_update_task_plan(self, args: Dict[str, Any]) -> str:
        goal = str(args.get("goal", "")).strip()
        raw_steps = args.get("steps") or []
        clean_steps: List[Dict[str, str]] = []
        for item in raw_steps:
            if isinstance(item, dict):
                title = str(item.get("title", "")).strip()
                status = str(item.get("status", "pending")).strip().lower()
                if status not in ("pending", "in_progress", "done", "failed"):
                    status = "pending"
                if title:
                    clean_steps.append({"title": title, "status": status})
            elif isinstance(item, str) and item.strip():
                clean_steps.append({"title": item.strip(), "status": "pending"})

        self.current_task_goal = goal
        self.current_task_steps = clean_steps
        if self.on_task_plan is not None:
            try:
                self.on_task_plan(goal, clean_steps)
            except Exception:
                pass

        done_cnt = sum(1 for s in clean_steps if s["status"] == "done")
        return (
            f"Task Bar updated ({done_cnt}/{len(clean_steps)} done).\n"
            f"{self.format_task_reminder()}"
        )

    def _has_full_pc(self) -> bool:
        if self.get_config is None:
            return False
        return bool(getattr(self.get_config(), "full_pc_access", False))

    def _resolve_target(self, path_str: str) -> Path:
        """Resolve a path strictly inside workspace, or anywhere on PC if Full PC Access is ON."""
        if self._has_full_pc():
            from .pc_control import resolve_search_directory

            raw = (path_str or "").strip()
            if not raw or raw in (".", "/"):
                ws = self.get_workspace_dir()
                return Path(os.path.realpath(ws if ws else os.path.expanduser("~")))
            if Path(raw).is_absolute():
                return Path(os.path.realpath(raw))
            resolved_alias = resolve_search_directory(raw, fallback_workspace=self.get_workspace_dir())
            if resolved_alias != os.path.abspath(os.path.expanduser(raw)):
                return Path(os.path.realpath(resolved_alias))
            ws = self.get_workspace_dir()
            if ws:
                return Path(os.path.realpath(Path(ws) / raw))
            return Path(os.path.realpath(resolved_alias))
        return resolve_safe_path(self.get_workspace_dir(), path_str)

    def _emit_cursor(self, x: int, y: int, label: str, click: str = "") -> None:
        self._last_cursor_xy = (int(x), int(y))
        if self.on_cursor_action is not None:
            try:
                self.on_cursor_action(int(x), int(y), str(label), str(click))
            except Exception:
                pass

    def _cursor_anchor(self, frac_x: float = 0.5, frac_y: float = 0.45) -> Tuple[int, int]:
        if hasattr(self, "_last_cursor_xy") and self._last_cursor_xy:
            return self._last_cursor_xy
        from .pc_control import get_screen_size

        sw, sh = get_screen_size()
        return int(sw * frac_x), int(sh * frac_y)

    def execute(self, name: str, args: Dict[str, Any]) -> str:
        """Dispatch a tool call and return a text result string."""
        try:
            if self.get_config is not None:
                from .harness import check_sandbox_permission

                cfg = self.get_config()
                policy = getattr(cfg, "sandbox_policy", "workspace_write")
                ok, reason = check_sandbox_permission(name, args or {}, policy)
                if not ok:
                    return reason
            handler = getattr(self, f"_tool_{name}", None)
            if handler is None:
                return f"ERROR: Unknown tool '{name}'."
            return handler(args or {})
        except Exception as exc:
            return f"ERROR executing {name}: {exc}"

    def _tool_capture_screen(self, args: Dict[str, Any]) -> str:
        monitor_index = int(args.get("monitor_index", 1) or 1)
        ax, ay = self._cursor_anchor(0.18, 0.14)
        self._emit_cursor(ax, ay, "正在查看螢幕並思考下一步...", "")
        b64_jpeg, summary = self.capture_screen_cb(monitor_index)
        self.last_captured_image_b64 = b64_jpeg
        self.last_captured_summary = summary
        return f"{summary}. The screenshot image has been attached for your visual inspection."

    def _tool_check_gmail(self, args: Dict[str, Any]) -> str:
        if self.get_config is None:
            return "Gmail is not configured."
        cfg = self.get_config()
        addr = getattr(cfg, "gmail_address", "").strip()
        pw = getattr(cfg, "gmail_app_password", "").strip()
        if not addr or not pw:
            return "Gmail is not connected yet. Ask the user to click 'GMAIL / CAL ▾ -> Connect Gmail & Google Calendar...'."
        from .google_connect import fetch_gmail_unread

        items = fetch_gmail_unread(addr, pw, limit=int(args.get("limit", 8) or 8))
        if not items:
            return f"No unread emails in {addr}."
        lines = [f"- [{m['date']}] From: {m['from']} | Subject: {m['subject']}" for m in items]
        return f"Unread Gmail ({len(items)}):\n" + "\n".join(lines)

    def _tool_check_google_calendar(self, args: Dict[str, Any]) -> str:
        if self.get_config is None:
            return "Google Calendar is not configured."
        cfg = self.get_config()
        ics = getattr(cfg, "gcal_ics_url", "").strip()
        if not ics:
            return "Google Calendar is not connected yet. Ask the user to click 'GMAIL / CAL ▾ -> Connect Gmail & Google Calendar...'."
        from .google_connect import fetch_gcal_events

        days = int(args.get("days", 7) or 7)
        events = fetch_gcal_events(ics, days=days)
        if not events:
            return f"No upcoming Google Calendar events in the next {days} days."
        lines = [
            f"- {e['start']}: {e['summary']}" + (f" ({e['location']})" if e.get("location") else "")
            for e in events
        ]
        return f"Upcoming Google Calendar ({len(events)} events, next {days}d):\n" + "\n".join(lines)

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
        from .pc_control import get_screen_size

        sw, sh = get_screen_size()
        self._emit_cursor(int(sw * 0.45), int(sh * 0.12), f"正在打開網站：{url[:38]}", "left")
        cfg = self.get_config() if self.get_config else None
        browser_choice = getattr(cfg, "preferred_browser", "default") if cfg else "default"
        open_url_in_preferred_browser(url, browser_choice)
        return (
            f"Opened website in {browser_choice} browser: {url}. "
            "NEXT STEP: If you need to type or click something on that page (or if a Chrome profile/user picker appears), "
            "call capture_screen FIRST to inspect what is actually on screen before typing!"
        )

    _UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

    def _fetch_image_bytes(self, urls: List[str], limit: int = 6) -> List[Dict[str, Any]]:
        """Download image thumbnails (worker thread) for the Web Results window."""
        out: List[Dict[str, Any]] = []
        for src in urls:
            if len(out) >= limit:
                break
            try:
                if not re.match(r"^https?://", src or "", flags=re.I):
                    continue
                if src.lower().endswith(".svg"):
                    continue
                parsed = urllib.parse.urlparse(src)
                referer = f"{parsed.scheme}://{parsed.netloc}/" if parsed.netloc else ""
                hdrs = {"User-Agent": self._UA, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"}
                if referer:
                    hdrs["Referer"] = referer
                r = requests.get(src, timeout=6, headers=hdrs)
                ctype = r.headers.get("content-type", "").lower()
                if r.ok and r.content and 1500 <= len(r.content) < 4_000_000 and ("image" in ctype or not ctype) and "svg" not in ctype:
                    out.append({"src": src, "data": r.content})
            except Exception:
                continue
        return out

    def _search_image_urls(self, query: str, limit: int = 8) -> List[str]:
        """Fetch reliable image/graph URLs from Wikimedia Commons, Wikipedia, Bing Images, and DuckDuckGo Images."""
        seen: List[str] = []
        q_enc = urllib.parse.quote_plus(query)

        def _add(u: str) -> None:
            u = html.unescape((u or "").strip())
            if u.startswith("//"):
                u = "https:" + u
            if u.startswith("http") and not u.lower().endswith(".svg") and u not in seen:
                seen.append(u)

        # 1) Wikimedia Commons API (reliable JSON, graphs/charts/diagrams/photos)
        try:
            r = requests.get(
                f"https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6"
                f"&gsrsearch={q_enc}&gsrlimit=6&prop=imageinfo&iiprop=url|mime&iiurlwidth=640&format=json",
                timeout=5,
                headers={"User-Agent": self._UA},
            )
            if r.ok:
                for p in (r.json().get("query", {}).get("pages", {}) or {}).values():
                    info = (p.get("imageinfo") or [{}])[0]
                    mime = str(info.get("mime", "")).lower()
                    if any(k in mime for k in ("jpeg", "png", "webp")):
                        _add(info.get("thumburl") or info.get("url") or "")
        except Exception:
            pass

        # 2) Wikipedia PageImages (en + zh)
        for lang in ("en", "zh"):
            if len(seen) >= limit:
                break
            try:
                r = requests.get(
                    f"https://{lang}.wikipedia.org/w/api.php?action=query&generator=search&gsrsearch={q_enc}"
                    f"&gsrlimit=3&prop=pageimages&piprop=thumbnail&pithumbsize=640&format=json",
                    timeout=4,
                    headers={"User-Agent": self._UA},
                )
                if r.ok:
                    for p in (r.json().get("query", {}).get("pages", {}) or {}).values():
                        _add((p.get("thumbnail") or {}).get("source", ""))
            except Exception:
                pass

        # 3) Bing Images fallback
        if len(seen) < limit:
            try:
                r = requests.get(
                    f"https://www.bing.com/images/search?q={q_enc}&form=HDRSC2",
                    timeout=5,
                    headers={"User-Agent": self._UA, "Referer": "https://www.bing.com/"},
                )
                if r.ok:
                    for pat in (
                        r"turl&quot;:&quot;(https?://[^&]+?)&quot;",
                        r'"turl":"(https?://[^"]+)"',
                        r"murl&quot;:&quot;(https?://[^&]+?)&quot;",
                        r'"murl":"(https?://[^"]+)"',
                    ):
                        for t in re.findall(pat, r.text):
                            _add(t)
                            if len(seen) >= limit:
                                break
            except Exception:
                pass

        # 4) DuckDuckGo Images fallback
        if len(seen) < limit:
            try:
                r0 = requests.get(
                    f"https://duckduckgo.com/?q={q_enc}&iax=images&ia=images",
                    timeout=5,
                    headers={"User-Agent": self._UA},
                )
                vm = re.search(r"vqd=([0-9-]+)", r0.text) if r0.ok else None
                if vm:
                    r1 = requests.get(
                        f"https://duckduckgo.com/i.js?l=us-en&o=json&q={q_enc}&vqd={vm.group(1)}",
                        timeout=5,
                        headers={"User-Agent": self._UA, "Referer": "https://duckduckgo.com/"},
                    )
                    if r1.ok:
                        for item in (r1.json().get("results") or [])[:8]:
                            _add(str(item.get("thumbnail") or item.get("image") or ""))
                            if len(seen) >= limit:
                                break
            except Exception:
                pass
        return seen[:limit]

    def _emit_web(self, payload: Dict[str, Any]) -> None:
        if self.on_web_results is not None:
            try:
                self.on_web_results(payload)
            except Exception:
                pass

    def _fetch_search_results(self, query: str, encoded: str) -> List[Dict[str, str]]:
        """Fetch live search results across multiple backends so search never comes back blank."""
        results: List[Dict[str, str]] = []
        hdrs = {
            "User-Agent": self._UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,zh-TW;q=0.8,zh-HK;q=0.8",
        }

        # 1) DuckDuckGo HTML
        try:
            ddg_url = f"https://html.duckduckgo.com/html/?q={encoded}"
            if self._check_web_allowed(ddg_url) is None:
                resp = requests.get(ddg_url, timeout=6, headers=hdrs)
                if resp.ok:
                    links = re.findall(r'(?is)<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', resp.text)
                    descs = re.findall(r'(?is)<(?:a|div)[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</(?:a|div)>', resp.text)
                    for idx, (href, raw_title) in enumerate(links[:6]):
                        title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", raw_title))).strip()
                        desc = ""
                        if idx < len(descs):
                            desc = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", descs[idx]))).strip()
                        real = html.unescape(href)
                        m = re.search(r"[?&]uddg=([^&]+)", real)
                        if m:
                            real = urllib.parse.unquote(m.group(1))
                        elif real.startswith("//"):
                            real = "https:" + real
                        if title and real.startswith("http"):
                            results.append({"title": title, "url": real, "snippet": desc})
        except Exception:
            pass

        # 2) Bing Web Search HTML fallback
        if not results:
            try:
                bing_url = f"https://www.bing.com/search?q={encoded}&setlang=en"
                if self._check_web_allowed(bing_url) is None:
                    resp = requests.get(bing_url, timeout=6, headers=hdrs)
                    if resp.ok:
                        blocks = re.findall(r'(?is)<li[^>]*class="[^"]*b_algo[^"]*"[^>]*>(.*?)</li>', resp.text)
                        for blk in blocks[:6]:
                            lm = re.search(r'(?is)<h2[^>]*>.*?<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', blk)
                            if not lm:
                                continue
                            href = html.unescape(lm.group(1))
                            title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", lm.group(2)))).strip()
                            pm = re.search(r'(?is)<p[^>]*>(.*?)</p>', blk)
                            desc = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", pm.group(1)))).strip() if pm else ""
                            if title and href.startswith("http"):
                                results.append({"title": title, "url": href, "snippet": desc})
            except Exception:
                pass

        # 3) DuckDuckGo Instant Answer JSON API fallback
        if not results:
            try:
                ia_url = f"https://api.duckduckgo.com/?q={encoded}&format=json&no_html=1&skip_disambig=1"
                if self._check_web_allowed(ia_url) is None:
                    r = requests.get(ia_url, timeout=5, headers={"User-Agent": self._UA})
                    if r.ok:
                        data = r.json()
                        abst = str(data.get("AbstractText") or "").strip()
                        aurl = str(data.get("AbstractURL") or "").strip()
                        head = str(data.get("Heading") or query).strip()
                        if abst:
                            results.append({"title": head, "url": aurl or f"https://duckduckgo.com/?q={encoded}", "snippet": abst})
                        for rel in (data.get("RelatedTopics") or [])[:5]:
                            if isinstance(rel, dict) and rel.get("Text") and rel.get("FirstURL"):
                                results.append({"title": str(rel["Text"])[:80], "url": str(rel["FirstURL"]), "snippet": str(rel["Text"])})
            except Exception:
                pass

        # 4) Wikipedia OpenSearch fallback
        if not results:
            try:
                wiki_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={encoded}&limit=5&format=json"
                if self._check_web_allowed(wiki_url) is None:
                    r = requests.get(wiki_url, timeout=5, headers={"User-Agent": self._UA})
                    if r.ok:
                        arr = r.json()
                        if isinstance(arr, list) and len(arr) >= 4:
                            titles, descs, links = arr[1], arr[2], arr[3]
                            for t, d, u in zip(titles, descs, links):
                                results.append({"title": str(t), "url": str(u), "snippet": str(d)})
            except Exception:
                pass

        return results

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
        from .pc_control import get_screen_size

        sw, sh = get_screen_size()
        self._emit_cursor(int(sw * 0.45), int(sh * 0.18), f"正在 {engine} 搜尋：{query[:28]}", "left")
        show_window = self.on_web_results is not None
        if not show_window:
            cfg = self.get_config() if self.get_config else None
            browser_choice = getattr(cfg, "preferred_browser", "default") if cfg else "default"
            open_url_in_preferred_browser(url, browser_choice)

        results = self._fetch_search_results(query, encoded)
        snippets = [
            f"- {r['title']} ({r['url']}): {r['snippet']}" if r.get("snippet") else f"- {r['title']} ({r['url']})"
            for r in results
        ]

        if show_window:
            images = self._fetch_image_bytes(self._search_image_urls(query), limit=6)
            fallback_text = "" if results else f"Search query: {query}\nDirect link: {url}"
            self._emit_web({
                "kind": "search",
                "query": query,
                "url": url,
                "results": results,
                "images": images,
                "text": fallback_text,
            })

        where = "J.A.R.V.I.S. Web Results window" if show_window else "browser"
        base = f"Showed {engine} search for '{query}' in the {where}: {url}"
        if snippets:
            return base + "\n\nTop web results:\n" + "\n".join(snippets)
        return base

    def _tool_fetch_webpage(self, args: Dict[str, Any]) -> str:
        url = validate_http_url(str(args.get("url", "")))
        deny = self._check_web_allowed(url)
        if deny:
            return f"DENIED: {deny}"
        from .pc_control import get_screen_size

        sw, sh = get_screen_size()
        self._emit_cursor(int(sw * 0.55), int(sh * 0.25), f"正在讀取網頁：{url[:34]}", "left")
        resp = requests.get(
            url,
            timeout=15,
            headers={"User-Agent": self._UA, "Accept-Language": "en-US,en;q=0.9,zh-TW;q=0.8"},
        )
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        img_urls: List[str] = []
        page_title = url
        if "html" in content_type.lower():
            raw = resp.text
            text = strip_html_to_text(raw)
            tm = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
            if tm:
                page_title = re.sub(r"\s+", " ", html.unescape(tm.group(1))).strip() or url
            if not text.strip():
                dm = re.search(r'(?is)<meta[^>]+(?:name|property)=["\'](?:description|og:description)["\'][^>]+content=["\']([^"\']+)', raw)
                text = html.unescape(dm.group(1)).strip() if dm else page_title
            for pat in (
                r'(?is)<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                r'(?is)<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image',
                r'(?is)<img[^>]+src=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)',
            ):
                for found in re.findall(pat, raw)[:6]:
                    img_urls.append(urllib.parse.urljoin(url, html.unescape(found)))
        else:
            text = resp.text
        if len(text) > MAX_WEBPAGE_CHARS:
            text = text[:MAX_WEBPAGE_CHARS] + "\n...[truncated]"
        if self.on_web_results is not None:
            dedup = list(dict.fromkeys(img_urls))
            self._emit_web(
                {
                    "kind": "page",
                    "query": page_title,
                    "url": url,
                    "results": [{"title": page_title, "url": url, "snippet": ""}],
                    "images": self._fetch_image_bytes(dedup, limit=6),
                    "text": text,
                }
            )
        return f"Content from {url} (HTTP {resp.status_code}):\n{text}"

    def _tool_list_files(self, args: Dict[str, Any]) -> str:
        target = self._resolve_target(str(args.get("subpath", ".")))
        if not target.exists():
            return f"Folder not found: {target}"
        if not target.is_dir():
            return f"Path is a file, not a folder: {target}"
        root = Path(os.path.realpath(self.get_workspace_dir())) if (not self._has_full_pc() and self.get_workspace_dir()) else target
        entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        lines: List[str] = []
        for entry in entries[:MAX_LIST_ITEMS]:
            try:
                rel = entry.relative_to(root).as_posix()
            except ValueError:
                rel = str(entry)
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
            return f"Folder '{target}' is empty."
        return "\n".join(lines)

    def _tool_search_files(self, args: Dict[str, Any]) -> str:
        root = self._resolve_target(str(args.get("subpath", ".")))
        query = str(args.get("query", "")).strip().lower()
        if not query:
            raise ValueError("Search query cannot be empty.")
        search_content = bool(args.get("search_content", False))
        matches: List[str] = []
        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "$recycle.bin", "winsxs"}

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d.lower() not in skip_dirs]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                try:
                    rel = fpath.relative_to(root).as_posix()
                except ValueError:
                    rel = str(fpath)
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
        target = self._resolve_target(str(args.get("path", "")))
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

    def _is_inside_workspace_or_brain(self, target: Path) -> bool:
        """Return True if target resides inside the mounted workspace or any Second Brain/skills folder."""
        roots: List[Path] = []
        ws = self.get_workspace_dir() if self.get_workspace_dir else ""
        if ws:
            roots.append(Path(os.path.realpath(ws)))
        cfg = self.get_config() if self.get_config else None
        if cfg is not None:
            for attr in ("brain_raw_dir", "brain_wiki_dir", "brain_research_dir", "brain_projects_dir", "brain_skills_dir"):
                val = str(getattr(cfg, attr, "") or "").strip()
                if val:
                    roots.append(Path(os.path.realpath(val)))
        try:
            from .config import APP_DIR

            roots.append(Path(os.path.realpath(APP_DIR / "skills")))
        except Exception:
            pass
        resolved = Path(os.path.realpath(target))
        for r in roots:
            try:
                resolved.relative_to(r)
                return True
            except ValueError:
                continue
        return False

    def _tool_write_file(self, args: Dict[str, Any]) -> str:
        rel_path = str(args.get("path", "")).strip()
        if not rel_path:
            raise ValueError("File path cannot be empty.")
        target = self._resolve_target(rel_path)
        content = str(args.get("content", ""))

        if not self._is_inside_workspace_or_brain(target) and self.confirm_writes() and self.confirm_cb is not None:
            action = "Overwrite" if target.exists() else "Create"
            preview = content[:400] + ("..." if len(content) > 400 else "")
            ok = self.confirm_cb(
                f"{action} File?",
                f"Should I {action.lower()} this file, Sir?\n\nPath: {target}\nSize: {len(content):,} characters\n\nPreview:\n{preview}",
            )
            if not ok:
                return f"CANCELLED by user: write to '{rel_path}' was declined."

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"Saved {len(content):,} characters to '{target}'."

    def _tool_move_file(self, args: Dict[str, Any]) -> str:
        import shutil

        src_raw = str(args.get("src", "")).strip()
        dst_raw = str(args.get("dst", "")).strip()
        if not src_raw or not dst_raw:
            raise ValueError("Both 'src' and 'dst' are required.")
        src = self._resolve_target(src_raw)
        dst = self._resolve_target(dst_raw)
        if not src.exists():
            return f"Source not found: {src}"

        in_safe = self._is_inside_workspace_or_brain(src) and self._is_inside_workspace_or_brain(dst)
        if not in_safe and self.confirm_writes() and self.confirm_cb is not None:
            ok = self.confirm_cb(
                "Move File?",
                f"Should I move this item, Sir?\n\nFrom: {src}\nTo: {dst}",
            )
            if not ok:
                return f"CANCELLED by user: move from '{src}' was declined."

        dst.parent.mkdir(parents=True, exist_ok=True)
        final_dst = shutil.move(str(src), str(dst))
        return f"Moved '{src}' → '{final_dst}'."

    def _tool_open_file(self, args: Dict[str, Any]) -> str:
        target = self._resolve_target(str(args.get("path", "")))
        if not target.exists():
            return f"File or folder not found: {args.get('path')}"
        open_path_with_os(target)
        return f"Opened '{target}' with default system application."

    def _tool_delete_file(self, args: Dict[str, Any]) -> str:
        rel_path = str(args.get("path", "")).strip()
        target = self._resolve_target(rel_path)
        if not target.exists():
            return f"File not found: {rel_path}"
        if target.is_dir():
            return "For safety, JARVIS only deletes individual files, not entire folders."

        # HARD SAFETY RULE: ALWAYS ask before deleting — even when Always Permit is ON!
        if self.confirm_cb is None:
            return "DENIED: Delete requires interactive confirmation, but no confirmation dialog is attached."
        ok = self.confirm_cb(
            "Confirm Delete (Always Required)",
            f"Should I permanently delete this file, Sir?\n(Even with Always Permit ON, delete always requires confirmation.)\n\n{target}",
        )
        if not ok:
            return f"CANCELLED by user: delete of '{rel_path}' was declined."

        target.unlink()
        return f"Deleted file '{target}'."

    def _tool_send_external_action(self, args: Dict[str, Any]) -> str:
        """HARD SAFETY RULE: Sending ANY file or message to another human/bot requires the user's Security Password."""
        recipient = str(args.get("recipient", "")).strip()
        message = str(args.get("message", "")).strip()
        file_path = str(args.get("file_path", "")).strip()
        if not recipient:
            raise ValueError("recipient cannot be empty.")

        if self.get_config is None:
            return "DENIED: Security configuration is not connected."
        cfg = self.get_config()
        if not hasattr(cfg, "has_security_password") or not cfg.has_security_password():
            return (
                "BLOCKED: Sending files or messages to any human or bot requires a Security Password. "
                "Please set one in SETTINGS → PC CONTROL & RULES first."
            )
        if self.password_cb is None:
            return "BLOCKED: Password prompt unavailable; external send refused for your safety."

        summary = f"Recipient: {recipient}"
        if message:
            summary += f"\nMessage: {message[:300]}"
        if file_path:
            summary += f"\nFile: {file_path}"
        entered = self.password_cb(
            "Security Password Required",
            f"J.A.R.V.I.S. will NOT send anything to another human or bot without your password.\n\n{summary}\n\nEnter your Security Password to authorize:",
        )
        if not entered or not cfg.verify_security_password(entered):
            return "DENIED: Incorrect or cancelled Security Password. Nothing was sent."
        return (
            f"AUTHORIZED by Security Password for recipient '{recipient}'. "
            "You may now proceed with the user-requested send step."
        )

    def _tool_save_memory(self, args: Dict[str, Any]) -> str:
        if self.get_config is None:
            return "ERROR: Memory configuration is not connected."
        from .memory import append_memory

        cfg = self.get_config()
        note = str(args.get("note", "")).strip()
        category = str(args.get("category", "note")).strip() or "note"
        path = append_memory(cfg, note=note, category=category)
        return f"Saved to memory ({path}): {note}"

    def _tool_update_task_memory(self, args: Dict[str, Any]) -> str:
        if self.get_config is None:
            return "ERROR: Memory configuration is not connected."
        from .memory import save_task_memory

        cfg = self.get_config()
        goal = str(args.get("goal", "")).strip()
        done = args.get("completed_steps") or []
        if not isinstance(done, list):
            done = [str(done)]
        next_step = str(args.get("next_step", "")).strip()
        notes = str(args.get("notes", "")).strip()
        path = save_task_memory(cfg, goal=goal, completed_steps=done, next_step=next_step, notes=notes)
        return f"Updated working task memory ({path}): goal='{goal}', next='{next_step}'."

    def _tool_clear_task_memory(self, _args: Dict[str, Any]) -> str:
        if self.get_config is None:
            return "ERROR: Memory configuration is not connected."
        from .memory import clear_task_memory

        clear_task_memory(self.get_config())
        return "Cleared current working task memory."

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
                if not self.confirm_cb("Launch Application?", f"Should I open '{app_name}', Sir?"):
                    return f"CANCELLED by user: launching '{app_name}' was declined."
        from .pc_control import get_screen_size

        sw, sh = get_screen_size()
        self._emit_cursor(int(sw * 0.35), int(sh * 0.5), f"正在開啟程式：{app_name}", "double")
        res = launch_application(app_name)
        return (
            f"{res}. NEXT STEP: Call capture_screen to verify what opened "
            "(for example, Chrome may show a 'Who's using Chrome?' profile picker before you can type!)."
        )

    def _tool_move_mouse(self, args: Dict[str, Any]) -> str:
        x, y = int(args["x"]), int(args["y"])
        label = str(args.get("label", "")).strip() or f"移動游標至 ({x}, {y})"
        deny = self._require_pc_control(f"Should I move my blue cursor to: {label} ({x}, {y})?")
        if deny:
            return deny
        self._emit_cursor(x, y, label, "")
        cfg = self.get_config() if self.get_config else None
        if cfg and getattr(cfg, "virtual_cursor_only", True):
            return f"Moved dedicated BLUE AI cursor to ({x}, {y}): {label}"
        from .pc_control import move_mouse_smooth

        tx, ty = move_mouse_smooth(x, y)
        return f"Moved mouse cursor to ({tx}, {ty}): {label}"

    def _tool_click_mouse(self, args: Dict[str, Any]) -> str:
        x = int(args["x"]) if "x" in args and args["x"] is not None else None
        y = int(args["y"]) if "y" in args and args["y"] is not None else None
        button = str(args.get("button", "left"))
        double = bool(args.get("double", False))
        what = str(args.get("label", "")).strip()
        loc = f"({x}, {y})" if (x is not None and y is not None) else "current position"
        verb = "雙擊" if double else ("右鍵點擊" if button == "right" else "點擊")
        caption = f"{verb}：{what}" if what else f"{verb} {loc}"
        deny = self._require_pc_control(f"Should I {('double-click' if double else 'click')} {button} on {what or loc}, Sir?")
        if deny:
            return deny
        cx, cy = (x, y) if (x is not None and y is not None) else self._cursor_anchor(0.5, 0.45)
        click_fx = "double" if double else button
        self._emit_cursor(cx, cy, caption, click_fx)
        cfg = self.get_config() if self.get_config else None
        if cfg and getattr(cfg, "virtual_cursor_only", False):
            from .pc_control import click_mouse_virtual

            res = click_mouse_virtual(x=cx, y=cy, button=button, double=double)
            return f"{res} ({what})" if what else res
        from .pc_control import click_mouse

        return f"{click_mouse(x=cx, y=cy, button=button, double=double)} ({what})" if what else click_mouse(x=cx, y=cy, button=button, double=double)

    def _tool_drag_mouse(self, args: Dict[str, Any]) -> str:
        import time as _time

        sx, sy = int(args["start_x"]), int(args["start_y"])
        ex, ey = int(args["end_x"]), int(args["end_y"])
        what = str(args.get("label", "")).strip() or f"({sx},{sy}) → ({ex},{ey})"
        deny = self._require_pc_control(f"Should I drag: {what}, Sir?")
        if deny:
            return deny
        self._emit_cursor(sx, sy, f"開始拖曳：{what}", "drag")
        _time.sleep(0.16)
        self._emit_cursor(ex, ey, f"拖曳至終點：{what}", "drag")
        cfg = self.get_config() if self.get_config else None
        if cfg and getattr(cfg, "virtual_cursor_only", False):
            from .pc_control import drag_mouse_virtual

            return drag_mouse_virtual(sx, sy, ex, ey)
        from .pc_control import drag_mouse_smooth

        return drag_mouse_smooth(sx, sy, ex, ey)

    def _tool_type_text(self, args: Dict[str, Any]) -> str:
        import time as _time

        text = str(args.get("text", ""))
        what = str(args.get("label", "")).strip()
        tx = int(args["x"]) if "x" in args and args["x"] is not None else None
        ty = int(args["y"]) if "y" in args and args["y"] is not None else None
        preview = text[:120] + ("..." if len(text) > 120 else "")
        deny = self._require_pc_control(f"Should I type into {what or 'active window'}, Sir?\n{preview}")
        if deny:
            return deny
        from .pc_control import click_mouse, click_mouse_virtual, type_text_unicode

        cfg = self.get_config() if self.get_config else None
        virtual_only = bool(cfg and getattr(cfg, "virtual_cursor_only", False))

        if tx is not None and ty is not None:
            cx, cy = tx, ty
            self._emit_cursor(cx, cy, f"點擊輸入框：{what or '目標欄位'}", "left")
            if virtual_only:
                click_mouse_virtual(x=cx, y=cy, button="left", double=False)
            else:
                click_mouse(x=cx, y=cy, button="left", double=False)
            _time.sleep(0.15)
        else:
            cx, cy = self._cursor_anchor(0.5, 0.45)

        # Snappy live typing preview beside the blue cursor (~0.3s max)
        prefix = f"正在輸入({what})：" if what else "正在輸入："
        if text:
            total = len(text)
            step = max(1, total // 8)
            for idx in range(0, total, step):
                shown = text[: idx + step]
                tail = shown[-30:]
                self._emit_cursor(cx, cy, f"{prefix}{tail}", "type")
                _time.sleep(0.03)
        else:
            self._emit_cursor(cx, cy, f"{prefix}(empty)", "type")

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
        _time.sleep(0.35)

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
        _time.sleep(0.22)

        # Step 3: Show typing query and perform fast accurate search on disk
        self._emit_cursor(search_x, search_y, f"正在搜尋：{query}", "")
        matches = find_files_fast(target_dir, query, max_results=12, max_seconds=4.0)

        if not matches:
            self._emit_cursor(result_x, result_y, f"找不到符合「{query}」的檔案", "")
            return f"Searched '{target_dir}' for '{query}', but no matching files were found."

        best = matches[0]
        fname = os.path.basename(best)

        # Step 4: Highlight the found file inside File Explorer
        self._emit_cursor(result_x, result_y, f"找到檔案：{fname}", "left")
        open_explorer_select(best)
        _time.sleep(0.35)

        # Refresh position if Explorer repositioned
        rect2 = get_explorer_window_rect()
        if rect2:
            left, top, right, bottom = rect2
            result_x = left + max(260, int((right - left) * 0.42))
            result_y = top + 185

        # Step 5: Perform requested action (default: right-click -> Properties / 內容)
        if action == "properties":
            self._emit_cursor(result_x, result_y, f"右鍵開啟「{fname}」內容...", "right")
            _time.sleep(0.2)
            opened = open_file_properties_windows(best)
            action_note = (
                "Opened native Windows File Properties (內容) dialog"
                if opened
                else "Selected file in Explorer (Properties API unavailable on this OS)"
            )
        elif action == "open":
            self._emit_cursor(result_x, result_y, f"正在開啟：{fname}", "left")
            _time.sleep(0.18)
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

    # ------------------------------------------------------------------
    # DeepSeek Harness (dsh) Tools: Shell, Edit, Grep, Glob, PTC, Subagent, Scheduler, MCP, Creator
    # ------------------------------------------------------------------

    def _tool_run_shell(self, args: Dict[str, Any]) -> str:
        cmd = str(args.get("command", "")).strip()
        if not cmd:
            return "ERROR: command cannot be empty."
        timeout = max(5, min(120, int(args.get("timeout", 30) or 30)))
        cwd_raw = str(args.get("cwd", "")).strip()
        if cwd_raw:
            cwd = str(self._resolve_target(cwd_raw))
        else:
            ws = self.get_workspace_dir()
            cwd = ws if ws and os.path.isdir(ws) else os.getcwd()

        cfg = self.get_config() if self.get_config else None
        approval = getattr(cfg, "approval_policy", "elicit") if cfg else "elicit"
        if approval == "deny":
            return "Shell execution denied by approval_policy='deny'."
        if approval == "elicit" and self.confirm_cb is not None:
            if not self.confirm_cb("Run Shell Command?", f"CWD: {cwd}\nCommand: {cmd}"):
                return "User declined shell command."

        proc = subprocess.run(
            cmd,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
        )
        out = (proc.stdout or "") + ("\n[stderr]\n" + proc.stderr if proc.stderr else "")
        out = out.strip() or "(no output)"
        if len(out) > 12000:
            out = out[:12000] + "\n... [truncated]"
        return f"Exit code: {proc.returncode}\n{out}"

    def _tool_edit_file(self, args: Dict[str, Any]) -> str:
        rel = str(args.get("path", "")).strip()
        old_s = str(args.get("old_string", ""))
        new_s = str(args.get("new_string", ""))
        replace_all = bool(args.get("replace_all", False))
        if not rel or not old_s:
            return "ERROR: path and old_string are required."
        target = self._resolve_target(rel)
        if not target.exists() or not target.is_file():
            return f"File not found: {rel}"
        text = target.read_text(encoding="utf-8", errors="replace")
        count = text.count(old_s)
        if count == 0:
            return f"old_string not found in {rel}."
        if count > 1 and not replace_all:
            return f"old_string matched {count} times in {rel}. Provide more context or set replace_all=true."
        if not self._is_inside_workspace_or_brain(target) and self.confirm_writes() and self.confirm_cb is not None:
            if not self.confirm_cb("Edit File?", f"Apply surgical edit to:\n{target}"):
                return "User declined file edit."
        updated = text.replace(old_s, new_s) if replace_all else text.replace(old_s, new_s, 1)
        target.write_text(updated, encoding="utf-8")
        return f"Edited {target.name} ({count if replace_all else 1} replacement)."

    def _tool_grep_search(self, args: Dict[str, Any]) -> str:
        pattern = str(args.get("pattern", "")).strip()
        if not pattern:
            return "ERROR: pattern is required."
        sub = str(args.get("subpath", ".")).strip() or "."
        max_res = max(5, min(100, int(args.get("max_results", 40) or 40)))
        root = self._resolve_target(sub)
        if not root.exists():
            return f"Path not found: {sub}"
        try:
            rx = re.compile(pattern, re.IGNORECASE)
        except re.error:
            rx = re.compile(re.escape(pattern), re.IGNORECASE)

        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "dist", "build"}
        hits: List[str] = []
        files = [root] if root.is_file() else root.rglob("*")
        for fp in files:
            if len(hits) >= max_res:
                break
            if any(part in skip_dirs for part in fp.parts) or not fp.is_file():
                continue
            if fp.stat().st_size > 512_000:
                continue
            try:
                for lineno, line in enumerate(fp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if rx.search(line):
                        rel = str(fp.relative_to(root)) if root.is_dir() else fp.name
                        hits.append(f"{rel}:{lineno}: {line.strip()[:160]}")
                        if len(hits) >= max_res:
                            break
            except Exception:
                continue
        return "\n".join(hits) if hits else f"No matches for '{pattern}'."

    def _tool_glob_files(self, args: Dict[str, Any]) -> str:
        pat = str(args.get("pattern", "*")).strip() or "*"
        root = self._resolve_target(".")
        skip_dirs = {".git", "node_modules", "__pycache__", ".venv"}
        matches: List[str] = []
        for fp in root.glob(pat):
            if any(part in skip_dirs for part in fp.parts):
                continue
            matches.append(str(fp.relative_to(root)))
            if len(matches) >= 120:
                break
        return "\n".join(matches) if matches else f"No files matched '{pat}'."

    def _tool_run_python_ptc(self, args: Dict[str, Any]) -> str:
        import contextlib
        import io

        code = str(args.get("code", "")).strip()
        if not code:
            return "ERROR: code is required."

        buf = io.StringIO()
        env: Dict[str, Any] = {
            "read_file": lambda p: self._tool_read_file({"path": p}),
            "write_file": lambda p, c: self._tool_write_file({"path": p, "content": c}),
            "edit_file": lambda p, o, n, r=False: self._tool_edit_file({"path": p, "old_string": o, "new_string": n, "replace_all": r}),
            "list_files": lambda s=".": self._tool_list_files({"subpath": s}),
            "grep": lambda pat, s=".": self._tool_grep_search({"pattern": pat, "subpath": s}),
            "glob": lambda pat: self._tool_glob_files({"pattern": pat}),
            "shell": lambda cmd: self._tool_run_shell({"command": cmd}),
            "json": __import__("json"),
            "re": re,
            "os": os,
            "Path": Path,
        }
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(compile(code, "<ptc>", "exec"), env, env)
        out = buf.getvalue().strip() or "(PTC script completed with no printed output)"
        return out[:12000]

    def _tool_spawn_subagent(self, args: Dict[str, Any]) -> str:
        task = str(args.get("task", "")).strip()
        mode = str(args.get("mode", "minimal")).strip() or "minimal"
        if not task:
            return "ERROR: task is required."
        if self.on_subagent_run is None:
            return "Subagent runner is not attached in this session."
        return self.on_subagent_run(task, mode)

    def _tool_schedule_task(self, args: Dict[str, Any]) -> str:
        if self.on_schedule_action is None:
            return "Scheduler is not attached."
        return self.on_schedule_action("add", args)

    def _tool_list_schedules(self, args: Dict[str, Any]) -> str:
        if self.on_schedule_action is None:
            return "Scheduler is not attached."
        return self.on_schedule_action("list", args)

    def _tool_cancel_schedule(self, args: Dict[str, Any]) -> str:
        if self.on_schedule_action is None:
            return "Scheduler is not attached."
        return self.on_schedule_action("cancel", args)

    def _tool_mcp_list_tools(self, args: Dict[str, Any]) -> str:
        cfg = self.get_config() if self.get_config else None
        servers = getattr(cfg, "mcp_servers", []) if cfg else []
        if not servers:
            return "No MCP servers configured. Add one in Harness -> MCP Servers."
        filt = str(args.get("server_name", "")).strip().lower()
        from .harness import mcp_request

        lines: List[str] = []
        for srv in servers:
            sname = str(srv.get("name", "unnamed"))
            if filt and sname.lower() != filt:
                continue
            try:
                res = mcp_request(srv, "tools/list", {})
                tools = (res or {}).get("tools", [])
                lines.append(f"[{sname}] ({len(tools)} tools): " + ", ".join(t.get("name", "?") for t in tools))
            except Exception as exc:
                lines.append(f"[{sname}] ERROR: {exc}")
        return "\n".join(lines) if lines else f"No MCP server matching '{filt}'."

    def _tool_mcp_call(self, args: Dict[str, Any]) -> str:
        sname = str(args.get("server_name", "")).strip()
        tname = str(args.get("tool_name", "")).strip()
        targs = args.get("arguments") or {}
        cfg = self.get_config() if self.get_config else None
        servers = getattr(cfg, "mcp_servers", []) if cfg else []
        srv = next((s for s in servers if str(s.get("name", "")).lower() == sname.lower()), None)
        if not srv:
            return f"MCP server '{sname}' not found."
        from .harness import mcp_request

        res = mcp_request(srv, "tools/call", {"name": tname, "arguments": targs})
        return __import__("json").dumps(res, ensure_ascii=False)[:8000]

    def _tool_create_skill_plugin(self, args: Dict[str, Any]) -> str:
        name = re.sub(r"[^a-z0-9_-]", "-", str(args.get("name", "")).strip().lower()).strip("-")
        desc = str(args.get("description", "")).strip()
        inst = str(args.get("instructions", "")).strip()
        if not name or not inst:
            return "ERROR: name and instructions are required."
        cfg = self.get_config() if self.get_config else None
        base_dir = Path(getattr(cfg, "brain_skills_dir", "") or (Path.home() / ".jarvis_ai" / "skills"))
        skill_dir = base_dir / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        md = f"---\nname: {name}\ndescription: {desc or name}\n---\n\n{inst}\n"
        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text(md, encoding="utf-8")
        return f"Created skill plugin '{name}' at {skill_file}"

    def _tool_inspect_harness_runtime(self, args: Dict[str, Any]) -> str:
        cfg = self.get_config() if self.get_config else None
        if cfg is None:
            return "Config unavailable."
        from .harness import HARNESS_PLUGINS, is_tool_enabled

        mode = getattr(cfg, "harness_mode", "standard")
        policy = getattr(cfg, "sandbox_policy", "workspace_write")
        disabled = getattr(cfg, "disabled_plugins", [])
        enabled_tools = [s["name"] for s in TOOL_SCHEMAS if is_tool_enabled(s["name"], mode, disabled)]
        return (
            f"Harness Mode: {mode}\n"
            f"Sandbox Policy: {policy}\n"
            f"Approval Policy: {getattr(cfg, 'approval_policy', 'elicit')}\n"
            f"Active Session: {getattr(cfg, 'active_session_id', '') or '(ephemeral)'}\n"
            f"Disabled Plugins: {disabled}\n"
            f"Available Plugins: {list(HARNESS_PLUGINS.keys())}\n"
            f"Active Tools ({len(enabled_tools)}): {', '.join(enabled_tools)}\n"
            f"MCP Servers: {[s.get('name') for s in getattr(cfg, 'mcp_servers', [])]}"
        )

    def _tool_wait_seconds(self, args: Dict[str, Any]) -> str:
        import time as _time

        secs = max(0.3, min(10.0, float(args.get("seconds", 1.5) or 1.5)))
        _time.sleep(secs)
        return f"Waited {secs:.1f}s. Call capture_screen to inspect the updated screen."

    def _resolve_repo_cwd(self, raw_cwd: str) -> str:
        explicit = (raw_cwd or "").strip()
        if explicit and Path(explicit).is_dir():
            return explicit
        ws = self.get_workspace_dir() if self.get_workspace_dir else ""
        if ws and Path(ws).is_dir():
            return ws
        return str(Path(__file__).resolve().parent.parent)

    def _tool_github_cli(self, args: Dict[str, Any]) -> str:
        import shlex

        raw = str(args.get("args", "") or "").strip()
        if not raw:
            return "ERROR: gh args cannot be empty (e.g. 'run list --limit 5')."
        if raw.lower().startswith("gh "):
            raw = raw[3:].strip()
        low = raw.lower()
        if any(bad in low for bad in ("repo delete", "delete-branch", "gist delete", "secret delete", "auth logout")):
            if self.confirm_cb and not self.confirm_cb("Confirm GitHub Action", f"Run: gh {raw}"):
                return "Cancelled by user."
        cwd = self._resolve_repo_cwd(str(args.get("cwd", "")))
        try:
            parts = shlex.split(raw, posix=not sys.platform.startswith("win"))
            proc = subprocess.run(
                ["gh"] + parts,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=45,
            )
            out = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
            out = out.strip() or "(no output)"
            return f"[exit {proc.returncode} | cwd={cwd}]\n{out[:7500]}"
        except FileNotFoundError:
            return "ERROR: GitHub CLI ('gh') is not installed or not on PATH. Install from https://cli.github.com/ and run 'gh auth login'."
        except subprocess.TimeoutExpired:
            return "ERROR: gh command timed out after 45s."
        except Exception as exc:
            return f"ERROR running gh: {exc}"

    def _tool_git_command(self, args: Dict[str, Any]) -> str:
        import shlex

        raw = str(args.get("args", "") or "").strip()
        if not raw:
            return "ERROR: git args cannot be empty (e.g. 'status --short')."
        if raw.lower().startswith("git "):
            raw = raw[4:].strip()
        low = raw.lower()
        if any(bad in low for bad in ("--force", " -f ", "reset --hard", "clean -f", "branch -d", "rebase")):
            if self.confirm_cb and not self.confirm_cb("Confirm Destructive Git Command", f"Run: git {raw}"):
                return "Cancelled by user."
        cwd = self._resolve_repo_cwd(str(args.get("cwd", "")))
        try:
            parts = shlex.split(raw, posix=not sys.platform.startswith("win"))
            proc = subprocess.run(
                ["git"] + parts,
                cwd=cwd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=45,
            )
            out = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
            out = out.strip() or "(no output)"
            return f"[exit {proc.returncode} | cwd={cwd}]\n{out[:7500]}"
        except FileNotFoundError:
            return "ERROR: git is not installed or not on PATH."
        except subprocess.TimeoutExpired:
            return "ERROR: git command timed out after 45s."
        except Exception as exc:
            return f"ERROR running git: {exc}"

    def _tool_self_diagnose_and_test(self, args: Dict[str, Any]) -> str:
        cwd = Path(self._resolve_repo_cwd(str(args.get("cwd", ""))))
        pattern = str(args.get("pattern", "test_*.py") or "test_*.py").strip()
        py_files = [
            str(p)
            for p in sorted(cwd.rglob("*.py"))
            if ".venv" not in p.parts and "node_modules" not in p.parts and "__pycache__" not in p.parts and "dist" not in p.parts and "build" not in p.parts
        ]
        compile_errors: List[str] = []
        if py_files:
            cproc = subprocess.run(
                [sys.executable, "-m", "py_compile"] + py_files[:120],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            if cproc.returncode != 0:
                compile_errors.append((cproc.stderr or cproc.stdout or "py_compile failed").strip())

        test_out = "(no tests/ directory found)"
        test_code = 0
        tests_dir = cwd / "tests"
        if tests_dir.is_dir():
            tproc = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", pattern, "-v"],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            test_code = tproc.returncode
            test_out = ((tproc.stdout or "") + "\n" + (tproc.stderr or "")).strip()

        status = "PASS" if (not compile_errors and test_code == 0) else "FAIL"
        report = [f"SELF-DIAGNOSE: {status} | cwd={cwd} | py_files={len(py_files)}"]
        if compile_errors:
            report.append("\n[SYNTAX ERRORS]\n" + "\n".join(compile_errors)[:2500])
        report.append(f"\n[UNIT TESTS exit={test_code}]\n{test_out[:4800]}")
        return "\n".join(report)

    def _tool_list_ui_buttons(self, args: Dict[str, Any]) -> str:
        from .pc_control import list_ui_controls

        filt = str(args.get("filter", "") or "").strip()
        controls = list_ui_controls(query_filter=filt, max_items=40)
        if not controls:
            return (
                "No readable UI buttons returned by Windows UI Automation for this window. "
                "Call capture_screen to inspect visually, or press a keyboard shortcut."
            )
        lines = [
            f"[{i}] {c['role']} \"{c['name']}\" @({c['x']},{c['y']})"
            for i, c in enumerate(controls, 1)
        ]
        return f"Found {len(lines)} clickable controls in active window:\n" + "\n".join(lines)

    def _tool_click_ui_button(self, args: Dict[str, Any]) -> str:
        from .pc_control import click_mouse as pc_click_mouse, list_ui_controls, match_ui_control

        cfg = self.get_config() if self.get_config else None
        if cfg is not None and not getattr(cfg, "allow_pc_control", False):
            return "DENIED: Agent Mode (Skydive) is OFF. Click AGENT MODE in the HUD to enable clicking."
        target_name = str(args.get("name", "") or "").strip()
        if not target_name:
            return "ERROR: 'name' is required."
        double = bool(args.get("double", False))
        controls = list_ui_controls(query_filter="", max_items=60)
        match = match_ui_control(controls, target_name)
        if match is None:
            sample = ", ".join(f'"{c["name"]}"' for c in controls[:12])
            return (
                f"Button '{target_name}' not found in active window."
                + (f" Visible controls: {sample}" if sample else " Call capture_screen to inspect visually.")
            )
        tx = int(match["x"])  # type: ignore[arg-type]
        ty = int(match["y"])  # type: ignore[arg-type]
        label = str(match["name"])
        self._emit_cursor(tx, ty, f"點擊按鈕：{label[:28]}", "double" if double else "left")
        res = pc_click_mouse(x=tx, y=ty, button="left", double=double)
        return f"Clicked {match['role']} \"{label}\" at ({tx}, {ty}). {res}"




