<div align="center">

# K.A.U.L. AI (`v3.0.0`)

**Keeping All Users Lazy — Your Personal Windows Desktop AI Agent, Rounded One-UI HUD & Voice Assistant**

*Built with Python + PySide6 (Qt6) · Works with DeepSeek, Ollama (Gemma E4B & local models), LM Studio, OpenAI, Claude & Gemini*

[![Release](https://img.shields.io/badge/Release-v3.0.0-38bdf8?style=for-the-badge)](https://github.com/pandasum1386-bit/kaul-ai/releases/tag/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0d47a1?style=for-the-badge)](#download--quick-start)
[![Voice](https://img.shields.io/badge/Voice-粵語%20%7C%20普通話%20%7C%20EN-ff6b6b?style=for-the-badge)](#voice--instant-english-tts)
[![Local AI](https://img.shields.io/badge/Local%20AI-Ollama%20%26%20Gemma%20E4B-0a84ff?style=for-the-badge)](#works-with-any-ai-model)

[**Download Latest `KAUL.exe`**](https://github.com/pandasum1386-bit/kaul-ai/releases/tag/latest) · [**Features**](#-key-features) · [**Built-In Skills**](#-skills--guides) · [**Build From Source**](#-build-from-source)

</div>

---

## What is K.A.U.L.?

- **K** — **Keeping**
- **A** — **All**
- **U** — **Users**
- **L** — **Lazy**

**Cantonese & English Wake Words**: `["kaul", "高爾", "call", "koul"]`

K.A.U.L. operates your Windows PC like a real human user using a **blue AI cursor** and keyboard, listens accurately to **Hong Kong Cantonese (廣東話)**, speaks back strictly in **fast, natural English**, and wraps everything in a **rounded One-UI inspired dark-glass HUD** with custom pixel-art animations.

---

## Key Features

### 1. Pixel Space-Rift Startup & Shutdown + Pixel UI Accents
- **Startup Splash**: Tears open a glowing pixel-art space rift across the center of your screen, reveals the circular **`KAUL`** core (`K.A.U.L. — Keeping All Users Lazy`) with a **0%–100%** pixel progress ring, absorbs all orbiting pixels into the **Small Orb**, and flies with a pixel trail right to the bottom-right corner.
- **Shutdown Animation**: Collapses cleanly back into a closing pixel rift on exit.
- **Pixel-Hybrid Animations**: Pixel sparks across click particle bursts, HUD open/close scan sweeps, Constellation mind-map star nodes, Small Orb click ripples, and Small Orb drag trails (**0% CPU when idle**).

### 2. Constellation / Mind-Map HUD & Customizable Blue / Red Themes
- **HUD Center Core**: Drifting multi-directional pixel stars linked like a constellation / mind map surrounding a shadowed **`KAUL`** circle. Voice waveform rings appear **strictly during active Live Voice Chat**.
- **Small Orb**: Sleek compact **Mark 85**-inspired orb with a single **`AGENT`** toggle button and pixel drag trail.
- **One-UI Rounded Design + Custom Font**: Bundled **`AaYuanWeiTuSi`** rounded font, white primary text, custom vector icons (**no emojis**), circular icon buttons, and rounded Settings panels.
- **Customizable `UI THEME` Tab**: Manage **Normal Mode** (default Light Blue `#38bdf8` → Deep Blue `#0d47a1`) and **Agent Mode** (default Light Red `#ff6b6b` → Deep Red `#8e0000`) gradients live.

### 3. Unified Skydive Agent Mode & Blue-Cursor-First Control
- **One Approval Toggle**: Unifies autonomous Agent Mode, visual mouse/keyboard control, and Full PC access.
- **No Unnecessary Shell/CMD**: Prioritizes operating apps visually like a human user (`capture_screen` → `list_ui_buttons` → `click_ui_button` → `click_mouse` / `type_text` / `press_hotkey` / `scroll_screen`).
- **Windows UI Automation (OpenSky/FreeFall-style)**: Accurately discovers and clicks EN & CJK UI buttons with Per-Monitor DPI Awareness v2 and curved Bezier blue cursor animations.
- **Small Local Model Friendly**: Compact 14-tool subset for Gemma E4B / 1B–4B Ollama models, plain-text JSON tool-call fallback, `keep_alive: 30m`, and automatic HTTP 429/500/502/503/504 retry & graceful degradation.

### 4. Music-Only Card + Typing Friend 98-Key + Document Upload
- **Music Control Card**: Appears above the Small Orb Quick Ask bar **only when actually listening** on **Apple Music, Spotify, YouTube Music, or YouTube**, with thumbnail box, track title, gradient progress bar, and circular media buttons.
- **Typing Friend (98-Key 3D Metallic Keyboard)**: Live keycap press animations, recent typed preview, **2-slot clipboard copy history**, and **1 manual quick note** underneath (cat removed).
- **`UPLOAD DOC`**: One-click upload for **PDF, DOCX, TXT, MD, CSV, JSON, code files, and PNG/JPG/WEBP/BMP images**.
- **Clean Modular HUD**: Consolidated telemetry (removed duplicate panels) + new **Battery & Power (`battery_mod`)** and **Device Info (`device_mod`)** modules.

### 5. Voice & Instant English TTS
- **Sharper Cantonese STT**: Explicit SenseVoice `language="yue"` mode, automatic mic peak normalization, 1.15s natural mid-sentence pause window, and `beam_size=3` Whisper fallback with HK Cantonese / `高爾 Kaul` prompt.
- **Strict Instant English Speech**: Checks every sentence before speaking — translates any non-English script directly into English (fast cached HTTP translate first, LLM fallback), strips any leftover non-English characters, and starts speaking immediately with zero letter-repeating stutters.

---

## Download & Quick Start

1. Go to the [**Latest Release**](https://github.com/pandasum1386-bit/kaul-ai/releases/tag/latest) page.
2. Download **`KAUL.exe`** (and optional `KAUL-Guides-And-PWA.zip`).
3. Run **`KAUL.exe`** — no Python installation required.
4. Click the **Settings (gear)** icon to configure your **API key** (DeepSeek, OpenAI, Gemini, Claude) or select **Ollama** (local & free), and customize colors under **`UI THEME`**.

---

## Skills & Guides

Click **`SKILLS`** in the HUD dock to enable, disable, or install Markdown skill files stored in `guides/` / `skills/` — including computer use, Windows automation, WhatsApp assistant, PDF creation, YouTube Music, GitHub self-heal, and best practices synthesized from 12+ leading AI/open-source agent architectures (`guides/ai_agent_best_practices.md`).

---

## Build From Source

```bash
git clone https://github.com/pandasum1386-bit/kaul-ai.git
cd kaul-ai
pip install -r requirements.txt
python main.py
```

Run tests:
```bash
python -m unittest discover -s tests -v
```
