<div align="center">

# K.A.U.L. AI (`v3.1.0`)

**Keeping All Users Lazy — Your Personal Windows Desktop AI Agent, 3-Mode Glass HUD & Voice Assistant**

*Built with Python + PySide6 (Qt6) · Works with DeepSeek, Ollama (Gemma E4B & local models), LM Studio, OpenAI, Claude & Gemini*

[![Release](https://img.shields.io/badge/Release-v3.1.0-38bdf8?style=for-the-badge)](https://github.com/pandasum1386-bit/kaul-ai/releases/tag/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0d47a1?style=for-the-badge)](#download--quick-start)
[![Modes](https://img.shields.io/badge/Modes-Normal%20%7C%20Agent%20%7C%20Code-4ade80?style=for-the-badge)](#2-three-mode-color-architecture--persistent-pixel-eye)
[![Voice](https://img.shields.io/badge/Voice-粵語%20%7C%20普通話%20%7C%20EN-ff6b6b?style=for-the-badge)](#7-voice--instant-english-tts)
[![Local AI](https://img.shields.io/badge/Local%20AI-Ollama%20%26%20Gemma%20E4B-0a84ff?style=for-the-badge)](#download--quick-start)

[**Download Latest `KAUL.exe`**](https://github.com/pandasum1386-bit/kaul-ai/releases/tag/latest) · [**Features**](#-key-features) · [**File Relay**](#-4-file-relay-station-文件中轉站) · [**Code Mode**](#-5-coding-agent-mode--independent-code-window) · [**Build From Source**](#-build-from-source)

</div>

---

## What is K.A.U.L.?

- **K** — **Keeping**
- **A** — **All**
- **U** — **Users**
- **L** — **Lazy**

**Cantonese & English Wake Words**: `["kaul", "高爾", "call", "koul"]`

K.A.U.L. operates your Windows PC visually using a **blue AI cursor** and keyboard, listens accurately to **Hong Kong Cantonese (廣東話)**, speaks back strictly in **fast, natural English**, manages files through a **space-rift File Relay Station**, assists coding with an independent **`CODE WINDOW`**, and runs inside a crisp **`Microsoft YaHei UI` / `Segoe UI`** dark-glass HUD powered by configurable **30–165 Hz** pixel-art animations.

---

## Key Features

### 1. Pixel Space-Rift Animations & Configurable Refresh Rate (`30–165 Hz`)
- **Startup Splash (1s Delay + Arrival Explosion)**: Waits `1.0s` so the full opening is clearly visible, tears open a glowing pixel space rift at screen center, runs a **0%–100%** core loader (`K.A.U.L. — Keeping All Users Lazy`), absorbs orbiting pixels into the **Small Orb**, flies to the bottom-right corner with a pixel trail, and triggers a **pixel explosion burst** that clears to reveal the real Small Orb underneath.
- **Full-Window Mode Transition Rift (`KaulModeTransitionSplash`)**: Switching to **Agent** or **Code** erupts dense target-color pixels across the whole screen from a center rift; switching back to **Normal (Blue)** **absorbs** the active red/green pixels back into the center rift.
- **3-Stage Window Opening Rift (`Settings → UI THEME` Toggle)**: Clicking **Settings, PC Spec, Weather, Voice Chat, or Code App Launcher** shoots particles from the button → converges them to the real measured window center → tears open a full-width space rift → sweeps **184 perimeter + interior pixels** across the entire window frame before revealing it.
- **Shutdown & Collapse Animations**: Dissolves the HUD straight into the Small Orb on minimize, and seals cleanly back into a pixel rift on exit.
- **Refresh Rate Selector (`30 / 60 / 90 / 120 / 165 Hz`)**: Live-synced across the HUD core, outer compass frame, click particle overlay, Small Orb, and drag trails (**0% CPU when idle**).
- **Black Ink + Mode Pixel Drag Trail**: Dragging the Small Orb paints a **~90px black calligraphy ink stroke** matching the Small Orb's diameter, topped with mode-colored gradient square pixels.
- **Global Pixel Click Bursts**: Clicking anywhere inside the HUD (even empty glass) emits theme-matched pixel sparks.
- **Guaranteed Clean Reopen**: Proper single-instance mutex (`Global\JARVIS_AI_SINGLE_INSTANCE_MUTEX`) & `jarvis.lock` cleanup with stale-lock recovery ensures `KAUL.exe` always exits cleanly and reopens with its startup animation every time.

### 2. Three-Mode Color Architecture, Pixel Eye & Green Pixel Sword
Switch seamlessly anytime via the **3-way mode cycle (`NORMAL` → `AGENT` → `CODE`)** on both the HUD and Small Orb — **every window, dialog, menu, button, splash, and widget strictly follows its active mode's color family**:
- **Normal Mode — Blue (`#38bdf8` → `#0d47a1`)**: Deep navy-glass HUD, cyan/blue telemetry bars, compass frame, constellation star network, Settings, menus, and blue metallic keyboard. Plus optional **`K-Blade Slate`** theme preset matching the pixel **K-Blade** app icon.
- **Agent Mode — Deep Crimson / Scarlet / Ember Orange (`#ff6b6b` → `#8e0000`)**: The **entire UI** (HUD obsidian-crimson glass, telemetry bars, radar, storage bars, compass, chat/log boxes, input bar, scrollbars, `SEND` button, Small Orb `QuickAskBar`, context menus, `SettingsDialog`, and File Relay) transforms into layered deep crimson & bright scarlet-orange. The **KAUL core visibly expands (+8.8%)** and **tears open a persistent horizontal pixel space rift revealing a looking, blinking red-orange pixel eye**.
- **Code Mode — Light Green → Deep Green (`#4ade80` → `#065f46`)**: Dedicated emerald-green glass palette across the HUD, Small Orb `CODE: ON` button, `QuickAskBar`, `SettingsDialog`, menus, File Relay, Code App Launcher, `CODE WINDOW`, and green metallic keyboard. Switching into Code Mode tears open a **vertical pixel space rift** and launches a **spinning ancient Chinese green pixel sword** that plants onto the HUD core and Small Orb.

### 3. Unified Skydive Agent Mode & Blue-Cursor-First Control
- **One Approval Toggle**: Combines autonomous Agent Mode, visual mouse/keyboard control, and Full PC access.
- **No Unnecessary Shell/CMD**: Prioritizes operating apps visually like a human user (`capture_screen` → `list_ui_buttons` → `click_ui_button` → `click_mouse` / `type_text` / `press_hotkey` / `scroll_screen`).
- **Windows UI Automation (OpenSky/FreeFall-style)**: Accurately finds and clicks EN & CJK UI buttons with Per-Monitor DPI Awareness v2 and curved Bezier blue cursor animations.
- **Small Local Model Friendly (`1B–9B`)**: Compact 14-tool subset auto-enabled for **Gemma E4B**, **Qwen 4B / 7B / 8B / 9B**, and other 1B–9B Ollama models, nested JSON tool-call fallback, `keep_alive: 30m`, and automatic HTTP 429/500/502/503/504 retry & graceful degradation.

### 4. File Relay Station (`文件中轉站` — `C:\KAUL_Relay\`)
Works in **Normal, Agent, and Code Modes** (and adapts colors strictly to **Blue / Red / Green**):
- **C-Drive Relay Storage (Max 10 Files)**: Automatically creates `C:\KAUL_Relay\` (with `%LOCALAPPDATA%\KAUL_Relay\` permission fallback) and persists original paths in `manifest.json` across restarts.
- **Drop onto Small Orb to Swallow (Move)**: Drag any file onto the Small Orb — a **pixel space rift opens and sucks it in**, moving it into the relay folder.
- **Drag Back to Small Orb to Restore**: Swallows it again and moves it straight **back to its original path** (automatically appends `_restored` if a file already exists there).
- **Anchored Thumbnail Window**: Shows real **Windows Explorer thumbnails** (`IShellItemImageFactory`, plus `QImageReader` for images) with filenames and an `N/10` counter.
- **Drag Out / Analyze / Trash Safely**:
  - Drag to **Desktop / Explorer / WhatsApp / Browser** → becomes a real usable file.
  - Drag onto **`QuickAskBar` (Small Orb chat box)** → K.A.U.L. immediately analyzes the file (Vision for images, content inspection for PDF/DOCX/TXT/code).
  - Drag to the **top-right Trash Zone** (slides in only while dragging) → plays a pixel shatter burst and **moves the file to the Windows Recycle Bin (`FOF_ALLOWUNDO`, never permanently deleted)**.

### 5. Coding Agent Mode (`CODE MODE`) & Independent `CODE WINDOW`
*(Completely replaces the legacy WhatsApp Auto feature)*
- **Space-Rift Code App Launcher**: Entering `CODE MODE` plays the green mode transition, collapses to Small Orb, plays the vertical pixel sword rift, and then opens a green space-rift popup asking which coding app to launch — **VS Code**, **Arduino IDE**, **Python IDLE**, or **custom coding apps added in Settings → `UI THEME`** — complete with real app thumbnails and a top-right `✕` close button.
- **Tiny Quick-Launch Button**: A compact circular code-icon button sits right beside the Small Orb's mode switch to reopen the launcher anytime.
- **Independent `CODE WINDOW`**: Draggable read-only floating window (**completely independent** of Small Orb visibility) that appears when `CODE MODE` is active and a coding app is focused. Includes a manual **`SCAN 掃描程式碼`** button (no wasteful 60s auto-polling) that analyzes the visible screen and displays **what is right, where errors are, and how to fix them**.

### 6. Typing Friend 98-Key Metallic Keyboard + Music Card + Upload Doc
- **Typing Friend (98-Key 3D Metallic Keyboard)**:
  - **Zero Focus Stealing**: Uses `WindowDoesNotAcceptFocus`, `WA_ShowWithoutActivating`, `NoFocus` buttons, `ClickFocus` quick note (`Enter`/`Esc` releases focus), and a 64-bit safe `WH_KEYBOARD_LL` hook that always forwards `CallNextHookEx`.
  - **3-Mode Brushed Metal Chassis**: Automatically switches between **Blue Metallic (Normal)**, **Red Metallic (Agent)**, and **Green Metallic (Code)** with matching keycap press glows, **2-slot clipboard history**, and **1 manual quick note**.
- **Music Control Card**: Appears above the Small Orb Quick Ask bar **only when actually listening** on **Apple Music, Spotify, YouTube Music, or YouTube**.
- **`UPLOAD DOC`**: One-click upload for **PDF, DOCX, TXT, MD, CSV, JSON, code files, and PNG/JPG/WEBP/BMP images**.
- **Clean Modular HUD**: Consolidated telemetry + **Battery & Power (`battery_mod`)** and **Device Info (`device_mod`)** modules, preserving full dark-glass `MAIN_QSS` styling across all themes.

### 7. Voice & Instant English TTS
- **Sharper Cantonese STT**: Explicit SenseVoice `language="yue"` mode, automatic mic peak normalization, 1.15s natural pause window, and `beam_size=3` Whisper fallback with HK Cantonese / `高爾 Kaul` prompt.
- **Strict Instant English Speech**: Checks every sentence before speaking — translates any non-English script directly into English (fast cached HTTP translate first, LLM fallback), strips leftover non-English characters, and speaks immediately with zero letter-repeating stutters.

### 8. 10-Minute Compact Persona Thought Bubble
Every **10 minutes**, a tiny non-focus-stealing speech bubble pops gently above the Small Orb (or HUD) matching the active mode:
- **Normal Mode (Blue)**: **K.A.U.L.** — warm, caring companion.
- **Agent Mode (Red)**: **惡魔 (Demon)** — fierce/tsundere crimson spirit that still looks after you.
- **Code Mode (Green)**: **劍靈 (Sword Spirit)** — calm ancient sword spirit encouraging focus & rest.
- Strictly **≤ 20 characters**, never describes what is on your screen — only offers quick care, focus nudges, eye-rest, or drink-water reminders (with instant built-in fallback lines when offline).

---

## Download & Quick Start

1. Go to the [**Latest Release**](https://github.com/pandasum1386-bit/kaul-ai/releases/tag/latest) page.
2. Download **`KAUL.exe`** (and optional `KAUL-Guides-And-PWA.zip`).
3. Run **`KAUL.exe`** — no Python installation required.
4. Click the **Settings (gear)** icon to configure your **API key** (DeepSeek, OpenAI, Gemini, Claude) or select **Ollama** (local & free — e.g. `gemma3n:e4b`, `qwen3:4b`, `qwen3:9b`), and customize **theme presets, refresh rate (`30–165 Hz`), window rift animation, and custom coding apps** under **`UI THEME`**.

---

## Build From Source

```bash
git clone https://github.com/pandasum1386-bit/kaul-ai.git
cd kaul-ai
pip install -r requirements.txt
python main.py
```

Run tests (`54/54` passing):
```bash
python -m unittest discover -s tests -v
```


