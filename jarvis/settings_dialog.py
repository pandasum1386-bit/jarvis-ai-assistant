"""Stark HUD styled tabbed Settings Dialog (API & Live, Second Brain, Safety)."""

from __future__ import annotations

import os
import threading

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .ai_client import JarvisAIClient
from .config import (
    DEFAULT_SYSTEM_PROMPT,
    PROVIDER_PRESETS,
    JarvisConfig,
)
from .voice import (
    CANTONESE_NEURAL_VOICES,
    ENGLISH_NEURAL_VOICES,
    MANDARIN_NEURAL_VOICES,
    PIPER_ENGLISH_VOICES,
    PIPER_MANDARIN_VOICES,
    STT_LANGUAGES,
    WHISPER_MODELS,
    VoiceEngine,
)

DIALOG_QSS = """
QDialog {
    background-color: #060e1c;
    color: #f4f8ff;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}
QTabWidget::pane {
    border: 1px solid rgba(255, 255, 255, 0.18);
    background-color: #0a162a;
    border-radius: 16px;
    padding: 4px;
}
QTabBar::tab {
    background-color: #0e1e36;
    color: #cfe3ff;
    padding: 8px 16px;
    margin-right: 5px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-bottom: none;
    border-top-left-radius: 14px;
    border-top-right-radius: 14px;
    font-weight: 600;
    font-size: 11px;
}
QTabBar::tab:selected {
    background-color: #0a84ff;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.35);
    border-bottom: none;
}
QLabel {
    color: #eef5ff;
    font-size: 12px;
}
QLineEdit, QComboBox, QPlainTextEdit, QDoubleSpinBox, QSpinBox {
    background-color: #0d1d34;
    color: #ffffff;
    border: 1.2px solid rgba(255, 255, 255, 0.20);
    border-radius: 12px;
    padding: 7px 12px;
    font-size: 12px;
}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {
    border: 1.5px solid #0a84ff;
    background-color: #112644;
}
QCheckBox {
    color: #f2f7ff;
    spacing: 8px;
    font-size: 12px;
}
QPushButton {
    background-color: #132846;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.20);
    border-radius: 14px;
    padding: 7px 15px;
    font-weight: 600;
    font-size: 11px;
}
QPushButton:hover {
    background-color: #0a84ff;
    border-color: #8fd0ff;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #0066cc;
    border-color: #ffffff;
}
QPushButton#primaryBtn {
    background-color: #0a84ff;
    color: #ffffff;
    border: 1px solid rgba(255, 255, 255, 0.38);
    border-radius: 14px;
}
QPushButton#primaryBtn:hover {
    background-color: #369cff;
}
"""


