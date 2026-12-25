"""Voice (Free Neural JARVIS TTS for English, Cantonese & Mandarin, Interrupt & STT).

Works with ANY AI provider (Ollama, LM Studio, DeepSeek, OpenAI, Claude) — no Gemini Live required!
Uses Microsoft Edge Neural TTS (`edge-tts`) with native Windows MCI playback for crisp,
natural voices across English, Cantonese (廣東話), and Mandarin (普通話/國語), plus instant
mid-sentence interruption.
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

ENGLISH_NEURAL_VOICES: List[Tuple[str, str]] = [
    ("en-GB-RyanNeural", "Ryan (British — Best JARVIS)"),
    ("en-GB-ThomasNeural", "Thomas (British — Calm Butler)"),
    ("en-US-AndrewNeural", "Andrew (US — Smooth Male)"),
    ("en-US-GuyNeural", "Guy (US — Clear Male)"),
]

CANTONESE_NEURAL_VOICES: List[Tuple[str, str]] = [
    ("zh-HK-WanLungNeural", "WanLung (廣東話 男聲 — HK)"),
    ("zh-HK-HiuMaanNeural", "HiuMaan (廣東話 女聲 — HK)"),
]

MANDARIN_NEURAL_VOICES: List[Tuple[str, str]] = [
    ("zh-CN-YunxiNeural", "Yunxi (普通話 男聲 — CN)"),
    ("zh-CN-YunjianNeural", "Yunjian (普通話 穩重男聲 — CN)"),
    ("zh-TW-YunJheNeural", "YunJhe (國語 男聲 — TW)"),
    ("zh-CN-XiaoxiaoNeural", "Xiaoxiao (普通話 女聲 — CN)"),
]

JARVIS_NEURAL_VOICES: List[Tuple[str, str]] = (
    ENGLISH_NEURAL_VOICES + CANTONESE_NEURAL_VOICES + MANDARIN_NEURAL_VOICES
)

STT_LANGUAGES: List[Tuple[str, str]] = [
    ("en-US", "English (en-US)"),
    ("yue-Hant-HK", "Cantonese (廣東話 / HK)"),
    ("zh-TW", "Mandarin Traditional (繁體中文 / TW)"),
    ("zh-CN", "Mandarin Simplified (简体中文 / CN)"),
]

# Strong Cantonese-only markers (rare or absent in standard Mandarin)
_CANTONESE_CHARS = set("係唔嘅啲咗佢喺咁冇嚟睇搵哋畀嗰嘢喇囉啫喎㗎咩")
_CANTONESE_WORDS = ("點解", "而家", "呢個", "嗰個", "冇問題", "唔該", "得唔得", "好似", "佢哋", "我哋", "你哋", "係咪")

# Common Simplified-only characters to distinguish Mandarin (Simplified) from Traditional/Cantonese
_SIMPLIFIED_CHARS = set("这来个们为国说时要就会可对你生能而子那得于着下自之年过发后作里用道行所然家种事成方多经么去法学如都同现当没动面起看定天分还进好小部其些主样理心她本前开但因只从想实日军者意无力它与长把机十民第公此已工使情明性知全三又关点正业外将两高间由问很最重并物手应战向头文体政美相见被利什二等产或新己制身果加西斯月话合回特代内信表化老给世位次度门任常先海通教儿原东声提立及比员解水名真论处走义各入几口认条平系气题活尔更别打女变四神总何电数安少报才结反受目太量再感建务做接必场件计管期市直德资命山金指克许统区保至队形社便空决治展马科司五基眼书非则听白却界达光放强即像难且权思王象完设式色路记南品住告类求据程北边死张该交规万取拉格望觉术领共确传师观清今切院让识带场")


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


def detect_speech_language(text: str, preferred_chinese: str = "yue") -> str:
    """Detect whether a text snippet is 'en', 'yue' (Cantonese), or 'zh' (Mandarin).

    preferred_chinese: fallback when Chinese characters are neutral Traditional ("yue" or "zh").
    """
    if not text or not contains_cjk(text):
        return "en"
    if any(w in text for w in _CANTONESE_WORDS) or any(ch in _CANTONESE_CHARS for ch in text):
        return "yue"
    # If text contains Simplified-only chars, classify as Mandarin
    simp_hits = sum(1 for ch in text if ch in _SIMPLIFIED_CHARS)
    if simp_hits >= 1:
        return "zh"
    return "zh" if preferred_chinese == "zh" else "yue"


def choose_neural_voice(
    text: str,
    default_voice: str = "en-GB-RyanNeural",
    auto_lang: bool = True,
    cantonese_voice: str = "zh-HK-WanLungNeural",
    mandarin_voice: str = "zh-CN-YunxiNeural",
    preferred_chinese: str = "yue",
) -> str:
    """Pick the best neural voice for English, Cantonese, or Mandarin."""
    chosen = (default_voice or "en-GB-RyanNeural").strip()
    if not auto_lang:
        return chosen

    has_cn = contains_cjk(text)
    if not has_cn:
        # English text: if user's default voice is Chinese, switch to British JARVIS English
        return "en-GB-RyanNeural" if chosen.startswith("zh-") else chosen

    lang = detect_speech_language(text, preferred_chinese=preferred_chinese)
    if lang == "yue":
        return cantonese_voice or "zh-HK-WanLungNeural"
    if lang == "zh":
        return mandarin_voice or "zh-CN-YunxiNeural"
    return chosen


def split_speech_segments(
    text: str,
    english_voice: str = "en-GB-RyanNeural",
    cantonese_voice: str = "zh-HK-WanLungNeural",
    mandarin_voice: str = "zh-CN-YunxiNeural",
    auto_lang: bool = True,
    preferred_chinese: str = "yue",
) -> List[Tuple[str, str]]:
    """Split mixed English/Chinese text into (voice_name, text_segment) tuples.

    If auto_lang is False or the whole message is one language, returns a single segment.
    """
    clean = (text or "").strip()
    if not clean:
        return []
    if not auto_lang:
        return [(english_voice or "en-GB-RyanNeural", clean)]

    # Split at sentence boundaries while keeping punctuation
    parts = [p.strip() for p in re.split(r"(?<=[。！？；\.\!\?\n])\s*", clean) if p.strip()]
    if not parts:
        return []

    merged: List[Tuple[str, str]] = []
    for part in parts:
        voice = choose_neural_voice(
            part,
            default_voice=english_voice,
            auto_lang=True,
            cantonese_voice=cantonese_voice,
            mandarin_voice=mandarin_voice,
            preferred_chinese=preferred_chinese,
        )
        if merged and merged[-1][0] == voice:
            merged[-1] = (voice, f"{merged[-1][1]} {part}")
        else:
            merged.append((voice, part))
    return merged


def _mci_send(cmd: str) -> int:
    """Send a command string to Windows Multimedia Control Interface (built into Windows)."""
    import ctypes

    return int(ctypes.windll.winmm.mciSendStringW(cmd, None, 0, None))  # type: ignore[attr-defined]


class VoiceEngine:
    """Interruptible Neural TTS (edge-tts) for English, Cantonese & Mandarin + offline pyttsx3 fallback."""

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
        cantonese_voice: str = "zh-HK-WanLungNeural",
        mandarin_voice: str = "zh-CN-YunxiNeural",
        preferred_chinese: str = "yue",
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
                        segments = split_speech_segments(
                            clean,
                            english_voice=voice_name,
                            cantonese_voice=cantonese_voice,
                            mandarin_voice=mandarin_voice,
                            auto_lang=auto_lang,
                            preferred_chinese=preferred_chinese,
                        )
                        any_ok = False
                        for seg_voice, seg_text in segments:
                            if self._stop_event.is_set():
                                break
                            if self._speak_edge_neural(seg_text, seg_voice):
                                any_ok = True
                        if not any_ok and not self._stop_event.is_set():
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
