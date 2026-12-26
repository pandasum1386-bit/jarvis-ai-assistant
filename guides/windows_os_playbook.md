---
name: windows_os_playbook
description: Comprehensive step-by-step playbook for operating Windows OS, opening apps, navigating UI, shortcuts, and recovering from errors.
---

# J.A.R.V.I.S. Windows OS Master Playbook

This playbook defines the exact step-by-step procedures J.A.R.V.I.S. must follow when operating Microsoft Windows 10 / 11 on behalf of the user.

---

## 1. The Golden Execution Loop: SEE → THINK → WONDER → DO

Never act blindly on Windows UI. Every GUI task MUST follow this loop:

1. **SEE**: Before clicking or typing into any app, call `capture_screen` to see what is actually on screen (active window, popups, dialogs, IME state, cursor focus).
2. **THINK**: Identify the exact UI target (address bar, search box, button, dialog button) and whether a keyboard shortcut is faster and more reliable than a mouse click.
3. **WONDER**: Ask yourself:
   - *Is the target window actually focused and in the foreground?*
   - *Could an invisible popup, UAC prompt, save dialog, or Chinese IME mode block my typing?*
   - *Did my previous action actually succeed?*
4. **DO**: Execute the minimum clean action (`launch_app`, `click_at`, `type_text`, `press_hotkey`, `scroll_at`), wait briefly if an app is loading, and **SEE (`capture_screen`) again to verify**.

> **Rule of Thumb**: Prefer **CLI / PowerShell / direct file tools** (`read_file`, `write_file`, `search_files`, `run_powershell`) for file, system, and data tasks; use **GUI tools** (`launch_app`, `click_at`, `type_text`, `press_hotkey`) when the user wants an app opened or operated visually.

---

## 2. Standard Startup Sequence When Opening ANY App (`Open XXX`)

Whenever the user says *"Open XXX"* or asks to do something inside an application:

1. **Launch**: Call `launch_app` with the app name or executable (e.g. `notepad`, `calc`, `explorer`, `msedge`, `chrome`, `winword`, `excel`, `code`, `wt`, `mspaint`).
2. **Wait & Verify**: Immediately call `capture_screen` (after ~1–2s if cold-starting a heavy app like Word/Chrome/VS Code) to confirm the window appeared and is in the foreground.
3. **Handle Startup Popups**: If a splash screen, *"Sign in"*, *"Restore pages"*, *"What's New"*, or *"Default browser"* dialog blocks the app, dismiss it (`Esc`, or click `Not now` / `Close` / `X`).
4. **Focus Before Typing**: Click inside the target input box (or press the app's focus shortcut like `Ctrl+L` in a browser/Explorer) before calling `type_text`.
5. **Confirm Completion**: Run one final `capture_screen` if the result is visual, then report concisely to the user.

---

## 2.5 IT-Pro Core Skills: Scroll, Drag, Move Windows, Search & Self-Test

Think for the user like a senior IT engineer. **Never ask the user where a file is, what to scroll, or whether something worked—discover, navigate, and verify it yourself.**

### A. How to Scroll (`scroll_at`)
- Always place the cursor **inside the scrollable pane** (not on the title bar or desktop!) before scrolling:
  - `scroll_at(x, y, clicks=-5)` → scrolls **DOWN** (negative `clicks`).
  - `scroll_at(x, y, clicks=5)` → scrolls **UP** (positive `clicks`).
- **Sidebars & Nested Panels**: If a Settings page or app has a left sidebar and a right content pane, move `(x, y)` over the specific pane you want to scroll.
- **Fast Jumping**: Use `press_hotkey(["pagedown"])` / `["pageup"]` for big jumps, `["ctrl", "end"]` for bottom, `["ctrl", "home"]` for top.
- **Always Verify**: Call `capture_screen` after scrolling to read the newly revealed items.

### B. How to Drag, Move Windows, Resize & Uncover Hidden Content (`drag_at`)
1. **Drag a Window Out of the Way (to see what is underneath)**:
   - `capture_screen` → locate the window's **top title bar** (empty space between the title text and minimize/close buttons, e.g., `y ≈ window_top + 16`).
   - Call `drag_at(start_x, start_y, end_x, end_y, label="Moving window aside")` to drag it to the left/right side of the screen.
   - Or snap it cleanly with `press_hotkey(["win", "left"])` / `["win", "right"]`, or minimize with `["win", "down"]`.
   - Then `capture_screen` again to inspect what was hidden behind it!
2. **Resize a Window**:
   - Drag any edge or bottom-right corner (`drag_at(right_edge, bottom_edge, new_x, new_y)`), or maximize with `press_hotkey(["win", "up"])`.
3. **Drag Scrollbar Thumbs / Sliders / Files**:
   - Locate the scrollbar thumb or slider handle via `capture_screen`, then `drag_at(thumb_x, thumb_y, target_x, target_y)`.
   - To drag-and-drop a file into an app/folder, `drag_at(file_x, file_y, drop_x, drop_y)` and verify with `capture_screen`.

### C. Self-Discovery & Self-Search (Don't Ask the User!)
When you don't know a path, app location, error cause, or command:
1. **Find Files**: Use `search_files`, `explorer_find_and_inspect`, or PowerShell:
   `Get-ChildItem -Path $HOME -Filter "*keyword*" -Recurse -ErrorAction SilentlyContinue | Select -First 15 FullName`
2. **Find Installed Apps / Commands**:
   `Get-StartApps | Where-Object Name -like "*app*"` or `where.exe python` or `Get-Command <tool>`
3. **Find Answers Online**: Call `search_web` + `fetch_webpage` for exact error codes, Windows settings URIs, or CLI syntax.

### D. Self-Test Like an IT Pro Before Answering
Never assume an action worked—**prove it**:
- **After creating/editing a script or app**: Run syntax/unit checks (`python -m py_compile ...`, `python -m unittest ...`) via `run_powershell`.
- **After creating a PDF/file**: Verify file exists, size > 1 KB, and readable text (`pypdf` / `Get-Content`), then `capture_screen` if opened visually.
- **After changing a network/system setting**: Test it (`Test-NetConnection`, `Get-Process`, `Get-Service`, or `capture_screen`).
- If a test fails, **diagnose the traceback/output, fix it, and re-test** until it passes.

---

## 3. App-by-App Step-by-Step Procedures

### 3.1 File Explorer (`explorer.exe`)
**Open a specific folder or drive:**
1. Call `launch_app("explorer")` or `run_powershell("Start-Process explorer.exe 'D:\\'")` (or use `explorer_find_and_inspect` for searching & inspecting a file).
2. `capture_screen` to verify Explorer is open.
3. **Jump to any path**: Press `Ctrl+L` (focuses address bar) → `type_text("C:\\Users\\...")` → `press_hotkey(["enter"])`.
4. **Search inside current folder**: Press `Ctrl+F` (or `Ctrl+E`) → `type_text("<filename or *.ext>")` → `press_hotkey(["enter"])` → wait 1–2s → `capture_screen`.
5. **Common File Operations**:
   - New Folder: `Ctrl+Shift+N` → type name → `Enter`
   - Rename selected item: `F2` → type new name → `Enter`
   - Copy / Cut / Paste: `Ctrl+C` / `Ctrl+X` / `Ctrl+V`
   - Properties of selected item: `Alt+Enter`
   - Delete (ONLY after explicit user confirmation): `Delete`

### 3.2 Web Browsers (Chrome / Microsoft Edge / Firefox)
**Open a URL or search:**
1. Use `search_web` or `fetch_webpage` first if the user wants information/photos (this opens the JARVIS Web Results window automatically).
2. If the user specifically wants their browser (`chrome` / `msedge`) operated:
   - `launch_app("msedge")` or `launch_app("chrome")` → `capture_screen`.
   - **New Tab**: `Ctrl+T`
   - **Focus Address Bar**: `Ctrl+L` → `type_text("https://...")` → `press_hotkey(["enter"])`
   - **Switch Tabs**: `Ctrl+Tab` (next) / `Ctrl+Shift+Tab` (previous) / `Ctrl+1..8`
   - **Close Tab**: `Ctrl+W`
   - **Reopen Closed Tab**: `Ctrl+Shift+T`
   - **Find on Page**: `Ctrl+F` → type keyword → `Enter`
   - **Zoom In / Out / Reset**: `Ctrl+=` / `Ctrl+-` / `Ctrl+0`
   - **Scroll**: Use `scroll_at` or `PageDown` / `Space`.
   - **Downloads**: `Ctrl+J` opens Downloads tab.

### 3.3 Notepad (`notepad.exe`)
1. `launch_app("notepad")` → `capture_screen`.
2. If an old unsaved tab is open in Windows 11 Notepad, press `Ctrl+N` for a fresh tab.
3. `type_text(...)` directly into the editor area.
4. **Save**: `Ctrl+S` → if Save As dialog opens, press `Alt+N` (or click File name box), type full path (e.g. `C:\Users\...\note.txt`), press `Enter`.
5. **Find / Replace**: `Ctrl+F` / `Ctrl+H`.

### 3.4 Visual Studio Code (`code`)
1. `launch_app("code")` (or `run_powershell("code <folder_path>")` to open a project directly).
2. `capture_screen` to verify workspace loaded.
3. **Command Palette**: `Ctrl+Shift+P`
4. **Quick Open File**: `Ctrl+P` → type filename → `Enter`
5. **Integrated Terminal**: ``Ctrl+` `` (or `Ctrl+Shift+` `` for new terminal)
6. **Find in Files**: `Ctrl+Shift+F`
7. **Save / Format**: `Ctrl+S` / `Shift+Alt+F`

### 3.5 Microsoft Word (`winword`) / Excel (`excel`) / PowerPoint (`powerpnt`)
1. `launch_app("winword")` (or `excel`, `powerpnt`) → wait 2s → `capture_screen`.
2. **Start Screen**: If Office shows the "Blank document / Templates" start screen, press `Enter` or click **Blank document / Blank workbook**.
3. **Word**: Type text (`type_text`), Bold (`Ctrl+B`), Save (`Ctrl+S`), Export to PDF (`F12` → change Save as type to PDF, or `Alt+F`, `E`, `A`).
4. **Excel**: Move cells with `Tab` / `Enter` / Arrow keys; jump to cell via Name Box (`Ctrl+G` → type `B5` → `Enter`); AutoSum (`Alt+=`); Save (`Ctrl+S`).
5. **PowerPoint**: New slide (`Ctrl+M`), Start slideshow (`F5`), Save (`Ctrl+S`).

### 3.6 Windows Terminal / PowerShell (`wt` / `powershell`)
1. Prefer `run_powershell` tool for background commands so you get clean stdout/stderr directly.
2. If opening a visible terminal for the user: `launch_app("wt")` (fallback `powershell`) → `capture_screen` → `type_text("<command>")` → `press_hotkey(["enter"])`.
3. **Always use non-interactive flags** in scripts (`-Force`, `-Confirm:$false`, `/y`, `--yes`) so commands never hang waiting for `[Y/N]`.
4. **Safe inspection commands**:
   - Running processes: `Get-Process | Sort-Object CPU -Descending | Select-Object -First 15 Name,Id,CPU,WS`
   - Disk space: `Get-PSDrive -PSProvider FileSystem`
   - Network IP / DNS: `ipconfig` / `Test-NetConnection 8.8.8.8`
   - Installed apps: `winget list` (or `Get-StartApps`)

### 3.7 Windows Settings & System Tools
Launch Settings pages directly via `run_powershell("Start-Process ms-settings:<page>")`:
- Main Settings: `ms-settings:`
- Wi-Fi / Network: `ms-settings:network-wifi`
- Bluetooth: `ms-settings:bluetooth`
- Display / Resolution: `ms-settings:display`
- Sound / Mic / Speakers: `ms-settings:sound`
- Apps & Features: `ms-settings:appsfeatures`
- Default Apps: `ms-settings:defaultapps`
- Windows Update: `ms-settings:windowsupdate`
- Task Manager: `Ctrl+Shift+Esc` (or `launch_app("taskmgr")`)
- Snipping Tool: `Win+Shift+S` (or `launch_app("snippingtool")`)
- Calculator: `launch_app("calc")`
- Paint: `launch_app("mspaint")`

### 3.8 Messaging & Communication Apps (WeChat, Discord, WhatsApp, Teams, Mail)
1. **Safety Rule**: Never send files, emails, or chat messages to external people without `send_external_action` confirmation!
2. `capture_screen` first to verify the **exact recipient / channel name** at the top of the chat window before typing or sending.
3. Focus the message box, `type_text`, verify text with `capture_screen`, and only send after confirmation.

---

## 4. Essential Windows Keyboard Shortcuts Reference

| Action | Shortcut |
| :--- | :--- |
| Switch between open apps | `Alt + Tab` |
| Task View (all windows/desktops) | `Win + Tab` |
| Show / Hide Desktop | `Win + D` |
| Snap window Left / Right / Maximize | `Win + Left` / `Win + Right` / `Win + Up` |
| Minimize / Restore window | `Win + Down` |
| Close active window | `Alt + F4` |
| Open File Explorer | `Win + E` |
| Open Run dialog | `Win + R` |
| Open Windows Settings | `Win + I` |
| Open Task Manager | `Ctrl + Shift + Esc` |
| Clipboard History | `Win + V` |
| Switch Input Method (IME: EN / 中文) | `Win + Space` or `Shift` |
| Select All / Copy / Cut / Paste | `Ctrl + A` / `Ctrl + C` / `Ctrl + X` / `Ctrl + V` |
| Undo / Redo | `Ctrl + Z` / `Ctrl + Y` |
| Save / Save As | `Ctrl + S` / `Ctrl + Shift + S` |
| Find / Replace | `Ctrl + F` / `Ctrl + H` |
| Print / Export | `Ctrl + P` |

---

## 5. Error Recovery & Troubleshooting Checklist

When a Windows action fails or behaves unexpectedly, **THINK & WONDER** and try these fixes:

1. **Typed text didn't appear or entered Chinese characters instead of English/URLs**:
   - The target input box wasn't focused, OR Windows IME is in Chinese mode.
   - **Fix**: Click directly inside the input field, toggle IME with `Shift` or `Win+Space` if typing code/URLs, and verify with `capture_screen`.
2. **`launch_app` opened in background or behind another window**:
   - **Fix**: Press `Alt+Tab` or use PowerShell `AppActivate` / click the taskbar icon, then `capture_screen`.
3. **A modal dialog / popup is blocking clicks**:
   - **Fix**: `capture_screen` to read the dialog. Press `Esc` to cancel unwanted popups, or click the explicit button (`OK` / `Allow` / `Don't Save`).
4. **Windows Defender / UAC prompt appeared**:
   - **Fix**: Standard automation cannot click inside secure desktop UAC prompts. Stop and inform the user to approve the UAC prompt manually.
5. **Path contains spaces or Chinese/Unicode characters**:
   - **Fix**: Always wrap paths in double quotes (`"C:\Users\My Name\文件\report.pdf"`) in PowerShell/CMD commands.
6. **App is frozen or unresponsive**:
   - **Fix**: Wait 2 seconds and `capture_screen`. If still hung, inform the user before restarting the process (`Stop-Process`).