class SettingsDialog(QDialog):
    """Modal dialog for API keys, Gemini Live voice, Second Brain folders, and safety."""

    test_finished = Signal(bool, str)
    models_fetched = Signal(bool, object)

    def __init__(self, config: JarvisConfig, parent=None, icon_path=None) -> None:
        super().__init__(parent)
        self._icon_path = icon_path
        self.setWindowTitle("K.A.U.L. // Keeping All Users Lazy — Settings")
        self.setMinimumWidth(620)
        self._config = JarvisConfig.from_dict(config.to_dict())
        _code_on = bool(getattr(self._config, "code_mode", False))
        _agent_on = bool(getattr(self._config, "agent_mode", False))
        if _code_on:
            self.setStyleSheet(
                DIALOG_QSS
                + """
QDialog { background-color: #041810; color: #ecfdf5; }
QTabWidget::pane { background-color: #062216; border: 1px solid rgba(74, 222, 128, 0.45); }
QTabBar::tab { background-color: #082e1e; color: #bbf7d0; border: 1px solid rgba(74, 222, 128, 0.25); }
QTabBar::tab:selected { background-color: #065f46; color: #ffffff; border-color: #4ade80; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { background-color: #062418; color: #ecfdf5; border: 1px solid rgba(74, 222, 128, 0.42); }
QLineEdit:focus, QPlainTextEdit:focus { border: 1.5px solid #4ade80; }
QPushButton { background-color: #0a3c26; color: #dcfce7; border: 1px solid rgba(74, 222, 128, 0.48); }
QPushButton:hover { background-color: #166534; border-color: #86efac; }
QPushButton#primaryBtn { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #4ade80, stop:1 #065f46); border-color: #86efac; }
QPushButton#primaryBtn:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #86efac, stop:1 #047857); }
QCheckBox { color: #dcfce7; }
"""
            )
        elif _agent_on:
            self.setStyleSheet(
                DIALOG_QSS
                + """
QDialog { background-color: #180407; color: #ffeae4; }
QTabWidget::pane { background-color: #22060a; border: 1px solid rgba(255, 86, 60, 0.45); }
QTabBar::tab { background-color: #2e080c; color: #ffd0c4; border: 1px solid rgba(255, 86, 60, 0.25); }
QTabBar::tab:selected { background-color: #8e0000; color: #ffffff; border-color: #ff6b6b; }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { background-color: #28070b; color: #ffeae4; border: 1px solid rgba(255, 92, 68, 0.42); }
QLineEdit:focus, QPlainTextEdit:focus { border: 1.5px solid #ff6b6b; }
QPushButton { background-color: #3d0a10; color: #ffe2da; border: 1px solid rgba(255, 92, 68, 0.48); }
QPushButton:hover { background-color: #8e1418; border-color: #ff9c7a; }
QPushButton#primaryBtn { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #ff6b6b, stop:1 #8e0000); border-color: #ff9c8a; }
QPushButton#primaryBtn:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #ff8578, stop:1 #b00000); }
QCheckBox { color: #ffe2da; }
"""
            )
        else:
            self.setStyleSheet(DIALOG_QSS)
        self.test_finished.connect(self._on_test_result)
        self.models_fetched.connect(self._on_models_fetched)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        header = QLabel("K.A.U.L. SYSTEM CONFIGURATION")
        hdr_col = "#86efac" if _code_on else ("#ff9c8a" if _agent_on else "#f4f8ff")
        header.setStyleSheet(f"color: {hdr_col}; font-size: 15px; font-weight: bold; letter-spacing: 0.8px;")
        layout.addWidget(header)

        tabs = QTabWidget()
        tabs.addTab(self._build_api_tab(), "API & MODELS")
        tabs.addTab(self._build_personal_tab(), "PERSONAL & WATCH")
        tabs.addTab(self._build_permissions_tab(), "PC CONTROL & RULES")
        tabs.addTab(self._build_brain_tab(), "SECOND BRAIN")
        tabs.addTab(self._build_safety_tab(), "SAFETY & PERSONA")
        tabs.addTab(self._build_theme_tab(), "UI THEME")
        layout.addWidget(tabs)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        btn_row = QHBoxLayout()
        self.test_btn = QPushButton("TEST UPLINK")
        self.test_btn.clicked.connect(self._test_uplink)
        btn_row.addWidget(self.test_btn)
        btn_row.addStretch()
        cancel_btn = QPushButton("CANCEL")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("SAVE CONFIG")
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(self._save_and_accept)
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _build_api_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)
        form.setSpacing(9)
        form.setContentsMargins(14, 14, 14, 14)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Classic Mode (DeepSeek, Local Ollama/LM Studio, OpenAI, Gemini, Claude)", "classic")
        self.mode_combo.addItem("Gemini Live Mode (Real-Time Voice + Barge-In Interrupt)", "live")
        idx = self.mode_combo.findData(self._config.mode)
        if idx >= 0:
            self.mode_combo.setCurrentIndex(idx)
        form.addRow("Default Mode:", self.mode_combo)

        self.provider_combo = QComboBox()
        for key, info in PROVIDER_PRESETS.items():
            self.provider_combo.addItem(info["label"], key)
        idx = self.provider_combo.findData(self._config.provider)
        if idx >= 0:
            self.provider_combo.setCurrentIndex(idx)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        form.addRow("Provider:", self.provider_combo)

        key_row = QHBoxLayout()
        self.api_key_edit = QLineEdit(self._config.api_key)
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("Paste API key (leave empty for local Ollama / LM Studio)")
        self.toggle_key_btn = QPushButton("SHOW")
        self.toggle_key_btn.setFixedWidth(68)
        self.toggle_key_btn.clicked.connect(self._toggle_key_visibility)
        key_row.addWidget(self.api_key_edit)
        key_row.addWidget(self.toggle_key_btn)
        form.addRow("API Key:", key_row)

        self.base_url_edit = QLineEdit(self._config.base_url)
        form.addRow("Base URL:", self.base_url_edit)

        model_row = QHBoxLayout()
        self.model_edit = QLineEdit(self._config.model)
        self.detect_models_btn = QPushButton("DETECT")
        self.detect_models_btn.setToolTip("Fetch available models from Ollama, LM Studio, DeepSeek, or API")
        self.detect_models_btn.setFixedWidth(76)
        self.detect_models_btn.clicked.connect(self._fetch_models)
        model_row.addWidget(self.model_edit)
        model_row.addWidget(self.detect_models_btn)
        form.addRow("Model:", model_row)

        self.vision_mode_combo = QComboBox()
        self.vision_mode_combo.addItem("Auto (Image for Vision LLMs / Local OCR for DeepSeek & Text LLMs)", "auto")
        self.vision_mode_combo.addItem("Force Vision Image (qwen2.5vl, llama3.2-vision, gpt-4o, gemini)", "image")
        self.vision_mode_combo.addItem("Force Local OCR Text (Best for DeepSeek & text-only local models)", "ocr")
        vm_idx = self.vision_mode_combo.findData(self._config.vision_mode)
        if vm_idx >= 0:
            self.vision_mode_combo.setCurrentIndex(vm_idx)
        form.addRow("Screen Reading:", self.vision_mode_combo)

        self.auto_start_ollama_chk = QCheckBox(
            "Auto-start Ollama server & preload my selected model when J.A.R.V.I.S. opens"
        )
        self.auto_start_ollama_chk.setChecked(self._config.auto_start_ollama)
        form.addRow("", self.auto_start_ollama_chk)

        self.browser_combo = QComboBox()
        for bid, blbl in (
            ("default", "System Default Browser"),
            ("chrome", "Google Chrome"),
            ("edge", "Microsoft Edge"),
            ("firefox", "Mozilla Firefox"),
            ("brave", "Brave Browser"),
            ("opera", "Opera"),
        ):
            self.browser_combo.addItem(blbl, bid)
        b_idx = self.browser_combo.findData(getattr(self._config, "preferred_browser", "default"))
        if b_idx >= 0:
            self.browser_combo.setCurrentIndex(b_idx)
        form.addRow("Preferred Browser:", self.browser_combo)

        # JARVIS Local Voice (Piper TTS + faster-whisper STT)
        jarvis_v_lbl = QLabel("— JARVIS VOICE & MIC (PIPER TTS + FASTER-WHISPER) —")
        jarvis_v_lbl.setStyleSheet("color: #00f5a0; font-size: 11px; font-weight: bold; margin-top: 6px;")
        form.addRow(jarvis_v_lbl)

        self.tts_engine_combo = QComboBox()
        self.tts_engine_combo.addItem("Piper Local Neural TTS (Fast Offline JARVIS Voice)", "piper")
        self.tts_engine_combo.addItem("Kokoro TTS (Local Neural / FastAPI)", "kokoro")
        self.tts_engine_combo.addItem("Fish Audio API (Cloud Custom/Clone Voice)", "fish")
        self.tts_engine_combo.addItem("Edge Neural TTS (Online Natural Voice)", "edge")
        self.tts_engine_combo.addItem("Offline Windows Voice (pyttsx3 / SAPI5)", "pyttsx3")
        te_idx = self.tts_engine_combo.findData(self._config.tts_engine)
        if te_idx >= 0:
            self.tts_engine_combo.setCurrentIndex(te_idx)
        form.addRow("Voice Engine:", self.tts_engine_combo)

        fish_row = QHBoxLayout()
        self.fish_key_edit = QLineEdit(getattr(self._config, "fish_audio_api_key", ""))
        self.fish_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.fish_key_edit.setPlaceholderText("Fish Audio API Key")
        self.fish_ref_edit = QLineEdit(getattr(self._config, "fish_audio_reference_id", ""))
        self.fish_ref_edit.setPlaceholderText("Reference / Voice ID (optional)")
        fish_row.addWidget(self.fish_key_edit, stretch=1)
        fish_row.addWidget(self.fish_ref_edit, stretch=1)
        form.addRow("Fish Audio API:", fish_row)

        kokoro_row = QHBoxLayout()
        self.kokoro_url_edit = QLineEdit(getattr(self._config, "kokoro_api_url", "http://localhost:8880/v1/audio/speech"))
        self.kokoro_url_edit.setPlaceholderText("http://localhost:8880/v1/audio/speech")
        self.kokoro_voice_combo = QComboBox()
        self.kokoro_voice_combo.setEditable(True)
        for kv in ("bm_george", "bm_lewis", "bf_emma", "af_heart", "af_bella", "am_adam", "am_michael", "zf_xiaobei", "zm_yunjian"):
            self.kokoro_voice_combo.addItem(kv, kv)
        self.kokoro_voice_combo.setCurrentText(getattr(self._config, "kokoro_voice", "bm_george"))
        kokoro_row.addWidget(self.kokoro_url_edit, stretch=2)
        kokoro_row.addWidget(self.kokoro_voice_combo, stretch=1)
        form.addRow("Kokoro TTS:", kokoro_row)

        piper_row = QHBoxLayout()
        self.piper_en_combo = QComboBox()
        for vid, lbl in PIPER_ENGLISH_VOICES:
            self.piper_en_combo.addItem(lbl, vid)
        pe_idx = self.piper_en_combo.findData(getattr(self._config, "piper_voice_en", "en_GB-alan-medium"))
        if pe_idx >= 0:
            self.piper_en_combo.setCurrentIndex(pe_idx)
        self.piper_zh_combo = QComboBox()
        for vid, lbl in PIPER_MANDARIN_VOICES:
            self.piper_zh_combo.addItem(lbl, vid)
        pz_idx = self.piper_zh_combo.findData(getattr(self._config, "piper_voice_zh", "zh_CN-huayan-medium"))
        if pz_idx >= 0:
            self.piper_zh_combo.setCurrentIndex(pz_idx)
        piper_row.addWidget(self.piper_en_combo, stretch=1)
        piper_row.addWidget(self.piper_zh_combo, stretch=1)
        form.addRow("Piper Voices:", piper_row)

        en_row = QHBoxLayout()
        self.jarvis_voice_combo = QComboBox()
        for voice_id, label in ENGLISH_NEURAL_VOICES:
            self.jarvis_voice_combo.addItem(label, voice_id)
        jv_idx = self.jarvis_voice_combo.findData(self._config.jarvis_voice)
        if jv_idx >= 0:
            self.jarvis_voice_combo.setCurrentIndex(jv_idx)
        test_en_btn = QPushButton("TEST")
        test_en_btn.setFixedWidth(64)
        test_en_btn.setToolTip("Preview English JARVIS voice")
        test_en_btn.clicked.connect(lambda: self._test_jarvis_voice("en"))
        en_row.addWidget(self.jarvis_voice_combo, stretch=1)
        en_row.addWidget(test_en_btn)
        form.addRow("Edge English:", en_row)

        hk_row = QHBoxLayout()
        self.jarvis_voice_hk_combo = QComboBox()
        for voice_id, label in CANTONESE_NEURAL_VOICES:
            self.jarvis_voice_hk_combo.addItem(label, voice_id)
        hk_idx = self.jarvis_voice_hk_combo.findData(self._config.jarvis_voice_zh_hk)
        if hk_idx >= 0:
            self.jarvis_voice_hk_combo.setCurrentIndex(hk_idx)
        test_hk_btn = QPushButton("TEST")
        test_hk_btn.setFixedWidth(64)
        test_hk_btn.setToolTip("Preview Cantonese (廣東話) voice")
        test_hk_btn.clicked.connect(lambda: self._test_jarvis_voice("yue"))
        hk_row.addWidget(self.jarvis_voice_hk_combo, stretch=1)
        hk_row.addWidget(test_hk_btn)
        form.addRow("Cantonese (廣東話):", hk_row)

        zh_row = QHBoxLayout()
        self.jarvis_voice_zh_combo = QComboBox()
        for voice_id, label in MANDARIN_NEURAL_VOICES:
            self.jarvis_voice_zh_combo.addItem(label, voice_id)
        zh_idx = self.jarvis_voice_zh_combo.findData(self._config.jarvis_voice_zh_cn)
        if zh_idx >= 0:
            self.jarvis_voice_zh_combo.setCurrentIndex(zh_idx)
        test_zh_btn = QPushButton("TEST")
        test_zh_btn.setFixedWidth(64)
        test_zh_btn.setToolTip("Preview Mandarin (普通話/國語) voice")
        test_zh_btn.clicked.connect(lambda: self._test_jarvis_voice("zh"))
        zh_row.addWidget(self.jarvis_voice_zh_combo, stretch=1)
        zh_row.addWidget(test_zh_btn)
        form.addRow("Mandarin (普通話):", zh_row)

        self.stt_engine_combo = QComboBox()
        self.stt_engine_combo.addItem("SenseVoice (sherpa-onnx — 粵語 / 普通話 / EN)", "sensevoice")
        self.stt_engine_combo.addItem("Google Speech (Online Cantonese / EN)", "google")
        self.stt_engine_combo.addItem("faster-whisper (Offline fallback)", "whisper")
        se_idx = self.stt_engine_combo.findData(getattr(self._config, "stt_engine", "sensevoice"))
        if se_idx >= 0:
            self.stt_engine_combo.setCurrentIndex(se_idx)
        form.addRow("Speech Engine (STT):", self.stt_engine_combo)

        stt_row = QHBoxLayout()
        self.whisper_model_combo = QComboBox()
        for mid, mlbl in WHISPER_MODELS:
            self.whisper_model_combo.addItem(mlbl, mid)
        wm_idx = self.whisper_model_combo.findData(getattr(self._config, "whisper_model", "base"))
        if wm_idx >= 0:
            self.whisper_model_combo.setCurrentIndex(wm_idx)
        self.voice_chat_lang_combo = QComboBox()
        for lang_code, lang_lbl in STT_LANGUAGES:
            self.voice_chat_lang_combo.addItem(lang_lbl, lang_code)
        sl_idx = self.voice_chat_lang_combo.findData(self._config.voice_chat_lang)
        if sl_idx >= 0:
            self.voice_chat_lang_combo.setCurrentIndex(sl_idx)
        self.voice_auto_lang_chk = QCheckBox("Auto EN/粵/普")
        self.voice_auto_lang_chk.setChecked(self._config.voice_auto_lang)
        stt_row.addWidget(self.whisper_model_combo)
        stt_row.addWidget(self.voice_chat_lang_combo, stretch=1)
        stt_row.addWidget(self.voice_auto_lang_chk)
        form.addRow("Mic (Whisper):", stt_row)

        self.speak_en_translate_chk = QCheckBox(
            "Translate & speak non-English replies in English (you can still speak Cantonese / any language)"
        )
        self.speak_en_translate_chk.setChecked(bool(getattr(self._config, "speak_english_translate", True)))
        form.addRow("", self.speak_en_translate_chk)

        tune_row = QHBoxLayout()
        self.temp_spin = QDoubleSpinBox()
        self.temp_spin.setRange(0.0, 2.0)
        self.temp_spin.setSingleStep(0.1)
        self.temp_spin.setValue(self._config.temperature)
        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(128, 8192)
        self.max_tokens_spin.setSingleStep(128)
        self.max_tokens_spin.setValue(self._config.max_tokens)
        tune_row.addWidget(QLabel("Temp:"))
        tune_row.addWidget(self.temp_spin)
        tune_row.addSpacing(14)
        tune_row.addWidget(QLabel("Max Tokens:"))
        tune_row.addWidget(self.max_tokens_spin)
        tune_row.addStretch()
        form.addRow("Classic Tuning:", tune_row)

        return tab

    def _build_personal_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        hint = QLabel(
            "Make J.A.R.V.I.S. your personal AI companion: tell it who you are and configure "
            "always-on background screen watching & floating Arc Reactor orb mode."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #77bed0; font-size: 11px;")
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(8)

        self.user_name_edit = QLineEdit(self._config.user_name)
        self.user_name_edit.setPlaceholderText("e.g. Tony / Alex (optional)")
        form.addRow("Your Name:", self.user_name_edit)

        self.lang_combo = QComboBox()
        for lang in (
            "Auto (match user)",
            "English",
            "Cantonese (廣東話)",
            "Mandarin (中文)",
        ):
            self.lang_combo.addItem(lang, lang)
        l_idx = self.lang_combo.findData(self._config.preferred_language)
        if l_idx >= 0:
            self.lang_combo.setCurrentIndex(l_idx)
        form.addRow("Language:", self.lang_combo)

        self.watch_mode_combo = QComboBox()
        self.watch_mode_combo.addItem("Smart Low-CPU (Recommended — window title only, captures when you ask)", "smart")
        self.watch_mode_combo.addItem("Periodic Background Capture (slower interval, no idle OCR)", "periodic")
        self.watch_mode_combo.addItem("Manual Only (only when you click SCAN SCREEN)", "off")
        wm_idx = self.watch_mode_combo.findData(self._config.screen_watch_mode)
        if wm_idx >= 0:
            self.watch_mode_combo.setCurrentIndex(wm_idx)
        form.addRow("Watch Mode:", self.watch_mode_combo)

        self.watch_interval_spin = QDoubleSpinBox()
        self.watch_interval_spin.setRange(4.0, 60.0)
        self.watch_interval_spin.setSingleStep(1.0)
        self.watch_interval_spin.setSuffix(" sec")
        self.watch_interval_spin.setValue(max(4.0, self._config.screen_watch_interval_sec))
        form.addRow("Periodic Interval:", self.watch_interval_spin)

        layout.addLayout(form)

        layout.addWidget(QLabel("About You (role, goals, habits — remembered every session):"))
        self.user_profile_edit = QPlainTextEdit(self._config.user_profile)
        self.user_profile_edit.setFixedHeight(70)
        self.user_profile_edit.setPlaceholderText(
            "e.g. I'm a developer/student in Hong Kong working on AI apps, usually coding in VS Code and browsing Chrome."
        )
        layout.addWidget(self.user_profile_edit)

        self.screen_watch_chk = QCheckBox(
            "Enable screen watching (low-CPU Smart mode by default)"
        )
        self.screen_watch_chk.setChecked(self._config.screen_watch_enabled)
        self.start_orb_chk = QCheckBox(
            "Start directly as small Floating Arc Reactor Orb (click orb or press Ctrl+Shift+J anytime)"
        )
        self.start_orb_chk.setChecked(self._config.start_as_floating_orb)
        self.tray_close_chk = QCheckBox(
            "Keep J.A.R.V.I.S. alive as Floating Orb + System Tray when closing window"
        )
        self.tray_close_chk.setChecked(self._config.keep_in_tray_on_close)

        from .windows_integration import is_startup_enabled

        self.launch_startup_chk = QCheckBox(
            "Open J.A.R.V.I.S. automatically when my PC turns on (Windows Startup)"
        )
        self.launch_startup_chk.setChecked(
            bool(self._config.launch_at_startup or is_startup_enabled())
        )

        for chk in (
            self.screen_watch_chk,
            self.start_orb_chk,
            self.tray_close_chk,
            self.launch_startup_chk,
        ):
            layout.addWidget(chk)

        # Taskbar pinning helper buttons
        pin_row = QHBoxLayout()
        pin_row.setSpacing(8)
        desktop_sc_btn = QPushButton("CREATE DESKTOP SHORTCUT")
        desktop_sc_btn.setToolTip("Creates a J.A.R.V.I.S. shortcut on your Desktop (right-click it -> Pin to taskbar)")
        desktop_sc_btn.clicked.connect(lambda: self._make_shortcut("desktop"))
        start_sc_btn = QPushButton("ADD TO START MENU (FOR PIN)")
        start_sc_btn.setToolTip("Adds J.A.R.V.I.S. to Start Menu so you can right-click -> Pin to taskbar")
        start_sc_btn.clicked.connect(lambda: self._make_shortcut("start_menu"))
        pin_row.addWidget(desktop_sc_btn)
        pin_row.addWidget(start_sc_btn)
        layout.addLayout(pin_row)

        pin_hint = QLabel(
            "Tip: Right-click J.A.R.V.I.S. on your taskbar (or the created shortcut) → 'Pin to taskbar'."
        )
        pin_hint.setStyleSheet("color: #6ab5c7; font-size: 10px;")
        pin_hint.setWordWrap(True)
        layout.addWidget(pin_hint)

        layout.addStretch()
        return tab

    def _build_permissions_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(9)

        hint = QLabel(
            "Control whether J.A.R.V.I.S. can move your cursor/keyboard and decide exactly which "
            "apps and websites it is allowed or blocked from opening."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #77bed0; font-size: 11px;")
        layout.addWidget(hint)

        self.agent_mode_chk = QCheckBox(
            "Enable AGENT MODE (autonomous observe → plan → act loop, looks at screen itself)"
        )
        self.agent_mode_chk.setChecked(self._config.agent_mode)
        self.full_pc_chk = QCheckBox(
            "Full PC Access (find, read, create, edit, move files anywhere — Delete ALWAYS asks!)"
        )
        self.full_pc_chk.setChecked(self._config.full_pc_access)
        self.allow_pc_chk = QCheckBox(
            "Allow J.A.R.V.I.S. / OpenClaw mode (let AI control File Explorer, apps & cursor)"
        )
        self.allow_pc_chk.setChecked(self._config.allow_pc_control)
        self.virtual_cursor_chk = QCheckBox(
            "Dedicated BLUE AI cursor only (uncheck to let AI REALLY move/click/type on your PC)"
        )
        self.virtual_cursor_chk.setChecked(self._config.virtual_cursor_only)
        self.confirm_pc_chk = QCheckBox(
            "Ask 'Should I do that, Sir?' before actions (uncheck for Always Permit; Delete & Send still locked!)"
        )
        self.confirm_pc_chk.setChecked(self._config.confirm_pc_actions)
        self.typing_pet_chk = QCheckBox(
            "Enable Desktop Typing Pet & Virtual Keyboard below Orb (animates & shows what you type)"
        )
        self.typing_pet_chk.setChecked(bool(getattr(self._config, "typing_pet_enabled", False)))
        layout.addWidget(self.agent_mode_chk)
        layout.addWidget(self.full_pc_chk)
        layout.addWidget(self.allow_pc_chk)
        layout.addWidget(self.virtual_cursor_chk)
        layout.addWidget(self.confirm_pc_chk)
        layout.addWidget(self.typing_pet_chk)

        # Security Password for blocking external sends to any human or bot
        pw_row = QHBoxLayout()
        pw_status = "Password SET ✓" if self._config.has_security_password() else "No password set (external send BLOCKED)"
        self.sec_pw_label = QLabel(f"Send-Protection Password: {pw_status}")
        self.sec_pw_label.setStyleSheet(
            "color: #00f5a0; font-weight: bold;" if self._config.has_security_password() else "color: #ffb800; font-weight: bold;"
        )
        set_pw_btn = QPushButton("SET / CHANGE PASSWORD")
        set_pw_btn.clicked.connect(self._set_security_password)
        pw_row.addWidget(self.sec_pw_label, stretch=1)
        pw_row.addWidget(set_pw_btn)
        layout.addLayout(pw_row)

        layout.addWidget(QLabel("Allowed Apps (comma-separated; leave empty to allow any non-blocked app):"))
        self.allowed_apps_edit = QPlainTextEdit(self._config.allowed_apps)
        self.allowed_apps_edit.setFixedHeight(44)
        layout.addWidget(self.allowed_apps_edit)

        layout.addWidget(QLabel("Blocked Apps (ALWAYS denied — e.g. cmd, powershell, regedit):"))
        self.blocked_apps_edit = QPlainTextEdit(self._config.blocked_apps)
        self.blocked_apps_edit.setFixedHeight(44)
        layout.addWidget(self.blocked_apps_edit)

        layout.addWidget(QLabel("Allowed Websites / Domains (optional — leave empty to allow any non-blocked site):"))
        self.allowed_domains_edit = QPlainTextEdit(self._config.allowed_domains)
        self.allowed_domains_edit.setFixedHeight(40)
        self.allowed_domains_edit.setPlaceholderText("e.g. youtube.com, github.com, google.com")
        layout.addWidget(self.allowed_domains_edit)

        layout.addWidget(QLabel("Blocked Websites / Domains (ALWAYS denied):"))
        self.blocked_domains_edit = QPlainTextEdit(self._config.blocked_domains)
        self.blocked_domains_edit.setFixedHeight(40)
        self.blocked_domains_edit.setPlaceholderText("e.g. paypal.com, bank.com")
        layout.addWidget(self.blocked_domains_edit)

        layout.addStretch()
        return tab

    def _set_security_password(self) -> None:
        pw1, ok1 = QInputDialog.getText(
            self,
            "Set Security Password",
            "Enter a Security Password required before J.A.R.V.I.S. can send any file or message to another human or bot:",
            QLineEdit.EchoMode.Password,
        )
        if not ok1:
            return
        if not pw1.strip():
            QMessageBox.warning(self, "Empty Password", "Password cannot be empty.")
            return
        pw2, ok2 = QInputDialog.getText(
            self,
            "Confirm Security Password",
            "Re-enter your Security Password to confirm:",
            QLineEdit.EchoMode.Password,
        )
        if not ok2 or pw1 != pw2:
            QMessageBox.warning(self, "Mismatch", "Passwords did not match. Password unchanged.")
            return
        self._config.set_security_password(pw1)
        self.sec_pw_label.setText("Send-Protection Password: Password SET ✓")
        self.sec_pw_label.setStyleSheet("color: #00f5a0; font-weight: bold;")
        QMessageBox.information(self, "Saved", "Security Password updated! Click SAVE CONFIG to keep it.")

    def _make_shortcut(self, location: str) -> None:
        from .windows_integration import create_app_shortcut

        ok, msg = create_app_shortcut(location=location, icon_path=self._icon_path)
        if ok:
            self.status_label.setStyleSheet("color: #00f5a0;")
            self.status_label.setText(f"✓ {msg} — Right-click it → 'Pin to taskbar'.")
        else:
            self.status_label.setStyleSheet("color: #ff6b6b;")
            self.status_label.setText(f"✗ {msg}")

    def _build_brain_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        hint = QLabel(
            "Point J.A.R.V.I.S. to your Second Brain directories (raw notes, context wiki, "
            "research, projects, and custom skill markdown files)."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #77bed0; font-size: 11px;")
        layout.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(8)
        self._dir_edits: dict[str, QLineEdit] = {}
        entries = [
            ("workspace_dir", "Main Workspace:"),
            ("brain_raw_dir", "Raw / Inbox:"),
            ("brain_wiki_dir", "Context / Wiki:"),
            ("brain_research_dir", "Research:"),
            ("brain_projects_dir", "Projects:"),
            ("brain_skills_dir", "Skills / Agents:"),
        ]
        for attr, label in entries:
            row = QHBoxLayout()
            edit = QLineEdit(getattr(self._config, attr, ""))
            edit.setPlaceholderText("Not selected")
            browse = QPushButton("BROWSE")
            browse.setFixedWidth(82)
            browse.clicked.connect(lambda _c=False, e=edit: self._pick_dir(e))
            row.addWidget(edit)
            row.addWidget(browse)
            form.addRow(label, row)
            self._dir_edits[attr] = edit

        layout.addLayout(form)

        self.memory_chk = QCheckBox(
            "Auto-load persistent memory (MEMORY.md inside Wiki folder, or ~/.jarvis_ai/MEMORY.md)"
        )
        self.memory_chk.setChecked(self._config.memory_enabled)
        layout.addWidget(self.memory_chk)
        layout.addStretch()
        return tab

    def _build_safety_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(9)

        self.hide_capture_chk = QCheckBox("Hide J.A.R.V.I.S. window momentarily while scanning screen")
        self.hide_capture_chk.setChecked(self._config.hide_on_capture)
        self.on_top_chk = QCheckBox("Keep window always on top")
        self.on_top_chk.setChecked(self._config.always_on_top)
        self.voice_chk = QCheckBox("Speak J.A.R.V.I.S. replies aloud (Piper TTS / Edge / SAPI5)")
        self.voice_chk.setChecked(self._config.voice_enabled)
        self.confirm_write_chk = QCheckBox("Ask confirmation before creating/overwriting files")
        self.confirm_write_chk.setChecked(self._config.confirm_file_writes)
        self.confirm_del_chk = QCheckBox("Ask confirmation before deleting files (recommended)")
        self.confirm_del_chk.setChecked(self._config.confirm_file_deletes)

        for chk in (
            self.hide_capture_chk,
            self.on_top_chk,
            self.voice_chk,
            self.confirm_write_chk,
            self.confirm_del_chk,
        ):
            layout.addWidget(chk)

        prompt_header = QHBoxLayout()
        prompt_header.addWidget(QLabel("System Persona:"))
        reset_btn = QPushButton("RESET")
        reset_btn.setFixedWidth(72)
        reset_btn.clicked.connect(lambda: self.prompt_edit.setPlainText(DEFAULT_SYSTEM_PROMPT))
        prompt_header.addStretch()
        prompt_header.addWidget(reset_btn)
        layout.addLayout(prompt_header)

        self.prompt_edit = QPlainTextEdit(self._config.system_prompt)
        self.prompt_edit.setFixedHeight(110)
        layout.addWidget(self.prompt_edit)
        layout.addStretch()
        return tab

    def _pick_dir(self, target_edit: QLineEdit) -> None:
        start = target_edit.text().strip() or os.path.expanduser("~")
        folder = QFileDialog.getExistingDirectory(self, "Select Folder", start)
        if folder:
            target_edit.setText(os.path.abspath(folder))

    def _on_provider_changed(self) -> None:
        key = self.provider_combo.currentData()
        preset = PROVIDER_PRESETS.get(key)
        if preset:
            self.base_url_edit.setText(preset["base_url"])
            self.model_edit.setText(preset["model"])

    def _toggle_key_visibility(self) -> None:
        if self.api_key_edit.echoMode() == QLineEdit.EchoMode.Password:
            self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Normal)
            self.toggle_key_btn.setText("HIDE")
        else:
            self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
            self.toggle_key_btn.setText("SHOW")

    def _collect_config(self) -> JarvisConfig:
        self._config.mode = str(self.mode_combo.currentData())
        self._config.provider = str(self.provider_combo.currentData())
        self._config.api_key = self.api_key_edit.text().strip()
        self._config.base_url = self.base_url_edit.text().strip()
        self._config.model = self.model_edit.text().strip()
        self._config.vision_mode = str(self.vision_mode_combo.currentData())
        self._config.auto_start_ollama = self.auto_start_ollama_chk.isChecked()
        self._config.tts_engine = str(self.tts_engine_combo.currentData())
        self._config.fish_audio_api_key = self.fish_key_edit.text().strip()
        self._config.fish_audio_reference_id = self.fish_ref_edit.text().strip()
        self._config.kokoro_api_url = self.kokoro_url_edit.text().strip() or "http://localhost:8880/v1/audio/speech"
        self._config.kokoro_voice = self.kokoro_voice_combo.currentText().strip() or "bm_george"
        self._config.preferred_browser = str(self.browser_combo.currentData() or "default")
        self._config.piper_voice_en = str(self.piper_en_combo.currentData())
        self._config.piper_voice_zh = str(self.piper_zh_combo.currentData())
        self._config.whisper_model = str(self.whisper_model_combo.currentData())
        self._config.stt_engine = str(self.stt_engine_combo.currentData() or "sensevoice")
        self._config.jarvis_voice = str(self.jarvis_voice_combo.currentData())
        self._config.jarvis_voice_zh_hk = str(self.jarvis_voice_hk_combo.currentData())
        self._config.jarvis_voice_zh_cn = str(self.jarvis_voice_zh_combo.currentData())
        self._config.voice_auto_lang = self.voice_auto_lang_chk.isChecked()
        self._config.speak_english_translate = self.speak_en_translate_chk.isChecked()
        self._config.voice_chat_lang = str(self.voice_chat_lang_combo.currentData())
        self._config.temperature = float(self.temp_spin.value())
        self._config.max_tokens = int(self.max_tokens_spin.value())
        for attr, edit in self._dir_edits.items():
            setattr(self._config, attr, edit.text().strip())
        self._config.memory_enabled = self.memory_chk.isChecked()
        self._config.user_name = self.user_name_edit.text().strip()
        self._config.preferred_language = str(self.lang_combo.currentData())
        self._config.user_profile = self.user_profile_edit.toPlainText().strip()
        self._config.screen_watch_enabled = self.screen_watch_chk.isChecked()
        self._config.screen_watch_mode = str(self.watch_mode_combo.currentData())
        self._config.screen_watch_interval_sec = float(self.watch_interval_spin.value())
        self._config.start_as_floating_orb = self.start_orb_chk.isChecked()
        self._config.keep_in_tray_on_close = self.tray_close_chk.isChecked()
        self._config.launch_at_startup = self.launch_startup_chk.isChecked()
        self._config.agent_mode = self.agent_mode_chk.isChecked()
        self._config.full_pc_access = self.full_pc_chk.isChecked()
        self._config.allow_pc_control = self.allow_pc_chk.isChecked()
        self._config.virtual_cursor_only = self.virtual_cursor_chk.isChecked()
        self._config.confirm_pc_actions = self.confirm_pc_chk.isChecked()
        self._config.typing_pet_enabled = self.typing_pet_chk.isChecked()
        self._config.allowed_apps = self.allowed_apps_edit.toPlainText().strip()
        self._config.blocked_apps = self.blocked_apps_edit.toPlainText().strip()
        self._config.allowed_domains = self.allowed_domains_edit.toPlainText().strip()
        self._config.blocked_domains = self.blocked_domains_edit.toPlainText().strip()
        self._config.hide_on_capture = self.hide_capture_chk.isChecked()
        self._config.always_on_top = self.on_top_chk.isChecked()
        self._config.voice_enabled = self.voice_chk.isChecked()
        self._config.confirm_file_writes = self.confirm_write_chk.isChecked()
        self._config.confirm_file_deletes = self.confirm_del_chk.isChecked()
        self._config.system_prompt = self.prompt_edit.toPlainText().strip() or DEFAULT_SYSTEM_PROMPT
        return self._config

    def _fetch_models(self) -> None:
        cfg = self._collect_config()
        self.detect_models_btn.setEnabled(False)
        self.status_label.setStyleSheet("color: #ffb800;")
        self.status_label.setText(f"Detecting models at {cfg.base_url} ...")

        def _worker() -> None:
            try:
                models = JarvisAIClient(cfg).list_available_models()
                self.models_fetched.emit(True, models)
            except Exception as exc:
                self.models_fetched.emit(False, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_models_fetched(self, ok: bool, payload: object) -> None:
        self.detect_models_btn.setEnabled(True)
        if not ok:
            self.status_label.setStyleSheet("color: #ff6b6b;")
            self.status_label.setText(f"✗ Could not fetch models: {payload}")
            return
        models = list(payload) if isinstance(payload, list) else []
        if not models:
            self.status_label.setStyleSheet("color: #ffb800;")
            self.status_label.setText("No models found. Make sure Ollama / LM Studio is running and has a model loaded.")
            return
        self.status_label.setStyleSheet("color: #00f5a0;")
        self.status_label.setText(f"✓ Found {len(models)} model(s).")
        choice, accepted = QInputDialog.getItem(
            self,
            "Select Detected Model",
            "Available models:",
            models,
            0,
            False,
        )
        if accepted and choice:
            self.model_edit.setText(choice)

    def _test_jarvis_voice(self, lang: str = "en") -> None:
        cfg = self._collect_config()
        if lang == "yue":
            sample = "你好，我係 J.A.R.V.I.S.，所有系統已經準備好，隨時可以幫你。"
            voice = cfg.jarvis_voice_zh_hk
        elif lang == "zh":
            sample = "你好，我是贾维斯，所有系统已准备就绪，随时为您服务。"
            voice = cfg.jarvis_voice_zh_cn
        else:
            sample = "All systems online, Sir. Ready when you are."
            voice = cfg.jarvis_voice
        self.status_label.setStyleSheet("color: #00f5a0;")
        self.status_label.setText(f"Playing sample with {voice} ({cfg.tts_engine})...")
        if getattr(self, "_preview_voice", None) is None:
            self._preview_voice = VoiceEngine()
        self._preview_voice.speak_async(
            sample,
            voice_name=voice,
            engine=cfg.tts_engine,
            auto_lang=False,
            piper_voice_en=cfg.piper_voice_en,
            piper_voice_zh=cfg.piper_voice_zh,
            config=cfg,
        )

    def _test_uplink(self) -> None:
        cfg = self._collect_config()
        self.test_btn.setEnabled(False)
        self.status_label.setStyleSheet("color: #ffb800;")
        self.status_label.setText("Testing neural uplink...")

        def _worker() -> None:
            try:
                client = JarvisAIClient(cfg)
                msg = client.test_connection()
                self.test_finished.emit(True, msg)
            except Exception as exc:
                self.test_finished.emit(False, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_test_result(self, ok: bool, message: str) -> None:
        self.test_btn.setEnabled(True)
        if ok:
            self.status_label.setStyleSheet("color: #00f5a0;")
            self.status_label.setText(f"✓ {message}")
        else:
            self.status_label.setStyleSheet("color: #ff6b6b;")
            self.status_label.setText(f"✗ {message}")

    def _build_theme_tab(self) -> QWidget:
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog

        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(12)

        intro = QLabel(
            "Customize K.A.U.L. UI gradient colors.\n"
            "Normal Mode defaults to Light Blue → Deep Blue. Agent Mode defaults to Light Red → Deep Red."
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        self._theme_preview_normal = QLabel("  NORMAL MODE GRADIENT PREVIEW")
        self._theme_preview_normal.setFixedHeight(34)
        self._theme_preview_agent = QLabel("  AGENT MODE GRADIENT PREVIEW")
        self._theme_preview_agent.setFixedHeight(34)

        def _refresh_previews() -> None:
            ns = getattr(self._config, "normal_theme_start", "#38bdf8")
            ne = getattr(self._config, "normal_theme_end", "#0d47a1")
            as_ = getattr(self._config, "agent_theme_start", "#ff6b6b")
            ae = getattr(self._config, "agent_theme_end", "#8e0000")
            self._theme_preview_normal.setStyleSheet(
                f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {ns}, stop:1 {ne}); "
                "color: #ffffff; font-weight: bold; border-radius: 12px; padding-left: 10px;"
            )
            self._theme_preview_agent.setStyleSheet(
                f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {as_}, stop:1 {ae}); "
                "color: #ffffff; font-weight: bold; border-radius: 12px; padding-left: 10px;"
            )

        def _pick(attr: str, btn: QPushButton) -> None:
            cur = QColor(getattr(self._config, attr, "#38bdf8"))
            chosen = QColorDialog.getColor(cur, self, "Choose Theme Color")
            if chosen.isValid():
                hx = chosen.name()
                setattr(self._config, attr, hx)
                btn.setText(hx.upper())
                _refresh_previews()

        for title, attr_s, attr_e, preview in (
            ("Normal Mode Gradient", "normal_theme_start", "normal_theme_end", self._theme_preview_normal),
            ("Agent Mode Gradient", "agent_theme_start", "agent_theme_end", self._theme_preview_agent),
        ):
            grp = QLabel(title)
            grp.setStyleSheet("font-weight: bold; color: #ffffff; font-size: 13px;")
            lay.addWidget(grp)
            lay.addWidget(preview)
            row = QHBoxLayout()
            for lbl_txt, attr in (("Start Color:", attr_s), ("End Color:", attr_e)):
                row.addWidget(QLabel(lbl_txt))
                b = QPushButton(getattr(self._config, attr, "#38bdf8").upper())
                b.clicked.connect(lambda _=False, a=attr, btn=b: _pick(a, btn))
                row.addWidget(b)
            row.addStretch(1)
            lay.addLayout(row)

        preset_lbl = QLabel("One-Click Background & Color Presets")
        preset_lbl.setStyleSheet("font-weight: bold; color: #ffffff; font-size: 13px;")
        lay.addWidget(preset_lbl)

        preset_row = QHBoxLayout()
        default_btn = QPushButton("Default Blue / Red")
        slate_btn = QPushButton("K-Blade Slate (Icon Theme)")
        slate_btn.setStyleSheet(
            "QPushButton { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #68757e, stop:1 #1d2a3b); "
            "color: #ffffff; border: 1px solid rgba(255,255,255,0.28); border-radius: 12px; padding: 7px 14px; font-weight: bold; }"
            "QPushButton:hover { border-color: #ffffff; }"
        )

        def _apply_default() -> None:
            self._config.normal_theme_start = "#38bdf8"
            self._config.normal_theme_end = "#0d47a1"
            self._config.agent_theme_start = "#ff6b6b"
            self._config.agent_theme_end = "#8e0000"
            _refresh_previews()

        def _apply_slate() -> None:
            self._config.normal_theme_start = "#68757e"
            self._config.normal_theme_end = "#1d2a3b"
            self._config.agent_theme_start = "#b85d6f"
            self._config.agent_theme_end = "#3d1722"
            _refresh_previews()

        default_btn.clicked.connect(_apply_default)
        slate_btn.clicked.connect(_apply_slate)
        preset_row.addWidget(default_btn)
        preset_row.addWidget(slate_btn)
        preset_row.addStretch(1)
        lay.addLayout(preset_row)

        fps_lbl = QLabel("Animation Refresh Rate (FPS / Hz)")
        fps_lbl.setStyleSheet("font-weight: bold; color: #ffffff; font-size: 13px;")
        lay.addWidget(fps_lbl)

        fps_row = QHBoxLayout()
        fps_combo = QComboBox()
        for val, text in (
            (30, "30 FPS (Battery Saver)"),
            (60, "60 FPS (Smooth Default)"),
            (90, "90 Hz (Ultra Smooth)"),
            (120, "120 Hz (High Refresh)"),
            (165, "165 Hz (Max Refresh)"),
        ):
            fps_combo.addItem(text, val)
        cur_fps = int(getattr(self._config, "animation_fps", 60) or 60)
        idx = fps_combo.findData(cur_fps)
        fps_combo.setCurrentIndex(idx if idx >= 0 else 1)

        def _on_fps_changed(i: int) -> None:
            v = fps_combo.itemData(i)
            if v is not None:
                self._config.animation_fps = int(v)

        fps_combo.currentIndexChanged.connect(_on_fps_changed)
        fps_row.addWidget(fps_combo)
        fps_row.addStretch(1)
        lay.addLayout(fps_row)

        rift_chk = QCheckBox("Enable pixel space-rift animation when opening windows (button -> rift -> trace)")
        rift_chk.setChecked(bool(getattr(self._config, "window_rift_anim_enabled", True)))
        rift_chk.setStyleSheet("color: #dbeeff; font-size: 12px; margin-top: 6px;")

        def _on_rift_toggled(checked: bool) -> None:
            self._config.window_rift_anim_enabled = bool(checked)

        rift_chk.toggled.connect(_on_rift_toggled)
        lay.addWidget(rift_chk)

        # Custom Coding Apps for Code Mode Launcher
        ca_lbl = QLabel("Code Mode — Custom Coding Apps (added alongside VS Code & Arduino IDE)")
        ca_lbl.setStyleSheet("font-weight: bold; color: #7ee8ff; font-size: 12px; margin-top: 8px;")
        lay.addWidget(ca_lbl)

        ca_list = QLabel()
        ca_list.setWordWrap(True)
        ca_list.setStyleSheet("color: #cfe8ff; font-size: 11px;")

        def _refresh_ca_list() -> None:
            apps = list(getattr(self._config, "coding_apps", []) or [])
            if not apps:
                ca_list.setText("No custom apps added yet (VS Code & Arduino IDE are built-in).")
            else:
                ca_list.setText("\n".join(f"• {a.get('name', '?')}  —  {a.get('path', '')}" for a in apps))

        ca_row = QHBoxLayout()
        ca_add_btn = QPushButton("+ Add Coding App (.exe)")
        ca_clr_btn = QPushButton("Clear Custom")

        def _add_coding_app() -> None:
            from PySide6.QtWidgets import QFileDialog
            from pathlib import Path as _P

            fp, _ = QFileDialog.getOpenFileName(
                self, "Select Coding App Executable", "", "Programs (*.exe *.cmd *.bat);;All Files (*)"
            )
            if not fp:
                return
            name = _P(fp).stem
            apps = list(getattr(self._config, "coding_apps", []) or [])
            apps.append({"name": name, "path": fp})
            self._config.coding_apps = apps
            _refresh_ca_list()

        def _clear_coding_apps() -> None:
            self._config.coding_apps = []
            _refresh_ca_list()

        ca_add_btn.clicked.connect(_add_coding_app)
        ca_clr_btn.clicked.connect(_clear_coding_apps)
        ca_row.addWidget(ca_add_btn)
        ca_row.addWidget(ca_clr_btn)
        ca_row.addStretch(1)
        lay.addLayout(ca_row)
        lay.addWidget(ca_list)
        _refresh_ca_list()

        lay.addStretch(1)
        _refresh_previews()
        return w

    def _save_and_accept(self) -> None:
        cfg = self._collect_config()
        if not cfg.base_url:
            QMessageBox.warning(self, "Missing Base URL", "Please enter a valid API Base URL.")
            return
        if not cfg.model:
            QMessageBox.warning(self, "Missing Model", "Please enter a model name.")
            return
        self.accept()

    def result_config(self) -> JarvisConfig:
        return self._config
