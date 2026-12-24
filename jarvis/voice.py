"""Optional offline voice (TTS & STT) helpers for J.A.R.V.I.S."""

from __future__ import annotations

import re
import threading


def strip_markdown_for_speech(text: str) -> str:
    """Remove code blocks and markdown markers before sending text to TTS."""
    s = re.sub(r"```.*?```", " Code block omitted. ", text, flags=re.S)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"[#*_>~]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:700]


class VoiceEngine:
    """Background text-to-speech using pyttsx3 (Windows SAPI5 / offline)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._available = None

    def is_available(self) -> bool:
        if self._available is None:
            try:
                import pyttsx3  # noqa: F401

                self._available = True
            except Exception:
                self._available = False
        return bool(self._available)

    def speak_async(self, text: str) -> None:
        clean = strip_markdown_for_speech(text)
        if not clean or not self.is_available():
            return

        def _worker() -> None:
            if not self._lock.acquire(blocking=False):
                return
            try:
                import pyttsx3  # type: ignore

                engine = pyttsx3.init()
                engine.setProperty("rate", 178)
                # Prefer a crisp English voice if available
                for voice in engine.getProperty("voices") or []:
                    name = (voice.name or "").lower()
                    if any(k in name for k in ("george", "daniel", "david", "james", "en-gb")):
                        engine.setProperty("voice", voice.id)
                        break
                engine.say(clean)
                engine.runAndWait()
            except Exception:
                pass
            finally:
                self._lock.release()

        threading.Thread(target=_worker, daemon=True).start()


def listen_once(timeout: int = 6, phrase_time_limit: int = 12) -> str:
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
        recognizer.adjust_for_ambient_noise(source, duration=0.4)
        audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
    return recognizer.recognize_google(audio)
