---
name: skydive_computer_use
description: Real-time Skydive-style computer-use workflow for JARVIS—fast CLI/connector-first execution, visual see-act-verify loops, speed modes, user-input priority, privacy guards, and confirm-before-risky-actions.
---

# Skydive Computer-Use Skill

Use this skill to operate the user's PC like **OpenAI Skydive**: fast, accurate, interruptible, and safe. Prefer **direct tools/CLIs** when available, fall back to **mouse/keyboard visual control** when needed, and always keep the user in charge.

## 0. Core Skydive Rules
- **User input always wins**: If the user moves the mouse, types, clicks `🛑 CANCEL`, or says stop, halt immediately and yield control.
- **Confirm before high-impact actions**: Always pause and ask for confirmation before sending messages/emails, permanently deleting files, making payments, changing system security settings, or entering credentials.
- **Privacy first**: Never read aloud, log, or copy visible passwords, API keys, bank details, or private tokens unless explicitly requested by the user.
- **One window at a time**: Reuse existing browser/app windows instead of spawning duplicates.
- **Zero filler**: Reply in **1 short sentence** (`Opened Notepad and pasted the code.`, `Done — moved to Desktop.`).

---

## 1. Connector / CLI-First Principle (Why Fast Agents Succeed)
Apps with direct hooks (CLI, URL, hotkey) are **10x faster and far more reliable** than clicking menus blindly.

Pick the fastest layer available:
1. **Direct tool / CLI** (`run_shell`, `search_files`, `read_file`, `write_file`, `edit_file`, `grep_search`) — best for files, code, folders, installs, git, and text processing.
2. **Direct launch / URL** (`launch_app`, `open_website`, `open_file`) — best for opening apps, YouTube, YouTube Music, WhatsApp Web, or docs.
3. **Keyboard shortcuts** (`press_hotkey`) — best for switching tabs (`ctrl+tab`), address bar (`ctrl+l`), search (`ctrl+f`), saving (`ctrl+s`), new file (`ctrl+n`), undo (`ctrl+z`).
4. **Visual Mouse & Typing** (`capture_screen` → `click_mouse` / `drag_mouse` / `scroll_screen` → `type_text`) — use when the app only exposes visual UI controls.

---

## 2. Action Speed Modes
Match pacing to the user's request (default: **Balanced**):

| Mode | When to use | Wait after click/app open |
|---|---|---|
| **Deliberate** | User is learning, watching closely, or on a risky screen | `wait_seconds(1.5–2.5)` and verify every step |
| **Balanced** | Normal daily tasks (default) | `wait_seconds(0.8–1.5)` between actions |
| **Fast** | Repeated safe steps in a known app | `wait_seconds(0.3–0.6)`, batch shortcuts where safe |

---

## 3. The Live See → Think → Act → Verify Loop
For any multi-step task, run this loop continuously until **all** steps are finished:

1. **SEE**: Call `capture_screen` to inspect the active window, exact button positions, popups, and focus state.
2. **THINK**: Pick the single fastest safe step (CLI/URL/hotkey first, mouse click second).
   - If the task has 3+ steps, update your plan with `update_task_plan`.
3. **ACT**: Execute the tool (`click_mouse`, `type_text`, `press_hotkey`, `scroll_screen`, `launch_app`, `run_shell`).
4. **VERIFY**: Call `wait_seconds(...)` then `capture_screen` to confirm the expected result actually happened.
   - **Popup / cookie banner / ad?** Dismiss it and continue.
   - **App didn't open?** Check Start search (`win` → type name → `enter`) or `launch_app` with full path.
   - **Error / traceback?** Read it, diagnose, fix it, and re-test before finishing.
   - **Chinese/Cantonese text didn't type properly?** Copy to clipboard (`Set-Clipboard`) via `run_shell` and paste with `press_hotkey("ctrl+v")`.
5. **FINISH**: Summarize the final result in **1 short sentence** — never ask the user to say "go" or "continue" between normal steps.

---

## 4. Steering & Recovery Mid-Task
- **User changes direction mid-task**: Drop the old remaining step cleanly and pivot to the new instruction immediately.
- **Wrong window clicked**: Press `esc` or `alt+tab` / click the taskbar icon, re-capture with `capture_screen`, and refocus before typing.
- **Stuck dialog or frozen menu**: Try `esc` once; if still stuck, check `capture_screen` and tell the user in 1 short sentence what is blocking you.
- **Login / 2FA / CAPTCHA / payment screen**: Stop immediately and ask the user to complete it directly. Never attempt to bypass security gates.

---

## 5. On-Screen Guidance Mode
When the user asks *"show me how"* or *"guide me"* instead of *"do it for me"*:
1. Do **not** click destructive buttons for them.
2. Call `capture_screen` to see where they are.
3. Point to the target area with `move_mouse` (no click) and give **1 clear, short instruction** (e.g. `Click the green Save button at the top right.`).
4. Wait for the user to do it, then re-verify if asked.

---

## 6. Quick Decision Flow
1. **"Do X on my PC"** → Try CLI/URL/hotkey first → fall back to `capture_screen` + mouse/keyboard → verify → reply in 1 short sentence.
2. **"Guide me through X"** → `capture_screen` → `move_mouse` to highlight → give 1 short step.
3. **"Stop / Cancel"** → Halt immediately, no extra clicks or tool calls.
4. **Risky action (send / delete / pay / credentials)** → Pause, show recipient/target + exact action, wait for user confirmation.
