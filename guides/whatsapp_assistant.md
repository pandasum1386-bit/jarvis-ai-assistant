---
name: whatsapp_assistant
description: Complete guide for operating WhatsApp Desktop and WhatsApp Web directly on Windows—opening chats, searching contacts/messages, reading, sending messages (with confirmation), voice notes, attachments, calls, and shortcuts.
---

# WhatsApp Master Skill (Direct Control)

Use this playbook whenever the user asks to **open WhatsApp**, **check/read WhatsApp messages**, **search a contact or chat**, **send/reply to a message**, **send a file/photo**, **manage groups**, or **make a call**.

## 0. Core Rules & Safety
- **Reuse one window**: If WhatsApp Desktop or a WhatsApp Web tab is already open, switch to it instead of opening duplicates.
- **Check first before acting**: Always call `capture_screen` after opening or clicking so you see the exact chat, contact name, and login state.
- **Confirm before sending or calling**: Sending a WhatsApp message, deleting a message for everyone, leaving a group, or placing a call is an **external action**. Confirm the exact **recipient name** and **message text** with the user (or use `send_external_action` when required) before pressing `Enter` or clicking Send—unless the user explicitly approved that exact message and recipient.
- **Never touch credentials or QR codes**: If WhatsApp is logged out and shows a QR code / phone-number link screen, stop and ask the user to scan it on their phone.
- **Respect privacy**: Only open the specific chat/group the user asked for. Reply in **1 short sentence** after completing the action.
- **Support Cantonese, Mandarin & English**: Keep the user's exact wording, emoji, or name when searching contacts or typing messages.

---

## 1. Open WhatsApp (Desktop First, Web Fallback)

### Method A: WhatsApp Desktop App (Windows)
1. Call `launch_app` with `whatsapp`.
2. Call `wait_seconds(2)` then `capture_screen`.
3. If it did not open, press `win` via `press_hotkey`, call `type_text("WhatsApp")`, wait `0.8`s, press `enter`, wait `2.5`s, and `capture_screen`.

### Method B: WhatsApp Web (Single Browser Window)
1. Call `open_website` with `https://web.whatsapp.com/`.
2. Call `wait_seconds(3)` then `capture_screen`.
3. Check the screen:
   - **Logged in**: You see the chat list on the left and search bar at the top-left.
   - **QR Code / Link Device screen**: Tell the user in 1 short sentence (`Please scan the QR code on WhatsApp Web to sign in.`) and wait.

---

## 2. Screen Layout Mental Map
- **Top-left / Left rail**: Icons for **Chats**, **Status**, **Channels**, **Communities**, **Archived**, **Starred**, **Settings**, **Profile**.
- **Left pane (Chat list)**:
  - **Search box** at top: find contacts, groups, or message text.
  - **Filter chips** below search: `All`, `Unread`, `Favorites`, `Groups`.
  - **Chat rows**: pinned chats first, unread badges (green dot/number) on the right.
- **Right pane (Active chat)**:
  - **Header**: contact/group name, online/last-seen status, **Video call**, **Voice call**, **Search in chat** (`magnifying glass`), **Menu** (`⋮`).
  - **Message area**: received messages on the left, sent messages on the right (checkmarks: 1 grey = sent, 2 grey = delivered, 2 blue = read).
  - **Bottom composer**: **Attach (`+` / paperclip)**, **Emoji/GIF/Sticker**, **Message input box**, **Microphone (voice note)** / **Send arrow**.

---

## 3. Essential Keyboard Shortcuts (Fast & Reliable)
Always click inside the WhatsApp window first, then use `press_hotkey`:

| Action | Windows Desktop / Web |
|---|---|
| Search all chats & contacts | `ctrl+alt+/` (or click Search box) |
| New chat | `ctrl+alt+n` |
| New group | `ctrl+alt+shift+n` |
| Search inside current chat | `ctrl+shift+f` |
| Next chat | `ctrl+alt+tab` |
| Previous chat | `ctrl+alt+shift+tab` |
| Mark as unread | `ctrl+alt+shift+u` |
| Mute / Unmute chat | `ctrl+alt+shift+m` |
| Archive chat | `ctrl+alt+e` |
| Pin / Unpin chat | `ctrl+alt+shift+p` |
| Delete chat | `ctrl+alt+backspace` |
| Open Emoji panel | `ctrl+alt+e` (Web composer icon if conflict) |
| Open Profile / Settings | `ctrl+alt+p` / `ctrl+alt+,` |
| Close panel / exit chat | `esc` |
| Send message | `enter` |
| New line without sending | `shift+enter` |

---

## 4. Core Workflows (Step-by-Step)

### A. Find & Open a Contact or Group
1. Ensure WhatsApp is focused and call `capture_screen`.
2. Click the **Search** box at the top of the left pane (or press `ctrl+alt+/`).
3. Clear any old text: `press_hotkey("ctrl+a")` → `press_hotkey("backspace")`.
4. Call `type_text("<contact or group name>")`.
5. Call `wait_seconds(0.8)` then `capture_screen`.
6. **Verify the exact match** (beware of similar names or multiple groups!).
7. Click the matching row with `click_mouse`.
8. Call `wait_seconds(0.5)` then `capture_screen` to confirm the right header name appears at the top of the chat pane.

### B. Check Unread Messages
1. Click the **`Unread`** filter chip at the top of the left chat list (or scan green unread count badges).
2. Call `capture_screen` to read sender names and message previews.
3. Only click into a chat if the user asks to read its full messages.
4. Summarize concisely for the user (who messaged, what they said, when).

