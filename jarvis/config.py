"""Configuration management for J.A.R.V.I.S. AI Desktop Assistant."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List

APP_DIR = Path.home() / ".jarvis_ai"
CONFIG_FILE = APP_DIR / "config.json"

PROVIDER_PRESETS: Dict[str, Dict[str, str]] = {
    "deepseek": {
        "label": "DeepSeek API (deepseek-chat / reasoner)",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "ollama": {
        "label": "Ollama (Local — No API Key)",
        "base_url": "http://localhost:11434/v1",
        "model": "qwen2.5vl:7b",
    },
    "lmstudio": {
        "label": "LM Studio (Local — No API Key)",
        "base_url": "http://localhost:1234/v1",
        "model": "local-model",
    },
    "gemini": {
        "label": "Google Gemini (Classic + Live Voice)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "gemini-2.5-flash",
    },
    "openai": {
        "label": "OpenAI / Compatible",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-sonnet-4-20250514",
    },
    "openrouter": {
        "label": "OpenRouter (OpenAI-compat)",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "deepseek/deepseek-chat",
    },
    "custom": {
        "label": "Custom OpenAI-Compatible (vLLM / Local)",
        "base_url": "http://localhost:8000/v1",
        "model": "default",
    },
}

LOCAL_PROVIDERS = {"ollama", "lmstudio", "custom"}

GEMINI_LIVE_VOICES: List[str] = [
    "Charon",
    "Puck",
    "Kore",
    "Fenrir",
    "Aoede",
    "Zephyr",
    "Orus",
    "Leda",
]

DEFAULT_SYSTEM_PROMPT = (
    "You are Jarvis, a fast, direct AI assistant. "
    "Use tools for screen, web, files, and PC control. Never invent results. Zero filler, minimal punctuation."
)


@dataclass
class JarvisConfig:
    mode: str = "classic"

    # Classic API settings
    provider: str = "deepseek"
    api_key: str = ""
    base_url: str = "https://api.deepseek.com/v1"
    model: str = "deepseek-chat"
    temperature: float = 0.4
    max_tokens: int = 1200
    vision_mode: str = "auto"  # "auto" (image if supported else OCR), "image", or "ocr"
    auto_start_ollama: bool = True

    # Primary mounted folder + Second Brain directories (inspired by EricWTech JARVIS)
    workspace_dir: str = ""
    brain_raw_dir: str = ""
    brain_wiki_dir: str = ""
    brain_research_dir: str = ""
    brain_projects_dir: str = ""
    brain_skills_dir: str = ""
    memory_enabled: bool = True

    # Personal AI Identity (who you are)
    user_name: str = ""
    preferred_language: str = "Auto (match user)"
    user_profile: str = ""

    # Always-On Personal Companion & Low-CPU Screen Watcher
    screen_watch_enabled: bool = True
    screen_watch_mode: str = "smart"  # "smart" (~0% CPU, on-demand capture), "periodic", or "off"
    screen_watch_interval_sec: float = 10.0
    start_as_floating_orb: bool = False
    keep_in_tray_on_close: bool = True
    launch_at_startup: bool = False

    # PC Cursor Control & App/Website Permissions (opt-in safety)
    agent_mode: bool = False
    agent_max_steps: int = 90
    full_pc_access: bool = False
    allow_pc_control: bool = False
    virtual_cursor_only: bool = False  # When False, performs real mouse clicks & real keyboard typing alongside blue cursor FX
    confirm_pc_actions: bool = True
    typing_pet_enabled: bool = False  # Show Kuro-cat desktop pet & live virtual keyboard below Orb
    allowed_apps: str = "chrome, edge, firefox, notepad, calc, explorer, code, spotify, paint, word, excel"
    blocked_apps: str = "cmd, powershell, pwsh, regedit, taskmgr, diskpart, format, wscript, cscript"
    allowed_domains: str = ""
    blocked_domains: str = ""

    # Password required before sending any file or message to another human or bot
    security_password_hash: str = ""
    security_password_salt: str = ""

    # Behavior & safety
    system_prompt: str = DEFAULT_SYSTEM_PROMPT
    voice_enabled: bool = False  # Speak out every reply JARVIS sends
    listen_enabled: bool = True  # Allow microphone listening (disable to mute mic input)
    tts_engine: str = "piper"  # "piper" (local neural Piper TTS), "edge" (Edge Neural), or "pyttsx3"
    piper_voice_en: str = "en_GB-alan-medium"  # Piper English voice model
    piper_voice_zh: str = "zh_CN-huayan-medium"  # Piper Mandarin voice model
    whisper_model: str = "tiny"  # faster-whisper fallback model size: tiny (low RAM), base, small
    stt_engine: str = "sensevoice"  # "sensevoice" (sherpa-onnx 粵/普/EN), "google", or "whisper"
    jarvis_voice: str = "en-GB-RyanNeural"  # Edge English fallback/Cantonese companion voice
    jarvis_voice_zh_hk: str = "zh-HK-WanLungNeural"  # Cantonese (廣東話) voice
    jarvis_voice_zh_cn: str = "zh-CN-YunxiNeural"  # Mandarin (普通話/國語) voice
    voice_auto_lang: bool = True  # Auto-switch between English, Cantonese, and Mandarin when not translating to EN
    speak_english_translate: bool = True  # Translate non-English text replies and speak them out in English
    voice_chat_lang: str = "auto"  # STT language hint (auto = speak Cantonese/English/any language)
    hide_on_capture: bool = True
    always_on_top: bool = False
    code_mode: bool = False  # Coding Agent Mode (Small Orb Code Version + 60s code review)
    coding_apps: list[dict[str, str]] = field(default_factory=list)  # Custom coding app {"name", "path"}
    confirm_file_writes: bool = False  # Workspace & Second Brain writes require no prompt
    confirm_file_deletes: bool = True  # Hard safety outside workspace/Second Brain
    max_tool_steps: int = 54
    max_history_turns: int = 12
    recent_folders: list[str] = field(default_factory=list)
    hud_modules: list[str] = field(
        default_factory=lambda: [
            "telemetry_radar",
            "battery_mod",
            "device_mod",
            "weather_yuenlong",
            "voice_chat_mod",
            "storage_alerts",
            "controls_ecg",
        ]
    )
    disabled_skills: list[str] = field(default_factory=list)
    gmail_address: str = ""
    gmail_app_password: str = ""
    gcal_ics_url: str = ""

    # DeepSeek Harness (dsh) Runtime Configuration
    harness_mode: str = "standard"  # "standard", "ptc", "minimal", "creator"
    sandbox_policy: str = "workspace_write"  # "read_only", "workspace_write", "full_access"
    approval_policy: str = "elicit"  # "elicit" (ask for risky ops), "allow" (auto-approve), "deny"
    disabled_plugins: list[str] = field(default_factory=list)
    mcp_servers: list[dict] = field(default_factory=list)
    active_session_id: str = ""
    fish_audio_api_key: str = ""
    fish_audio_reference_id: str = ""
    kokoro_api_url: str = "http://localhost:8880/v1/audio/speech"
    kokoro_voice: str = "bm_george"
    preferred_browser: str = "default"

    # Antigravity Edition UI & Multi-API Profile Preferences
    surface_layout: str = "engineering"  # "knowledge" or "engineering"
    queue_messages: bool = True  # True = queue follow-ups, False = send immediately
    send_with_ctrl_enter: bool = False  # False = Enter sends, True = Ctrl+Enter sends
    prevent_sleep: bool = False

    # K.A.U.L. Customizable UI Gradient Theme Colors & Refresh Rate
    normal_theme_start: str = "#38bdf8"  # Light blue
    normal_theme_end: str = "#0d47a1"    # Deep blue
    agent_theme_start: str = "#ff6b6b"   # Light red
    agent_theme_end: str = "#8e0000"     # Deep red
    animation_fps: int = 60              # 30, 60, 90, 120, or 165 Hz
    window_rift_anim_enabled: bool = True  # Button -> converge -> big space rift -> pixel window trace
    auto_check_updates: bool = True
    ui_language: str = "zh-TW"  # "zh-TW" (matching screenshots) or "en"
    user_email: str = ""
    sidebar_collapsed: bool = False
    api_profiles: dict[str, dict] = field(default_factory=dict)

    def has_security_password(self) -> bool:
        return bool(self.security_password_hash and self.security_password_salt)

    def set_security_password(self, raw_password: str) -> None:
        import hashlib
        import secrets

        pw = (raw_password or "").strip()
        if not pw:
            self.security_password_hash = ""
            self.security_password_salt = ""
            return
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        self.security_password_salt = salt
        self.security_password_hash = digest

    def verify_security_password(self, candidate: str) -> bool:
        import hashlib
        import hmac

        if not self.has_security_password():
            return False
        pw = (candidate or "").strip()
        if not pw:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", pw.encode("utf-8"), self.security_password_salt.encode("utf-8"), 120_000
        ).hex()
        return hmac.compare_digest(digest, self.security_password_hash)

    def effective_provider_mode(self) -> str:
        """Map preset name to underlying API protocol."""
        if self.provider == "gemini":
            return "gemini"
        if self.provider == "anthropic":
            return "anthropic"
        return "openai"

    def is_local_provider(self) -> bool:
        """Return True when using a local OpenAI-compatible server (no API key required)."""
        return self.provider in LOCAL_PROVIDERS

    def expects_image_vision(self) -> bool:
        """Determine whether to send raw base64 images or OCR text to the active model."""
        if self.vision_mode == "ocr":
            return False
        if self.vision_mode == "image":
            return True
        # Auto detection: DeepSeek API models are text-only; use OCR screen reader automatically
        if self.provider == "deepseek":
            return False
        m = self.model.lower()
        if self.provider in ("ollama", "lmstudio", "custom"):
            vision_hints = ("vl", "vision", "llava", "minicpm-v", "gemma3", "pixtral", "moondream", "bakllava")
            return any(h in m for h in vision_hints)
        return True

    def allowed_directories(self) -> List[str]:
        """All user-selected directories JARVIS is permitted to access."""
        dirs = [
            self.workspace_dir,
            self.brain_raw_dir,
            self.brain_wiki_dir,
            self.brain_research_dir,
            self.brain_projects_dir,
            self.brain_skills_dir,
        ]
        seen: List[str] = []
        for d in dirs:
            if d and d.strip():
                norm = os.path.realpath(d.strip())
                if norm not in seen:
                    seen.append(norm)
        return seen

    def brain_map(self) -> Dict[str, str]:
        """Named map of Second Brain directories."""
        return {
            "workspace": self.workspace_dir,
            "raw": self.brain_raw_dir,
            "wiki": self.brain_wiki_dir,
            "research": self.brain_research_dir,
            "projects": self.brain_projects_dir,
            "skills": self.brain_skills_dir,
        }

    def normalized_base_url(self) -> str:
        return self.base_url.strip().rstrip("/")

    def add_recent_folder(self, folder: str) -> None:
        if not folder:
            return
        norm = os.path.abspath(folder)
        self.recent_folders = [norm] + [f for f in self.recent_folders if f != norm]
        self.recent_folders = self.recent_folders[:6]

    def save_provider_profile(self) -> None:
        """Snapshot current provider's api_key, base_url, and model into api_profiles."""
        if not isinstance(self.api_profiles, dict):
            self.api_profiles = {}
        self.api_profiles[self.provider] = {
            "api_key": self.api_key,
            "base_url": self.base_url,
            "model": self.model,
        }

    def switch_provider_profile(self, new_provider: str) -> None:
        """Save current provider settings and load saved profile (or preset) for new_provider."""
        self.save_provider_profile()
        self.provider = new_provider
        saved = self.api_profiles.get(new_provider) if isinstance(self.api_profiles, dict) else None
        preset = PROVIDER_PRESETS.get(new_provider, {})
        if isinstance(saved, dict) and (saved.get("base_url") or saved.get("model") or saved.get("api_key")):
            self.api_key = str(saved.get("api_key", ""))
            self.base_url = str(saved.get("base_url") or preset.get("base_url", ""))
            self.model = str(saved.get("model") or preset.get("model", ""))
        else:
            self.api_key = ""
            self.base_url = str(preset.get("base_url", ""))
            self.model = str(preset.get("model", ""))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "JarvisConfig":
        valid_fields = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return cls(**filtered)


def load_config(path: Path = CONFIG_FILE) -> JarvisConfig:
    """Load config from disk, falling back to defaults on missing/corrupt file."""
    try:
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return JarvisConfig.from_dict(raw)
    except Exception:
        pass
    return JarvisConfig()


def save_config(cfg: JarvisConfig, path: Path = CONFIG_FILE) -> None:
    """Persist config to disk with restrictive permissions on Unix."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg.to_dict(), indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
