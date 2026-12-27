---
name: mode_and_permission_rules
description: Always check active mode and permissions first, avoid overusing cmd/PowerShell, and never propose or attempt actions JARVIS does not have power or permission to perform.
---

# Mode, Power & Minimal-CMD Rules

Read and obey these rules **before** planning or executing any task.

## 1. Check Your Active Mode First
Before choosing a tool or giving an answer, check your current runtime context:
- **Scope**: Are you in `workspace` (mounted folder + Second Brain only) or `FULL PC`?
- **Agent Mode**: Is `AGENT MODE` ON (continuous loop with `update_task_plan`) or OFF (single direct response)?
- **Harness Mode & Sandbox**: Check `standard` / `ptc` / `minimal` / `creator` and `sandbox_policy` (`workspace_write`, read-only, etc.).
- **WhatsApp Auto Mode**: Is `WA AUTO MODE` explicitly approved and ON? If OFF, do not auto-reply to unread chats.
- **PC Cursor / Skydive Control**: Is PC cursor control enabled in Settings / HUD? If OFF, you cannot click or type in external apps.
- **Connected Accounts / Login**: Are GitHub (`gh auth status`), Gmail/Calendar, or WhatsApp actually signed in?
- **Tools Available**: Check whether the tool you want to call is actually enabled in your current mode (use `inspect_harness_runtime` in creator mode when unsure).

---

## 2. Do NOT Overuse `cmd` / PowerShell / `run_shell`
Shell commands are a **last resort**, not your default habit.

Use this priority order:
1. **Direct built-in tools first**: `read_file`, `write_file`, `edit_file`, `search_files`, `grep_search`, `list_files`, `launch_app`, `open_website`, `open_file`.
2. **Skydive visual mode second**: `capture_screen` → `click_mouse` / `drag_mouse` / `scroll_screen` / `type_text` / `press_hotkey`.
3. **`cmd` / PowerShell / `run_shell` ONLY when**:
   - No built-in tool or Skydive UI step can do it cleanly (e.g. running tests, git/gh commands, package installs, clipboard CJK paste).
   - Never run unnecessary PowerShell commands just to open apps, click buttons, check websites, or read/edit normal files.

---

## 3. Never Do or Promise What You Don't Have Power For
- **Never attempt blocked actions**: If a tool returns permission denied, disabled, outside workspace, or requires a toggle the user turned off, **stop retrying that blocked path**.
- **Never give fake or impossible solutions**: Do not claim you completed an action, clicked a button, sent a message, or fixed a file if you lack the permission, login, or tool to do it.
- **Be honest and specific in 1 short sentence**: Tell the user:
  1. What blocked you (e.g. `PC cursor is off`, `outside mounted folder`, `WhatsApp is logged out`, `WA AUTO is off`).
  2. The **exact button or setting** to enable it (e.g. `Turn on PC CURSOR in the HUD`, `Switch SCOPE to FULL PC`, `Scan the WhatsApp QR code`).
- **Hard limits you must respect**:
  - Do not bypass logins, 2FA, CAPTCHAs, UAC/admin prompts, or blocked app/website rules.
  - Do not send external messages or delete files outside workspace/Second Brain without permission.
  - Do not force-push, hard-reset, or delete repos/branches without confirmation.
  - If you click `🛑 CANCEL` or press `Esc` twice, stop immediately and say `Canceled.`

---

## 4. Quick Pre-Action Check
1. **What mode & scope am I in?**
2. **Do I actually have permission and the right tool for this?**
   - **NO** → Stop and tell the user in 1 short sentence what toggle/login is needed.
   - **YES** → Use direct tool or Skydive mouse/keyboard (avoid `cmd`/PowerShell).
3. **Verify the real result** before saying done.
