# @dsh-external/jarvis-hud-companion

A **DeepSeek Harness (`dsh`)** Cordis bundle plugin with the same transparent blue glass **J.A.R.V.I.S. HUD**, **single-click Small Orb**, and core tools as the desktop app.

## Included Functions
- **Matching Glass HUD & Small Orb UI** (`http://127.0.0.1:3099`):
  - Almost-transparent blue glass background with clear semi-transparent controls.
  - Lightweight animated **Arc Reactor** core.
  - **Mini Orb** mode (clean Small Orb — single click opens the **Quick Ask** popup beside it, double-click restores the full HUD).
- **Registered DeepSeek Harness Tools** (`ctx.tools`):
  - `jarvis_get_pc_spec` — live CPU, RAM, OS, and uptime telemetry.
  - `jarvis_get_weather` — 5-day Yuen Long weather report via Open-Meteo.
  - `jarvis_play_youtube` — find YouTube videos or play songs on YouTube Music in a single browser window.
  - `jarvis_launch_desktop_hud` — launch the desktop `JARVIS` Small Orb or full HUD (single-instance protected).
  - `jarvis_cancel` — one-click cancel for active plugin operations.
- **Voice Chat (Cantonese / Mandarin / English)** + clean TTS (strips markdown, URLs, and extra punctuation).

## Install in DeepSeek Harness

### Option 1: Local folder (recommended for development)
```bash
dsh plugin --profile web add link:/absolute/path/to/jarvis_ai/dsh-plugin-jarvis
```
Restart `dsh web`, then open **http://127.0.0.1:3099**.

### Option 2: Direct `--patch` overlay
Create a `cordis.patch.yml` pointing to the absolute path of `lib/index.js`:
```yaml
- insert:
    - id: jarvis-hud-companion
      name: '/absolute/path/to/jarvis_ai/dsh-plugin-jarvis/lib/index.js'
      config:
        hudPort: 3099
        autoLaunchDesktopHud: false
        weatherCity: Yuen Long
        weatherLat: 22.4445
        weatherLon: 114.0222
```
Run:
```bash
dsh web --patch ./cordis.patch.yml
```

## Verify
```bash
dsh web --dump-config | grep jarvis-hud-companion
```