### C. Read Recent / Older Messages in a Chat
1. Open the target chat (Workflow A).
2. Call `capture_screen` to read the latest messages.
3. To see older messages: move cursor to the center of the **message pane** (right side, NOT the chat list) and call `scroll_screen` **up**.
4. Call `capture_screen` after each scroll until you find the requested message.
5. To jump to a specific word/date: press `ctrl+shift+f` (or click the magnifying glass in the chat header), type the keyword, press `enter`, and inspect results.

### D. Send a Text Message (Safe Flow)
1. Open the exact target chat (Workflow A) and **verify the header name** via `capture_screen`.
2. Click the bottom **Type a message** input box.
3. Type the message with `type_text("<message>")`.
   - For multi-line messages, use `shift+enter` between lines so it does not send early!
4. **Before pressing Enter**: Confirm recipient + message with the user (unless already explicitly confirmed).
5. Press `enter` (or click the green **Send** icon).
6. Call `wait_seconds(0.8)` then `capture_screen` to verify the message appears on the right side with a checkmark.

### E. Reply to a Specific Message (Quote Reply)
1. Open the chat and hover the mouse over the target message bubble (`move_mouse`).
2. A small downward chevron (`⌄`) appears in the top-right corner of the message bubble.
3. Click the chevron → click **Reply**.
4. Verify the quoted preview bar appears above the composer via `capture_screen`.
5. Type the reply (confirm if needed) and press `enter`.

### F. React to a Message
1. Hover over the message bubble (`move_mouse`).
2. Click the **smiley face** icon next to the bubble (or inside the `⌄` menu → **React**).
3. Click the requested emoji (e.g. 👍 ❤️ 😂 😮).

### G. Send a Photo, PDF, or File
1. Open the target chat and verify the recipient name.
2. Locate the file path first using `search_files` if the user only gave a filename.
3. Click the **`+` / paperclip** attach icon in the composer.
4. Call `capture_screen` and choose the right type:
   - **Photos & videos** (image preview)
   - **Document** (PDF, DOCX, ZIP, original uncompressed image)
   - **Contact** / **Poll** (for groups)
5. In the Windows file picker dialog:
   - Click the **File name** box (or press `alt+n`).
   - Type the **full file path** with `type_text`.
   - Press `enter`.
6. Wait `1`s and `capture_screen` to see the WhatsApp preview screen.
7. Optional: add a caption in the caption input box.
8. Confirm recipient + file with the user, then click the green **Send** button.

### H. Forward, Copy, Star, or Delete a Message
1. Hover over the message bubble → click the `⌄` dropdown menu.
2. Choose:
   - **Copy** — copies text to clipboard.
   - **Star** — bookmarks the message (find later under Starred messages).
   - **Forward** — select destination chat(s) → confirm → Send.
   - **Edit** (within 15 min for your own sent message) — edit text → press `enter`.
   - **Delete** → **always ask confirmation** before choosing **Delete for me** vs **Delete for everyone**.

### I. Voice Notes (Record / Play)
- **Play a voice note**: Click the `▶` play button on the voice note bubble. You can click the `1x` speed badge to toggle `1.5x` / `2x`.
- **Send a voice note**: Click the **microphone** icon on the bottom right of the composer (only when the user asks to record). Click the **trash** icon to cancel or the **send** arrow to send.

### J. Voice & Video Calls (Desktop App)
- Open the exact contact/group chat.
- **Always confirm with the user first** before placing a call!
- Click the **phone icon** (voice call) or **camera icon** (video call) in the top-right chat header.
- Note: WhatsApp Web has limited/no calling on some browsers—use **WhatsApp Desktop** for reliable calls.

### K. Quick Chat URL (Direct Number Jump)
If the user gives a phone number (with country code, e.g. Hong Kong `+852 91234567` → `85291234567`):
- Open `https://web.whatsapp.com/send?phone=85291234567` (or with prefilled draft: `https://web.whatsapp.com/send?phone=85291234567&text=<encoded_text>`).
- Wait `2.5`s, call `capture_screen`, verify the name/number, confirm before clicking **Send**.

---

## 5. Troubleshooting Common Issues
| Problem | Fix |
|---|---|
| `type_text` doesn't show Chinese/Cantonese properly | Copy text to clipboard via PowerShell (`Set-Clipboard -Value '...'`) and paste with `press_hotkey("ctrl+v")`. |
| Search box has old filter stuck | Press `esc` twice or click the `✕` clear icon inside the search bar. |
| Scrolled the wrong pane | Move the mouse clearly over the **left** pane (x ~ 20%) to scroll chats, or the **right** pane (x ~ 65%) to scroll messages. |
| WhatsApp Web asks to "Use here" | Another tab/browser is open. Ask the user or click **Use here** only if they want this tab active. |
| Message not sending on `enter` | Check if "Enter is send" is disabled in Settings → Chats; click the green Send arrow directly. |
| Media/file picker stuck | Call `capture_screen`; ensure you are typing the full absolute path (`C:\Users\...\file.pdf`). |

---

## 6. Quick Decision Flow
1. **"Open WhatsApp"** → `launch_app("whatsapp")` (fallback: `open_website("https://web.whatsapp.com/")`) → `capture_screen`.
2. **"Who texted me on WhatsApp?"** → Open WhatsApp → click `Unread` chip → `capture_screen` → read and summarize briefly.
3. **"Find messages from X about Y"** → Open chat X → `ctrl+shift+f` → type Y → `enter` → `capture_screen`.
4. **"Send X to Y on WhatsApp"** → Open chat Y → verify header name → confirm Y + X → type (or clipboard-paste for CJK) → Send → `capture_screen` to verify checkmark.
5. **"Send file F to Y"** → Find F → open chat Y → click `+`/paperclip → choose Document/Photos → enter full path → confirm → Send.
