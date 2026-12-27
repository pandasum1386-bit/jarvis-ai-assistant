# J.A.R.V.I.S. Desktop AI Assistant (Windows `.exe`)

An Iron Man–inspired desktop AI assistant HUD built with **Python + PySide6 (Qt6)**, supporting **both Classic API Mode and Gemini Live Real-Time Voice Mode with barge-in interrupt & Second Brain folders**.It can use a agent mode look like open claw and skydive. it can open any web and connect google calendar and temp of your place

## Features

- **Always-On Personal AI Companion (Small Floating Icon + Always Watching Screen)**
  - **Floating Arc Reactor Orb**: Click `◉` (or close the window) to turn JARVIS into a tiny draggable Arc Reactor icon always sitting on top of your screen, plus a **Windows System Tray** icon.
  - **Quick Ask Pill (`Ctrl+Shift+J`)**: Single-click the floating orb or press **`Ctrl+Shift+J`** inside *any* app to pop up a compact Stark command bar and see answers right next to the orb—no need to open the full window! (Double-click orb for full HUD; right-click for instant menu.)
  - **Continuous Background Screen Watcher**: Quietly watches your screen every few seconds (only updating when the screen actually changes) and shows an amber rotating scanner ring around the orb. Whenever you ask anything, JARVIS *already knows* what app, webpage, or error is on your screen! Pause anytime with one click.
  - **Personal AI Identity**: Tell JARVIS your name, preferred language (English / Cantonese / Mandarin), and personal profile in **SETTINGS → PERSONAL AI & WATCHER**, plus automatic persistent memory (`MEMORY.md`).
  - Optional **"Start directly as small Floating Orb"** mode (or run `JARVIS.exe --orb`).
- **Gemini Live Real-Time Voice Mode (Barge-In Interrupt)**
  - Bidirectional WebSocket audio streaming (`16 kHz` mic in, `24 kHz` speaker out) using Gemini's `BidiGenerateContent` Live API.
  - **Interrupt anytime**: click **STOP TALK** to immediately cut off speech mid-sentence (also handles Gemini's native `interrupted` event).
  - **Voice picker**: choose from `Charon`, `Puck`, `Kore`, `Fenrir`, `Aoede`, `Zephyr`, `Orus`, or `Leda` in Settings.
  - **Live Screen Sharing**: toggle **LIVE SCREEN: ON** to stream periodic screen frames during a Live conversation.
  - **Live Tool Calling**: JARVIS can open websites, inspect files, save memories, and load skills *while* talking to you.
- **DeepSeek API & Local Models (Ollama / LM Studio — No API Key)**
  - **DeepSeek API** preset (`https://api.deepseek.com/v1`, `deepseek-chat` / `deepseek-reasoner`) built in as the default provider.
  - **Ollama** (`http://localhost:11434/v1`) and **LM Studio** (`http://localhost:1234/v1`) presets work 100% locally with **no API key**.
  - Click **DETECT** next to the Model field in Settings to auto-list your installed Ollama / LM Studio / DeepSeek models.
  - **Smart Screen Reading**: Vision models (like Ollama `qwen2.5vl:7b` or `llama3.2-vision`) receive the screenshot image directly; **DeepSeek API** and text-only local models (like `deepseek-r1`, `qwen2.5`, `llama3.1`) automatically run offline **RapidOCR** (English + Chinese) + Windows active-window reading so they can still read your screen!
  - Also supports **Google Gemini**, **OpenAI**, **OpenRouter**, **Anthropic Claude**, and any **Custom OpenAI-Compatible** server.
  - Built-in **TEST UPLINK** button to verify your connection immediately.
- **Read Your Screen (Vision)**
  - One-click **SCAN SCREEN** (hides JARVIS briefly to capture what is behind it), **IMAGE** file attach, or ask naturally (*"what's on my screen?"*).
- **Help Open & Browse the Web**
  - Tools: `open_website`, `search_web` (Google, Bing, DuckDuckGo, YouTube), and `fetch_webpage`.
- **Second Brain Folders, Memory & Custom Skills**
  - Configure dedicated directories in **SETTINGS → SECOND BRAIN FOLDERS**:
    - **Main Workspace** (your selected folder)
    - **Raw / Inbox**
    - **Context / Wiki** (auto-reads/writes `MEMORY.md` across sessions!)
    - **Research**
    - **Projects**
    - **Skills / Agents** (auto-discovers `*/SKILL.md` and `*.md` custom skills so JARVIS can load them with `load_skill`)
  - Strict sandbox path-traversal protection + confirmation dialogs before creating/overwriting or deleting files.
- **Iron Man HUD Design**
  - Animated holographic **Arc Reactor core** changing color/speed by state (`NOMINAL`, `THINKING`, `LISTENING`, `SPEAKING`, `SCANNING`, `EXECUTING`, `ERROR`).
  - Frameless translucent dark-glass window + **Mini Floating Orb Mode** (`◉`).

## How to Build `JARVIS.exe` on Windows

1. Copy the `jarvis_ai` folder to your Windows PC.
2. Double-click **`build_exe.bat`**.
   - Creates a virtual environment, installs dependencies + PyInstaller, generates `assets\jarvis.ico`, and builds **`dist\JARVIS.exe`**.
3. Run `dist\JARVIS.exe`.
4. Click **⚙ SETTINGS**:
   - **API & GEMINI LIVE**: paste your Google AI Studio Gemini API key (or OpenAI/Claude/Ollama key), pick your Live voice, and click **TEST UPLINK**.
   - **SECOND BRAIN FOLDERS**: select your workspace, wiki/memory, research, projects, and skills folders.
5. Click **START LIVE** for real-time voice conversation (or chat normally in Classic mode).

> **Alternative (No Python required locally):** Push this folder to a GitHub repo and run the included **Build Windows EXE** workflow (`.github/workflows/build-windows-exe.yml`) in the **Actions** tab to download `JARVIS.exe`.

## Run Without Building `.exe`

Double-click **`run_jarvis.bat`** on Windows (or run `python main.py` after `pip install -r requirements.txt`).
