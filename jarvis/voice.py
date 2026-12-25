"""Voice (Free Neural JARVIS TTS, Offline SAPI5 fallback, Interrupt & STT) helpers.

Works with ANY AI provider (Ollama, LM Studio, DeepSeek, OpenAI, Claude) — no Gemini Live required!
Uses Microsoft Edge Neural TTS (`edge-tts`) with native Windows MCI playback for crisp,
natural JARVIS voices and instant mid-sentence interruption.
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
import tempfile
import threading
import time
from typing import Callable, List, Optional, Tuple

JARVIS_NEURAL_VOICES: List[Tuple[str, str]] = [
    ("en-GB-RyanNeural", "Ryan (British — Best JARVIS)"),
    ("en-GB-ThomasNeural", "Thomas (British — Calm Butler)"),
    ("en-US-AndrewNeural", "Andrew (US — Smooth Male)"),
    ("en-US-GuyNeural", "Guy (US — Clear Male)"),
    ("zh-HK-WanLungNeural", "WanLung (Cantonese 廣東話 男聲)"),
    ("zh-CN-YunxiNeural", "Yunxi (Mandarin 中文 男聲)"),
]

STT_LANGUAGES: List[Tuple[str, str]] = [
    ("en-US", "English (en-US)"),
    ("yue-Hant-HK", "Cantonese (廣東話)"),
    ("zh-TW", "Mandarin Traditional (繁體中文)"),
    ("zh-CN", "Mandarin Simplified (简体中文)"),
]


def strip_markdown_for_speech(text: str) -> str:
    """Remove code blocks and markdown markers before sending text to TTS."""
    s = re.sub(r"```.*?```", " Code block omitted. ", text, flags=re.S)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"[#*_>~]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:900]


def contains_cjk(text: str) -> bool:
    """Return True if text contains significant Chinese characters."""
    if not text:
        return False
    cjk_count = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    return cjk_count >= 2


def choose_neural_voice(text: str, default_voice: str = "en-GB-RyanNeural", auto_lang: bool = True) -> str:
    """Pick the best neural voice automatically (switches to Cantonese/Mandarin for Chinese replies)."""
    chosen = (default_voice or "en-GB-RyanNeural").strip()
    if auto_lang and contains_cjk(text) and not chosen.startswith("zh-"):
        return "zh-HK-WanLungNeural"
    if auto_lang and not contains_cjk(text) and chosen.startswith("zh-"):
        return "en-GB-RyanNeural"
    return chosen


def _mci_send(cmd: str) -> int:
    """Send a command string to Windows Multimedia Control Interface (built into Windows)."""
    import ctypes

    return int(ctypes.windll.winmm.mciSendStringW(cmd, None, 0, None))  # type: ignore[attr-defined]


class VoiceEngine:
    """Interruptible Neural TTS (edge-tts) with offline pyttsx3 fallback."""

    _MCI_ALIAS = "jarvis_tts_audio"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._speaking = False
        self._edge_available: Optional[bool] = None
        self._pyttsx3_available: Optional[bool] = None

    def is_edge_available(self) -> bool:
        if self._edge_available is None:
            try:
                import edge_tts  # noqa: F401

                self._edge_available = True
            except Exception:
                self._edge_available = False
        return bool(self._edge_available)

    def is_available(self) -> bool:
        if self.is_edge_available():
            return True
        if self._pyttsx3_available is None:
            try:
                import pyttsx3  # noqa: F401

                self._pyttsx3_available = True
            except Exception:
                self._pyttsx3_available = False
        return bool(self._pyttsx3_available)

    def is_speaking(self) -> bool:
        return self._speaking

    def stop(self) -> None:
        """Immediately stop any active JARVIS speech playback (barge-in interrupt)."""
        self._stop_event.set()
        self._speaking = False
        if sys.platform.startswith("win"):
            try:
                _mci_send(f"stop {self._MCI_ALIAS}")
                _mci_send(f"close {self._MCI_ALIAS}")
            except Exception:
                pass

    def speak_async(
        self,
        text: str,
        voice_name: str = "en-GB-RyanNeural",
        engine: str = "edge",
        auto_lang: bool = True,
        on_done: Optional[Callable[[], None]] = None,
    ) -> None:
        clean = strip_markdown_for_speech(text)
        if not clean:
            if on_done:
                on_done()
            return

        # Stop any previous speech cleanly before starting the new utterance
        self.stop()
        self._stop_event.clear()

        def _worker() -> None:
            with self._lock:
                if self._stop_event.is_set():
                    return
                self._speaking = True
                try:
                    use_edge = (engine or "edge").lower() == "edge" and self.is_edge_available()
                    if use_edge:
                        selected = choose_neural_voice(clean, voice_name, auto_lang=auto_lang)
                        ok = self._speak_edge_neural(clean, selected)
                        if not ok and not self._stop_event.is_set():
                            self._speak_pyttsx3(clean)
                    else:
                        self._speak_pyttsx3(clean)
                except Exception:
                    pass
                finally:
                    self._speaking = False
                    if on_done:
                        try:
                            on_done()
                        except Exception:
                            pass

        threading.Thread(target=_worker, name="JarvisVoiceTTS", daemon=True).start()

    def _speak_edge_neural(self, text: str, voice_name: str) -> bool:
        import edge_tts  # type: ignore

        tmp_path = ""
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="jarvis_tts_", suffix=".mp3")
            os.close(fd)

            async def _synth() -> None:
                communicate = edge_tts.Communicate(text=text, voice=voice_name, rate="+4%")
                await communicate.save(tmp_path)

            asyncio.run(_synth())
            if self._stop_event.is_set() or not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
                return False

            if sys.platform.startswith("win"):
                _mci_send(f"close {self._MCI_ALIAS}")
                if _mci_send(f'open "{tmp_path}" type mpegvideo alias {self._MCI_ALIAS}') != 0:
                    return False
                _mci_send(f"play {self._MCI_ALIAS}")
                # Wait in short slices so stop() cuts audio instantaneously
                import ctypes

                status_buf = ctypes.create_unicode_buffer(64)
                deadline = time.time() + 120.0
                while time.time() < deadline and not self._stop_event.is_set():
                    ctypes.windll.winmm.mciSendStringW(  # type: ignore[attr-defined]
                        f"status {self._MCI_ALIAS} mode", status_buf, 64, None
                    )
                    mode = status_buf.value.strip().lower()
                    if mode in ("stopped", ""):
                        break
                    time.sleep(0.08)
                _mci_send(f"close {self._MCI_ALIAS}")
                return True
            return False
        except Exception:
            return False
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _speak_pyttsx3(self, text: str) -> None:
        if self._stop_event.is_set():
            return
        try:
            import pyttsx3  # type: ignore

            engine = pyttsx3.init()
            engine.setProperty("rate", 178)
            for voice in engine.getProperty("voices") or []:
                name = (voice.name or "").lower()
                if any(k in name for k in ("george", "daniel", "david", "james", "en-gb")):
                    engine.setProperty("voice", voice.id)
                    break
            engine.say(text)
            engine.runAndWait()
        except Exception:
            pass


def listen_once(
    timeout: int = 6,
    phrase_time_limit: int = 14,
    language: str = "en-US",
) -> str:
    """Capture a single spoken command via SpeechRecognition (optional dependency)."""
    try:
        import speech_recognition as sr  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Voice input requires SpeechRecognition and PyAudio. "
            "Install them with: pip install SpeechRecognition PyAudio"
        ) from exc

    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.35)
        audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
    return recognizer.recognize_google(audio, language=language or "en-US")
