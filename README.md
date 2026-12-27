<div align="center">

# ⚡ J.A.R.V.I.S. Desktop AI Assistant (`v2.5.0`)

**Your Personal Iron Man HUD, Skydive-Style Computer-Use Agent & Voice Assistant for Windows**

*Built with Python + PySide6 (Qt6) · Works with DeepSeek, Ollama, LM Studio, OpenAI, Claude & Gemini · Zero \$500/mo Subscription*

[![Release](https://img.shields.io/badge/Release-v2.5.0-00e5ff?style=for-the-badge)](https://github.com/pandasum1386-bit/jarvis-ai-assistant/releases/tag/latest)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0e5a8a?style=for-the-badge)](#download--quick-start)
[![Voice](https://img.shields.io/badge/Voice-粵語%20%7C%20普通話%20%7C%20EN-00f5a0?style=for-the-badge)](#trilingual-voice--natural-tts)
[![Local AI](https://img.shields.io/badge/Local%20AI-Ollama%20%26%20LM%20Studio-ffb800?style=for-the-badge)](#works-with-any-ai-model)

[**Download Latest `.exe`**](https://github.com/pandasum1386-bit/jarvis-ai-assistant/releases/tag/latest) · [**Features**](#-why-jarvis) · [**Built-In Skills**](#-13-built-in-markdown-skills) · [**DeepSeek Harness Plugin**](#-deepseek-harness-plugin) · [**Build From Source**](#-build-from-source)

</div>

---

## 🚀 Why J.A.R.V.I.S.?

Cloud computer-use agents like OpenAI Skydive cost **\$100–\$500/month**, lock you into one provider, and send your entire screen to one cloud.

**J.A.R.V.I.S.** gives you the same **see → think → act → verify** desktop control inside a sleek **transparent blue glass Iron Man HUD** — running on **DeepSeek**, **Ollama / LM Studio (free & local)**, or any API key you choose, with **Cantonese / Mandarin / English** voice built right in.

| Capability | OpenAI Skydive | **J.A.R.V.I.S. v2.5.0** |
|---|---|---|
| Real-time screen + mouse & keyboard control | Mac-first | **Windows native (`SendInput` + DPI v2)** |
| Cost | Up to \$500/mo | **Free & local (Ollama) or pay-per-use API** |
| Cantonese / Mandarin / English voice | Limited | **SenseVoice + Kokoro / Piper / Fish Audio** |
| Choose your AI model | Locked | **DeepSeek, Ollama, LM Studio, OpenAI, Claude, Gemini** |
| Floating Orb + Glass HUD | No | **Transparent blue glass HUD + single-click Small Orb** |
| Custom Markdown skills & Second Brain | No | **13 built-in skills + persistent memory** |
| Self-debug & GitHub integration | No | **Built-in `gh`, `git` & unittest self-heal tools** |

---

## ✨ Core Features

### 🧠 1. Unified Agent Mode (Skydive + Full PC)
- **One Approval Button**: **`AGENT MODE: OFF / ON (SKYDIVE)`** unifies **Autonomous Agent Mode**, **Skydive Visual Mouse & Keyboard**, and **Full PC Access** behind a single confirmation prompt.
- **Continuous Self-Fixing Loop**: Plans multi-step tasks, operates your apps visually, checks errors, fixes bugs, and keeps going until every step is actually done.
- **Skydive-First, Minimal PowerShell**: Prefers direct tools and visual mouse/keyboard actions instead of spamming `cmd` / PowerShell commands.
- **WhatsApp Auto-Reply Mode (`WA AUTO`)**: Permission-gated toggle that opens WhatsApp, checks unread chats, and replies politely in each chat's language.
- **Prompt-Free Workspace & Second Brain**: Full freedom to read, write, edit, and organize files inside your mounted folder and Second Brain (`raw`, `wiki`, `research`, `projects`, `skills`).

### 🖱️ 2. FreeFall & OpenSky Mouse / Keyboard Engine
Powered by battle-tested Windows techniques adapted from **FreeFall** and **OpenSky**:
- **Per-Monitor DPI Awareness v2** — clicks land on exact physical pixels even on 125% / 150% displays.
- **Multi-Monitor Virtual Desktop `SendInput`** + **DWM Visible Window Bounds** — excludes invisible Windows resize borders.
- **Hardware Scan Codes & Extended Key Flags** — arrows, Home/End, Delete, Win, punctuation, media keys, and horizontal scroll all work reliably.
- **15ms Exact Typing Pacing** + guaranteed `try/finally` modifier key-up safety (no stuck `Ctrl`/`Shift`/`Alt`/`Win`).
- **Skydive Curved Cursor Animation** — smooth **quadratic Bezier glide**, glowing neon-cyan motion trail, and smooth fade-in/fade-out (never teleports or abruptly disappears).
- **Double-Esc Killswitch & True One-Click Cancel**: Press **`Esc` × 2** within 1 second (zero idle CPU hook overhead) or click **`🛑 CANCEL`** to instantly stop thinking, kill TTS audio, stop listening, hide the Web Results window, and say **`Canceled.`**.

### 🪟 3. Transparent Blue Glass HUD & Clean Small Orb
- **Full Glass HUD**: Almost-transparent blue glass backdrop with crisp, slightly transparent buttons and input boxes designed for effortless readability.
- **Clean Small Orb**: Compact always-on-top Arc Reactor companion. **Single-click** toggles the floating **Quick Ask** popup beside it; **double-click** opens the full HUD; **right-click** opens the menu.
- **Multi-Window Workspace (`WIN ▾` / `WINDOWS ▾`)**: Pop out **PC Spec & Usage**, **5-Day Yuen Long Weather**, **Live Voice Chat**, **Web Research**, and **Quick Ask** simultaneously.
- **Lightweight & Single-Instance**: `CreateMutexW` + `QLockFile` prevents two JARVIS instances from running/talking at once, and optimized animation timers keep CPU and RAM low.

### 🗣️ 4. Trilingual Voice & Natural TTS
- **SenseVoice (`sherpa-onnx`) + faster-whisper** — accurate **Cantonese (廣東話)**, **Mandarin (普通話)**, and **English** speech recognition with automatic Whisper cache eviction to save RAM.
- **Choice of TTS Engines**: Standalone built-in **`kokoro-onnx`** (`bm_george`), local **Piper TTS** (fixed EXE `espeak-ng-data` bundling), **Fish Audio API**, and **Edge Neural / pyttsx3** fallback.
- **Clean Speech Engine**: Strips markdown, emojis, URLs, excess punctuation, and `J.A.R.V.I.S.` dot glitches so replies sound natural with zero awkward pauses.
- **Barge-In & Live Captions**: Live Cantonese transcript displayed in the floating Voice Chat window with one-click **`✓ DONE`** and **`🛑 CANCEL`**.

### 🌐 5. Smart Single-Window Web Research & Photos
- Always opens links in your chosen **preferred browser** (Chrome, Edge, Firefox, Brave, Opera, or system default) via Windows Registry `App Paths` lookup, reusing one browser window (`new=0`).
- **Photos & Graphs Fixed**: Fetches thumbnails with `Referer` headers across **Wikimedia Commons**, **Wikipedia**, **Bing Images**, and **DuckDuckGo Images**.
- **Clean Result Cards**: Normalized text, concise snippets, clean domain badges, and no random auto-popups on normal replies.

### 🔧 6. GitHub Self-Heal & Works With Any AI Model
- **Self-Debug Tools**: Built-in `github_cli` (`gh`), `git_command` (`git`), and `self_diagnose_and_test` (`py_compile` + `unittest`) let JARVIS inspect CI logs, diagnose tracebacks, patch bugs, re-test, and push updates.
- **Any AI Provider**: Built-in presets for **DeepSeek API** (default), **Ollama** & **LM Studio** (local, no API key), **OpenAI**, **Google Gemini**, **OpenRouter**, **Anthropic Claude**, and custom OpenAI-compatible servers.
- **Smart Screen Reading**: Vision models receive screenshots directly; text-only models like DeepSeek automatically use offline **RapidOCR** (English + Chinese).
- **OpenClaw + Gmail / Google Calendar + Local Weather**: Explores files/apps visually like OpenClaw & Skydive, connects to **Gmail & Google Calendar**, and displays live local temperature and 5-day weather forecasts.

---

## 📚 13 Built-In Markdown Skills (`guides/`)

Auto-discovered and toggleable in the **SKILLS ▾** menu:

- `jarvis_core_rules.md` — AI respect rules, every Windows WhatsApp button & reply flow, Windows OS handbook
- `skydive_computer_use.md` — Real-time Skydive see → think → act → verify workflow
- `mode_and_permission_rules.md` — Check active mode first, minimize CMD/PowerShell, honest permission limits
- `whatsapp_assistant.md` — Full WhatsApp Desktop & Web playbook
- `youtube_music_player.md` — Play YouTube songs, find videos & control YouTube Music
- `github_self_heal.md` — GitHub CLI, CI failure triage & self-debug loop
- `windows_os_playbook.md` · `web_research_pro.md` · `coding_debug_assistant.md`
- `pdf_master_guide.md` · `deepseek_pdf_maker.md` · `excel_data_analyst.md` · `pc_maintenance_cleaner.md`

---

## 🧩 DeepSeek Harness Plugin

Includes **`@dsh-external/jarvis-hud-companion`** inside [`dsh-plugin-jarvis/`](./dsh-plugin-jarvis) — a zero-dependency Cordis bundle plugin for **DeepSeek Harness (`dsh`)** with a matching glass HUD & Small Orb web UI (`http://127.0.0.1:3099`):

```bash
dsh plugin --profile web add link:/path/to/jarvis-ai-assistant/dsh-plugin-jarvis
```

---

## 📥 Download & Quick Start

1. Open the **[Latest Release](https://github.com/pandasum1386-bit/jarvis-ai-assistant/releases/tag/latest)** page *(sign in to GitHub if the repo is private)*.
2. Download **`JARVIS.exe`** (or **`Antigravity.exe`** + **`JARVIS-Guides-And-PWA.zip`**).
3. Run `JARVIS.exe` (use `JARVIS.exe --orb` to launch directly as the Small Orb).
4. Open **⚙ Settings** → pick **DeepSeek API**, **Ollama**, or your preferred model → select your **browser** & **voice engine** → click **Test Uplink**.
5. Click **`AGENT MODE: OFF`** to approve Skydive + Full PC autonomous control whenever you want JARVIS to operate your PC.

> **Safety reminder:** Press **`Esc` twice** or click **`🛑 CANCEL`** anytime to immediately halt JARVIS.

---

## 🛠 Build From Source

```bash
git clone https://github.com/pandasum1386-bit/jarvis-ai-assistant.git
cd jarvis-ai-assistant
pip install -r requirements.txt
python main.py
```

To package `dist\JARVIS.exe` on Windows, double-click **`build_exe.bat`**. Automated Windows builds publish directly to the rolling **`latest`** GitHub Release via `.github/workflows/build-windows-exe.yml`.

---

<div align="center">

*Built for speed, privacy, and total desktop control — your PC, your models, your J.A.R.V.I.S.*

</div>
