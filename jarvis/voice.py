"""Voice Engine: faster-whisper (local STT + live mic level) & Piper TTS (local neural voice + Edge/SAPI5 fallback)."""

from __future__ import annotations

import asyncio
import os
import re
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from .config import APP_DIR

PIPER_VOICES_DIR = APP_DIR / "piper_voices"

PIPER_ENGLISH_VOICES: List[Tuple[str, str]] = [
    ("en_GB-alan-medium", "Alan (British — Best JARVIS)"),
    ("en_GB-northern_english_male-medium", "Northern Male (British)"),
    ("en_US-lessac-medium", "Lessac (US Clear)"),
    ("en_US-ryan-medium", "Ryan (US Male)"),
]

PIPER_MANDARIN_VOICES: List[Tuple[str, str]] = [
    ("zh_CN-huayan-medium", "Huayan (普通話 — Piper)"),
]

WHISPER_MODELS: List[Tuple[str, str]] = [
    ("tiny", "tiny (Fastest — weak Cantonese)"),
    ("base", "base (Balanced)"),
    ("small", "small (Recommended for 廣東話 Cantonese)"),
]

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
    ("en-US", "English (en)"),
    ("yue-Hant-HK", "Cantonese / Chinese (zh)"),
    ("zh-TW", "Mandarin Traditional (zh)"),
    ("zh-CN", "Mandarin Simplified (zh)"),
    ("auto", "Auto-Detect Language"),
]

# Strong Cantonese-only markers (rare or absent in standard Mandarin)
_CANTONESE_CHARS = set("係唔嘅啲咗佢喺咁冇嚟睇搵哋畀嗰嘢喇囉啫喎㗎咩")
_CANTONESE_WORDS = ("點解", "而家", "呢個", "嗰個", "冇問題", "唔該", "得唔得", "好似", "佢哋", "我哋", "你哋", "係咪")

# Strictly Simplified-only characters (different from Traditional forms) to detect Mandarin
_SIMPLIFIED_CHARS = set(
    "这来个们为国说时请没现对经还进动样点开间关发产车长书电东该给过红画机击记价见将讲觉节结军"
    "课块乐两辆恋临马买卖门难农鸟盘气钱亲区热认让赛设师实识数双谁谈题铁听头图弯万问无习细响写"
    "谢兴学选压养业医艺应拥优与语远运杂则证执职众总专转资组"
)

_WHISPER_LOCK = threading.Lock()
_WHISPER_CACHE: Dict[str, object] = {}


def strip_markdown_for_speech(text: str) -> str:
    """Clean markdown, J.A.R.V.I.S. dots, emojis, and excess punctuation so TTS speaks smoothly with only natural pauses."""
    s = re.sub(r"```.*?```", " ", text, flags=re.S)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"(?:https?://|www\.)\S+", " ", s)
    s = re.sub(r"\bJ\.?\s*A\.?\s*R\.?\s*V\.?\s*I\.?\s*S\.?(?:'s)?(?=\s|$|[^A-Za-z0-9])", "Jarvis", s, flags=re.I)
    s = re.sub(r"\bK\.?\s*A\.?\s*U\.?\s*L\.?(?:'s)?(?=\s|$|[^A-Za-z0-9])", "Kaul", s, flags=re.I)
    # Remove emojis and pictographs that make TTS stutter or fail
    s = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf]+", " ", s)
    s = s.replace("&", " and ").replace("%", " percent ")
    s = re.sub(r"(?:->|=>|→|<-|←)", " ", s)
    s = s.replace("_", " ")
    # Remove quotes, brackets, and formatting noise
    s = re.sub(r"[#*>~•●▸|\[\](){}\"'“”‘’「」『』【】（）+=^\\]+", " ", s)
    # Convert dashes/slashes/colons/semicolons to spaces so TTS does not insert awkward pauses
    s = re.sub(r"[—–/:;：；、]+|\s+-\s+", " ", s)
    # Normalize CJK sentence punctuation and collapse ellipsis / repeated marks
    s = s.replace("。", ".").replace("！", "!").replace("？", "?").replace("，", ",")
    s = re.sub(r"(?:\.{2,}|…+)", ".", s)
    s = re.sub(r"!+", "!", s)
    s = re.sub(r"\?+", "?", s)
    s = re.sub(r",\s*,+", ",", s)
    s = re.sub(r"\.\s*\.+", ".", s)
    s = re.sub(r"\s+([,.!?])", r"\1", s)
    s = re.sub(r"([,.!?])([^\s])", r"\1 \2", s)
    s = re.sub(r"\s+", " ", s).strip()
    # Collapse stuttered repeated characters/words that cause TTS loops
    s = re.sub(r"\b([A-Za-z])(?:\s+\1){2,}\b", r"\1", s, flags=re.I)
    s = re.sub(r"([\u4e00-\u9fff])\1{2,}", r"\1", s)
    s = re.sub(r"\b(\w+)(?:\s+\1){2,}\b", r"\1", s, flags=re.I)
    # Keep commas only in longer sentences where a breath pause is actually needed
    if len(s) < 48:
        s = s.replace(",", "")
        s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^[\s,.!?-]+", "", s)
    return s[:900]


def contains_cjk(text: str, min_chars: int = 2) -> bool:
    """Return True if text contains at least min_chars Chinese characters."""
    if not text:
        return False
    cjk_count = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    return cjk_count >= min_chars


_TRANSLATE_CACHE: Dict[str, str] = {}
_NON_ENGLISH_RE = re.compile(
    r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\u0400-\u04ff\u0600-\u06ff\u0e00-\u0e7f]"
)


def _contains_non_english_script(text: str) -> bool:
    """Return True if text contains ANY non-English script (CJK, JP, KR, Cyrillic, Arabic, Thai)."""
    return bool(text and _NON_ENGLISH_RE.search(text))


def needs_english_translation(text: str) -> bool:
    """Return True if text contains any non-English script that must be translated to English before speaking."""
    if not text:
        return False
    if _contains_non_english_script(text) or contains_cjk(text, min_chars=1):
        return True
    non_ascii = sum(1 for ch in text if ord(ch) > 127 and ch.isalpha())
    return non_ascii >= 2


def translate_to_english(text: str, config: Optional[object] = None) -> str:
    """Translate all non-English text into natural spoken English with caching and fast 3.5s timeout."""
    src = (text or "").strip()
    if not src or not needs_english_translation(src):
        return src

    cached = _TRANSLATE_CACHE.get(src)
    if cached:
        return cached

    def _cache_and_return(val: str) -> str:
        clean = re.sub(r"\s+", " ", val).strip()
        if clean:
            if len(_TRANSLATE_CACHE) >= 256:
                _TRANSLATE_CACHE.pop(next(iter(_TRANSLATE_CACHE)))
            _TRANSLATE_CACHE[src] = clean
        return clean

    # 1) Fast one-pass HTTP translation (3.5s timeout for instant speech)
    try:
        import urllib.parse
        import requests

        q = urllib.parse.quote(src[:1600])
        r = requests.get(
            f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q={q}",
            timeout=3.5,
        )
        if r.ok:
            data = r.json()
            if isinstance(data, list) and data and isinstance(data[0], list):
                translated = "".join(str(seg[0]) for seg in data[0] if isinstance(seg, list) and seg and seg[0]).strip()
                if translated:
                    en_only = _NON_ENGLISH_RE.sub(" ", translated)
                    en_only = re.sub(r"[\u3000-\u303f\uff00-\uffef]+", " ", en_only)
                    en_only = re.sub(r"\s+", " ", en_only).strip()
                    if en_only:
                        return _cache_and_return(en_only)
    except Exception:
        pass

    # 2) Fallback: lightweight LLM translation if offline or HTTP translate failed
    if config is not None:
        try:
            import requests

            mode = config.effective_provider_mode()  # type: ignore[attr-defined]
            if mode == "openai" and (config.is_local_provider() or getattr(config, "api_key", "").strip()):  # type: ignore[attr-defined]
                base = config.normalized_base_url().rstrip("/")  # type: ignore[attr-defined]
                url = base if base.endswith("/chat/completions") else f"{base}/chat/completions"
                headers = {"Content-Type": "application/json"}
                api_key = getattr(config, "api_key", "").strip()
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                resp = requests.post(
                    url,
                    headers=headers,
                    json={
                        "model": getattr(config, "model", ""),
                        "messages": [
                            {
                                "role": "user",
                                "content": (
                                    "Translate ALL text to natural spoken English. "
                                    "Output ONLY English:\n\n" + src[:900]
                                ),
                            }
                        ],
                        "max_tokens": 300,
                        "temperature": 0.1,
                    },
                    timeout=8,
                )
                if resp.ok:
                    out = str(resp.json()["choices"][0]["message"].get("content") or "").strip()
                    if out:
                        en_only = _NON_ENGLISH_RE.sub(" ", out)
                        en_only = re.sub(r"[\u3000-\u303f\uff00-\uffef]+", " ", en_only)
                        en_only = re.sub(r"\s+", " ", en_only).strip()
                        if en_only:
                            return _cache_and_return(en_only)
        except Exception:
            pass

    return src


def ensure_strict_english_for_speech(text: str, config: Optional[object] = None) -> str:
    """Guarantee text is strictly English before TTS speaks it: translate if non-English, then strip any leftover non-English chars."""
    s = (text or "").strip()
    if not s:
        return ""
    if needs_english_translation(s):
        s = translate_to_english(s, config=config)
    s = strip_markdown_for_speech(s)
    if _contains_non_english_script(s):
        s = _NON_ENGLISH_RE.sub(" ", s)
        s = re.sub(r"\s+", " ", s).strip()
    return s


def detect_speech_language(text: str, preferred_chinese: str = "yue") -> str:
    """Detect whether a text snippet is 'en', 'yue' (Cantonese), or 'zh' (Mandarin)."""
    if not text or not contains_cjk(text):
        return "en"
    if any(w in text for w in _CANTONESE_WORDS) or any(ch in _CANTONESE_CHARS for ch in text):
        return "yue"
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
    """Split mixed English/Chinese text into (voice_name, text_segment) tuples."""
    clean = (text or "").strip()
    if not clean:
        return []
    if not auto_lang:
        return [(english_voice or "en-GB-RyanNeural", clean)]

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


def _piper_hf_urls(voice_name: str) -> Tuple[str, str]:
    """Build HuggingFace rhasspy/piper-voices URLs for a voice like 'en_GB-alan-medium'."""
    parts = voice_name.split("-")
    locale = parts[0]  # e.g. en_GB
    lang = locale.split("_")[0]  # e.g. en
    speaker = "-".join(parts[1:-1]) if len(parts) >= 3 else parts[1]
    quality = parts[-1] if len(parts) >= 3 else "medium"
    base = f"https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/{lang}/{locale}/{speaker}/{quality}/{voice_name}"
    return f"{base}.onnx", f"{base}.onnx.json"


def _ensure_piper_voice_files(voice_name: str) -> Optional[Path]:
    """Return local .onnx path for `voice_name`, downloading it once if needed."""
    PIPER_VOICES_DIR.mkdir(parents=True, exist_ok=True)
    onnx_path = PIPER_VOICES_DIR / f"{voice_name}.onnx"
    json_path = PIPER_VOICES_DIR / f"{voice_name}.onnx.json"
    if onnx_path.exists() and onnx_path.stat().st_size > 100_000 and json_path.exists():
        return onnx_path

    # Try piper's built-in downloader first
    try:
        from piper.download_voices import download_voice  # type: ignore

        download_voice(voice_name, PIPER_VOICES_DIR)
        if onnx_path.exists() and json_path.exists():
            return onnx_path
    except Exception:
        pass

    # Direct HTTP download fallback
    try:
        import requests

        onnx_url, json_url = _piper_hf_urls(voice_name)
        for url, dst in ((json_url, json_path), (onnx_url, onnx_path)):
            r = requests.get(url, timeout=60, stream=True)
            r.raise_for_status()
            tmp = dst.with_suffix(dst.suffix + ".part")
            with tmp.open("wb") as fh:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
            tmp.replace(dst)
        if onnx_path.exists() and json_path.exists():
            return onnx_path
    except Exception:
        return None
    return None


class VoiceEngine:
    """Interruptible Piper TTS (local neural) + Edge Neural + offline pyttsx3 fallback."""

    _MCI_ALIAS = "jarvis_tts_audio"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._speaking = False
        self._piper_available: Optional[bool] = None
        self._edge_available: Optional[bool] = None
        self._pyttsx3_available: Optional[bool] = None
        self._piper_cache: Dict[str, object] = {}

    def is_piper_available(self) -> bool:
        if self._piper_available is None:
            try:
                import piper  # noqa: F401

                self._piper_available = True
            except Exception:
                self._piper_available = False
        return bool(self._piper_available)

    def is_edge_available(self) -> bool:
        if self._edge_available is None:
            try:
                import edge_tts  # noqa: F401

                self._edge_available = True
            except Exception:
                self._edge_available = False
        return bool(self._edge_available)

    def is_available(self) -> bool:
        if self.is_piper_available() or self.is_edge_available():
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
        engine: str = "piper",
        auto_lang: bool = True,
        cantonese_voice: str = "zh-HK-WanLungNeural",
        mandarin_voice: str = "zh-CN-YunxiNeural",
        preferred_chinese: str = "yue",
        piper_voice_en: str = "en_GB-alan-medium",
        piper_voice_zh: str = "zh_CN-huayan-medium",
        translate_to_en: bool = False,
        config: Optional[object] = None,
        on_done: Optional[Callable[[], None]] = None,
    ) -> None:
        clean = strip_markdown_for_speech(text)
        if not clean:
            if on_done:
                on_done()
            return

        self.stop()
        self._stop_event.clear()

        def _worker() -> None:
            with self._lock:
                if self._stop_event.is_set():
                    return
                self._speaking = True
                try:
                    eng = (engine or "piper").lower()
                    full_text = clean
                    use_auto = auto_lang
                    if translate_to_en:
                        use_auto = False
                        # Fast path: short text translates in one pass; long text translates per sentence
                        # so sentence 1 starts speaking IMMEDIATELY ("秒講嘢").
                        if len(full_text) <= 160:
                            full_text = ensure_strict_english_for_speech(full_text, config=config)

                    # Split into sentences first so sentence 1 speaks immediately
                    raw_sentences = [
                        s.strip()
                        for s in re.split(r"(?<=[。！？；\.\!\?\n])\s*", full_text)
                        if s.strip() and re.search(r"[A-Za-z0-9\u4e00-\u9fff]", s)
                    ] or [full_text]

                    for sentence in raw_sentences:
                        if self._stop_event.is_set():
                            break
                        spoken_text = sentence
                        if translate_to_en:
                            spoken_text = ensure_strict_english_for_speech(spoken_text, config=config)
                            if not spoken_text or not re.search(r"[A-Za-z0-9]", spoken_text):
                                continue

                        segments = split_speech_segments(
                            spoken_text,
                            english_voice=voice_name,
                            cantonese_voice=cantonese_voice,
                            mandarin_voice=mandarin_voice,
                            auto_lang=use_auto,
                            preferred_chinese=preferred_chinese,
                        )
                        any_ok = False
                        for seg_voice, seg_text in segments:
                            if self._stop_event.is_set():
                                break
                            if not re.search(r"[A-Za-z0-9\u4e00-\u9fff]", seg_text):
                                continue
                            if eng == "kokoro":
                                k_url = str(getattr(config, "kokoro_api_url", "http://localhost:8880/v1/audio/speech") or "http://localhost:8880/v1/audio/speech").strip() if config is not None else "http://localhost:8880/v1/audio/speech"
                                k_voice = str(getattr(config, "kokoro_voice", "bm_george") or "bm_george").strip() if config is not None else "bm_george"
                                if seg_voice.startswith("zh-") and not k_voice.startswith(("z", "zf_", "zm_")):
                                    k_voice = "zm_yunjian"
                                if self._speak_kokoro(seg_text, k_url, k_voice):
                                    any_ok = True
                                    continue
                            if eng == "fish":
                                f_key = str(getattr(config, "fish_audio_api_key", "") or "").strip() if config is not None else ""
                                f_ref = str(getattr(config, "fish_audio_reference_id", "") or "").strip() if config is not None else ""
                                if f_key and self._speak_fish_audio(seg_text, f_key, f_ref):
                                    any_ok = True
                                    continue
                            if eng == "piper" and self.is_piper_available():
                                if seg_voice.startswith("zh-HK") and self.is_edge_available():
                                    if self._speak_edge_neural(seg_text, seg_voice):
                                        any_ok = True
                                        continue
                                pv = piper_voice_zh if seg_voice.startswith("zh-") else piper_voice_en
                                if self._speak_piper(seg_text, pv):
                                    any_ok = True
                                    continue
                            if eng in ("kokoro", "fish", "piper", "edge") and self.is_edge_available():
                                if self._speak_edge_neural(seg_text, seg_voice):
                                    any_ok = True
                                    continue
                        if not any_ok and not self._stop_event.is_set():
                            self._speak_pyttsx3(spoken_text)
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

    def _play_audio_file_mci(self, file_path: str, mci_type: str) -> bool:
        if not sys.platform.startswith("win"):
            return False
        import ctypes

        _mci_send(f"close {self._MCI_ALIAS}")
        if _mci_send(f'open "{file_path}" type {mci_type} alias {self._MCI_ALIAS}') != 0:
            return False
        _mci_send(f"play {self._MCI_ALIAS}")
        status_buf = ctypes.create_unicode_buffer(64)
        deadline = time.time() + 120.0
        while time.time() < deadline and not self._stop_event.is_set():
            ctypes.windll.winmm.mciSendStringW(  # type: ignore[attr-defined]
                f"status {self._MCI_ALIAS} mode", status_buf, 64, None
            )
            mode = status_buf.value.strip().lower()
            if mode in ("stopped", ""):
                break
            time.sleep(0.05)
        _mci_send(f"close {self._MCI_ALIAS}")
        return True

    def _find_espeak_data_dir(self) -> Optional[str]:
        candidates: List[Path] = []
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            mp = Path(meipass)
            candidates.extend([
                mp / "piper_phonemize" / "espeak-ng-data",
                mp / "piper" / "espeak-ng-data",
                mp / "espeak-ng-data",
                mp / "espeakng_loader" / "espeak-ng-data",
            ])
        try:
            import piper_phonemize  # type: ignore

            pp = Path(piper_phonemize.__file__).resolve().parent
            candidates.append(pp / "espeak-ng-data")
        except Exception:
            pass
        try:
            import piper  # type: ignore

            pr = Path(piper.__file__).resolve().parent
            candidates.append(pr / "espeak-ng-data")
        except Exception:
            pass
        for c in candidates:
            if c.exists() and (c / "phontab").exists():
                return str(c)
        return None

    def _get_piper_voice(self, piper_voice_name: str = "en_GB-alan-medium"):
        import inspect
        from piper.voice import PiperVoice  # type: ignore

        voice_obj = self._piper_cache.get(piper_voice_name)
        if voice_obj is None:
            espeak_dir = self._find_espeak_data_dir()
            # In frozen EXE, missing espeak-ng-data causes C++ abort() inside espeak-ng!
            if getattr(sys, "frozen", False) and not espeak_dir:
                return None
            onnx_path = _ensure_piper_voice_files(piper_voice_name)
            if onnx_path is None:
                return None
            sig = inspect.signature(PiperVoice.load)
            if espeak_dir and "espeak_data_dir" in sig.parameters:
                voice_obj = PiperVoice.load(str(onnx_path), espeak_data_dir=espeak_dir)
            else:
                if espeak_dir:
                    os.environ.setdefault("ESPEAK_DATA_PATH", espeak_dir)
                voice_obj = PiperVoice.load(str(onnx_path))
            self._piper_cache[piper_voice_name] = voice_obj
        return voice_obj

    def _speak_piper(self, text: str, piper_voice_name: str = "en_GB-alan-medium") -> bool:
        tmp_path = ""
        try:
            voice_obj = self._get_piper_voice(piper_voice_name)
            if voice_obj is None or self._stop_event.is_set():
                return False

            sr = int(getattr(voice_obj.config, "sample_rate", 22050))
            # Fast path: stream int16 PCM directly via sounddevice (zero temp WAV / MCI delay)
            try:
                import numpy as np  # type: ignore
                import sounddevice as sd  # type: ignore

                with sd.OutputStream(samplerate=sr, channels=1, dtype="int16") as out_stream:
                    played_any = False
                    for chunk in voice_obj.synthesize(text):
                        if self._stop_event.is_set():
                            break
                        raw = getattr(chunk, "audio_int16_bytes", None)
                        if raw is None and isinstance(chunk, (bytes, bytearray)):
                            raw = bytes(chunk)
                        if raw:
                            pcm = np.frombuffer(raw, dtype=np.int16).reshape(-1, 1)
                            out_stream.write(pcm)
                            played_any = True
                    if played_any:
                        return True
            except Exception:
                pass

            # Fallback: write WAV and play via MCI
            fd, tmp_path = tempfile.mkstemp(prefix="jarvis_piper_", suffix=".wav")
            os.close(fd)
            with wave.open(tmp_path, "wb") as wav_file:
                if hasattr(voice_obj, "synthesize_wav"):
                    voice_obj.synthesize_wav(text, wav_file)
                else:
                    wav_file.setnchannels(1)
                    wav_file.setsampwidth(2)
                    wav_file.setframerate(sr)
                    for chunk in voice_obj.synthesize(text):
                        if hasattr(chunk, "audio_int16_bytes"):
                            wav_file.writeframes(chunk.audio_int16_bytes)
                        elif isinstance(chunk, (bytes, bytearray)):
                            wav_file.writeframes(chunk)

            if self._stop_event.is_set() or not os.path.exists(tmp_path) or os.path.getsize(tmp_path) <= 44:
                return False
            return self._play_audio_file_mci(tmp_path, "waveaudio")
        except Exception:
            return False
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _get_kokoro_onnx(self):
        import requests
        from kokoro_onnx import Kokoro  # type: ignore

        kokoro_dir = APP_DIR / "kokoro"
        kokoro_dir.mkdir(parents=True, exist_ok=True)
        model_path = kokoro_dir / "kokoro-v1.0.onnx"
        voices_path = kokoro_dir / "voices-v1.0.bin"
        base = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
        for fname, dest in (("kokoro-v1.0.onnx", model_path), ("voices-v1.0.bin", voices_path)):
            if not dest.exists() or dest.stat().st_size == 0:
                r = requests.get(f"{base}/{fname}", stream=True, timeout=60)
                r.raise_for_status()
                tmp = dest.with_suffix(".tmp")
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=131072):
                        if chunk:
                            f.write(chunk)
                tmp.replace(dest)
        cached = self._piper_cache.get("__kokoro_onnx__")
        if cached is None:
            cached = Kokoro(str(model_path), str(voices_path))
            self._piper_cache["__kokoro_onnx__"] = cached
        return cached

    def _speak_kokoro(
        self,
        text: str,
        api_url: str = "http://localhost:8880/v1/audio/speech",
        voice: str = "bm_george",
    ) -> bool:
        import requests

        if not (text or "").strip():
            return False
        chosen_voice = (voice or "bm_george").strip()
        url = (api_url or "").strip()

        # 1) Fast check if user runs a local Kokoro-FastAPI server
        if url:
            tmp_path = ""
            try:
                resp = requests.post(
                    url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "model": "kokoro",
                        "input": text,
                        "voice": chosen_voice,
                        "response_format": "mp3",
                    },
                    timeout=(0.8, 15),
                )
                if resp.ok and resp.content:
                    fd, tmp_path = tempfile.mkstemp(prefix="jarvis_kokoro_", suffix=".mp3")
                    os.close(fd)
                    with open(tmp_path, "wb") as f:
                        f.write(resp.content)
                    if self._stop_event.is_set():
                        return False
                    return self._play_audio_file_mci(tmp_path, "mpegvideo")
            except Exception:
                pass
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

        # 2) Built-in standalone kokoro-onnx (no external server required!)
        try:
            import numpy as np  # type: ignore
            import sounddevice as sd  # type: ignore

            kokoro = self._get_kokoro_onnx()
            lang = "cmn" if contains_cjk(text) else ("en-gb" if chosen_voice.startswith("b") else "en-us")
            samples, sr = kokoro.create(text, voice=chosen_voice, speed=1.0, lang=lang)
            if self._stop_event.is_set() or samples is None or len(samples) == 0:
                return False
            pcm = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0).reshape(-1, 1)
            sd.play(pcm, samplerate=int(sr))
            while sd.get_stream() and sd.get_stream().active:
                if self._stop_event.is_set():
                    sd.stop()
                    return False
                self._stop_event.wait(0.05)
            sd.wait()
            return True
        except Exception:
            return False

    def _speak_fish_audio(self, text: str, api_key: str, reference_id: str = "") -> bool:
        import requests

        key = (api_key or "").strip()
        if not key or not (text or "").strip():
            return False
        tmp_path = ""
        try:
            payload: Dict[str, object] = {
                "text": text,
                "format": "mp3",
                "latency": "balanced",
            }
            if (reference_id or "").strip():
                payload["reference_id"] = reference_id.strip()
            resp = requests.post(
                "https://api.fish.audio/v1/tts",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=30,
            )
            if not resp.ok or not resp.content:
                return False
            fd, tmp_path = tempfile.mkstemp(prefix="jarvis_fish_", suffix=".mp3")
            os.close(fd)
            with open(tmp_path, "wb") as f:
                f.write(resp.content)
            if self._stop_event.is_set():
                return False
            return self._play_audio_file_mci(tmp_path, "mpegvideo")
        except Exception:
            return False
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _speak_edge_neural(self, text: str, voice_name: str) -> bool:
        import edge_tts  # type: ignore

        tmp_path = ""
        try:
            fd, tmp_path = tempfile.mkstemp(prefix="jarvis_tts_", suffix=".mp3")
            os.close(fd)

            async def _synth() -> None:
                communicate = edge_tts.Communicate(text=text, voice=voice_name, rate="+0%")
                await communicate.save(tmp_path)

            asyncio.run(_synth())
            if self._stop_event.is_set() or not os.path.exists(tmp_path) or os.path.getsize(tmp_path) == 0:
                return False
            return self._play_audio_file_mci(tmp_path, "mpegvideo")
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

    def preload_piper_async(self, piper_voice_en: str = "en_GB-alan-medium", piper_voice_zh: str = "") -> None:
        """Warm up Piper ONNX voice models in a background thread to eliminate first-speech delay."""
        def _warm() -> None:
            for pv in (piper_voice_en, piper_voice_zh):
                if pv:
                    try:
                        self._get_piper_voice(pv)
                    except Exception:
                        pass

        threading.Thread(target=_warm, name="JarvisPreloadPiper", daemon=True).start()


def _get_whisper_model(model_size: str = "base"):
    from faster_whisper import WhisperModel  # type: ignore

    key = (model_size or "base").strip()
    with _WHISPER_LOCK:
        model = _WHISPER_CACHE.get(key)
        if model is None:
            _WHISPER_CACHE.clear()
            threads = min(4, max(2, os.cpu_count() or 2))
            model = WhisperModel(key, device="cpu", compute_type="int8", cpu_threads=threads)
            _WHISPER_CACHE[key] = model
        return model


def preload_whisper_async(model_size: str = "base") -> None:
    """Warm up faster-whisper model in background so voice input starts instantly."""
    def _warm() -> None:
        try:
            _get_whisper_model(model_size)
        except Exception:
            pass

    threading.Thread(target=_warm, name="JarvisPreloadWhisper", daemon=True).start()


def _map_stt_lang(language: str) -> Optional[str]:
    low = (language or "").strip().lower()
    if not low or low == "auto":
        return None
    if low.startswith("en"):
        return "en"
    if low.startswith(("zh", "yue")):
        return "zh"
    return low.split("-")[0]


def _recognize_google_audio(audio_f32, sample_rate: int = 16000, language: str = "yue-Hant-HK") -> str:
    """Fast, low-RAM/CPU Cantonese & English STT via Google Speech Recognition."""
    import io
    import numpy as np  # type: ignore
    import speech_recognition as sr  # type: ignore

    pcm16 = (np.clip(audio_f32, -1.0, 1.0) * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())
    buf.seek(0)

    r = sr.Recognizer()
    with sr.AudioFile(buf) as src:
        audio_data = r.record(src)

    low = (language or "yue-Hant-HK").strip()
    if low == "auto":
        low = "yue-Hant-HK"
    try:
        return str(r.recognize_google(audio_data, language=low) or "").strip()
    except sr.UnknownValueError:
        return ""


SENSEVOICE_DIR = APP_DIR / "sensevoice"
_SENSEVOICE_LOCK = threading.Lock()
_SENSEVOICE_REC_MAP: Dict[str, object] = {}


def _normalize_audio_f32(audio_f32):
    """Remove DC offset and gently peak-normalize quiet mic audio for sharper Cantonese STT."""
    import numpy as np  # type: ignore

    arr = audio_f32.astype("float32")
    if arr.size == 0:
        return arr
    arr = arr - float(np.mean(arr))
    peak = float(np.max(np.abs(arr)))
    if peak > 0.008:
        arr = arr * min(8.0, 0.85 / peak)
    return np.clip(arr, -1.0, 1.0)


def _map_sensevoice_lang(language: str) -> str:
    low = (language or "yue-Hant-HK").strip().lower()
    if low.startswith("yue") or "hk" in low:
        return "yue"
    if low.startswith("en"):
        return "en"
    if low.startswith("zh"):
        return "zh"
    return "auto"


def _ensure_sensevoice_files() -> Tuple[Path, Path]:
    """Ensure SenseVoice int8 ONNX model and tokens.txt exist locally."""
    import requests

    SENSEVOICE_DIR.mkdir(parents=True, exist_ok=True)
    model_path = SENSEVOICE_DIR / "model.int8.onnx"
    tokens_path = SENSEVOICE_DIR / "tokens.txt"
    base = "https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/main"
    for fname, dest in (("model.int8.onnx", model_path), ("tokens.txt", tokens_path)):
        if not dest.exists() or dest.stat().st_size == 0:
            r = requests.get(f"{base}/{fname}", stream=True, timeout=60)
            r.raise_for_status()
            tmp = dest.with_suffix(".tmp")
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(chunk_size=131072):
                    if chunk:
                        f.write(chunk)
            tmp.replace(dest)
    return model_path, tokens_path


def _get_sensevoice_recognizer(sv_lang: str = "yue"):
    import sherpa_onnx  # type: ignore

    key = (sv_lang or "yue").lower()
    with _SENSEVOICE_LOCK:
        if key not in _SENSEVOICE_REC_MAP:
            model_path, tokens_path = _ensure_sensevoice_files()
            _SENSEVOICE_REC_MAP[key] = sherpa_onnx.OfflineRecognizer.from_sense_voice(
                model=str(model_path),
                tokens=str(tokens_path),
                num_threads=min(4, max(2, os.cpu_count() or 2)),
                use_itn=True,
                language=key,
            )
        return _SENSEVOICE_REC_MAP[key]


def _transcribe_sensevoice(audio_f32, sample_rate: int = 16000, language: str = "yue-Hant-HK") -> str:
    """Transcribe Cantonese (explicit 'yue'), Mandarin, or English via sherpa-onnx SenseVoice."""
    sv_lang = _map_sensevoice_lang(language)
    rec = _get_sensevoice_recognizer(sv_lang)
    stream = rec.create_stream()
    stream.accept_waveform(sample_rate, audio_f32)
    rec.decode_stream(stream)
    raw = str(getattr(stream.result, "text", "") or "").strip()
    return re.sub(r"<\|[^|>]+\|>", "", raw).strip()


def wait_with_barge_in(
    stop_event: threading.Event,
    is_speaking_cb: Callable[[], bool],
    on_barge_in: Callable[[], None],
    threshold: float = 0.032,
) -> None:
    """Monitor microphone while K.A.U.L. is speaking; if user talks, immediately stop."""
    try:
        import numpy as np  # type: ignore
        import sounddevice as sd  # type: ignore
    except Exception:
        while is_speaking_cb() and not stop_event.is_set():
            stop_event.wait(0.1)
        return

    sample_rate = 16000
    chunk_samples = int(sample_rate * 0.06)
    loud_frames = 0
    try:
        with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32", blocksize=chunk_samples) as stream:
            while is_speaking_cb() and not stop_event.is_set():
                data, _ = stream.read(chunk_samples)
                mono = data[:, 0]
                rms = float(np.sqrt(np.mean(mono * mono))) if len(mono) else 0.0
                if rms >= threshold:
                    loud_frames += 1
                    if loud_frames >= 2:
                        on_barge_in()
                        break
                else:
                    loud_frames = 0
    except Exception:
        while is_speaking_cb() and not stop_event.is_set():
            stop_event.wait(0.1)


def listen_once(
    timeout: int = 6,
    phrase_time_limit: int = 14,
    language: str = "yue-Hant-HK",
    whisper_model: str = "tiny",
    on_level: Optional[Callable[[float], None]] = None,
    stop_event: Optional[threading.Event] = None,
    prefer_google: bool = True,
    finish_speech_event: Optional[threading.Event] = None,
    stt_engine: str = "sensevoice",
) -> str:
    """Capture microphone audio and transcribe via SenseVoice (sherpa-onnx), Google Speech, or faster-whisper."""
    try:
        from collections import deque
        import numpy as np  # type: ignore
        import sounddevice as sd  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Voice input requires sounddevice and numpy. Install with: pip install sounddevice numpy"
        ) from exc

    sample_rate = 16000
    frame_sec = 0.05  # 50ms frames for snappy capture
    chunk_samples = int(sample_rate * frame_sec)
    preroll: "deque[np.ndarray]" = deque(maxlen=6)
    chunks: List["np.ndarray"] = []
    speech_started = False
    silence_sec = 0.0
    start_ts = time.monotonic()
    voice_threshold = 0.012

    with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32", blocksize=chunk_samples) as stream:
        while True:
            if stop_event is not None and stop_event.is_set():
                return ""
            if finish_speech_event is not None and finish_speech_event.is_set():
                finish_speech_event.clear()
                break
            elapsed = time.monotonic() - start_ts
            if not speech_started and elapsed > timeout:
                break
            if speech_started and elapsed > phrase_time_limit:
                break

            data, _ = stream.read(chunk_samples)
            mono = data[:, 0].copy()
            rms = float(np.sqrt(np.mean(mono * mono))) if len(mono) else 0.0
            norm_level = min(1.0, rms / 0.12)
            if on_level is not None:
                try:
                    on_level(norm_level)
                except Exception:
                    pass

            if rms >= voice_threshold:
                if not speech_started:
                    speech_started = True
                    chunks.extend(preroll)
                silence_sec = 0.0
                chunks.append(mono)
            elif speech_started:
                chunks.append(mono)
                silence_sec += frame_sec
                # 1.15s allows natural Cantonese mid-sentence pauses without cutting off
                if silence_sec >= 1.15:
                    break
            else:
                preroll.append(mono)

    if on_level is not None:
        try:
            on_level(0.0)
        except Exception:
            pass

    if not chunks or (stop_event is not None and stop_event.is_set()):
        return ""

    audio = _normalize_audio_f32(np.concatenate(chunks).astype("float32"))
    eng = (stt_engine or "sensevoice").strip().lower()
    if eng == "sensevoice":
        try:
            sv_txt = _transcribe_sensevoice(audio, sample_rate=sample_rate, language=language or "yue-Hant-HK")
            if sv_txt:
                return sv_txt
        except Exception:
            pass
    if eng in ("sensevoice", "google") and prefer_google:
        try:
            text = _recognize_google_audio(audio, sample_rate=sample_rate, language=language or "yue-Hant-HK")
            if text:
                return text
        except Exception:
            pass
    model = _get_whisper_model(whisper_model)
    return transcribe_multilingual(model, audio, language)


# Cantonese written-style prompt biases Whisper to output HK 廣東話 characters (係/唔/嘅/咗...) + K.A.U.L. wake words
CANTONESE_PROMPT = "以下係香港廣東話對話：高爾 Kaul，你好，我想問吓，呢個係乜嘢？幫我開、搵吓、唔該晒，我哋而家去睇吓啦。"
_CONFUSABLE_WITH_CANTONESE = {"zh", "yue", "ja", "ko", "vi", "th", "ms", "id", "jw", "su", "tl", "haw", "nn", "lo", "my", "km"}


def _decode(model, audio, lang: Optional[str], prompt: Optional[str] = None) -> str:
    is_canto = lang in ("yue", "zh")
    segments, _info = model.transcribe(
        audio,
        language=lang,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 350},
        condition_on_previous_text=False,
        initial_prompt=prompt,
        beam_size=3 if is_canto else 1,
        best_of=2 if is_canto else 1,
    )
    return " ".join(seg.text.strip() for seg in segments if getattr(seg, "text", "").strip()).strip()


def transcribe_multilingual(model, audio, language: str = "auto") -> str:
    """Transcribe English / Cantonese / Mandarin / any language with strong Cantonese support."""
    low = (language or "auto").strip().lower()
    supports_yue = "yue" in (getattr(model, "supported_languages", None) or [])
    canto_lang = "yue" if supports_yue else "zh"

    if low.startswith("yue"):
        return _decode(model, audio, canto_lang, CANTONESE_PROMPT)
    if low not in ("", "auto"):
        return _decode(model, audio, _map_stt_lang(low))

    # Auto mode: language info is available before decoding (segments are lazy)
    segments, info = model.transcribe(
        audio,
        language=None,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
        condition_on_previous_text=False,
        beam_size=1,
        best_of=1,
    )
    det = (getattr(info, "language", "") or "").lower()
    prob = float(getattr(info, "language_probability", 0.0) or 0.0)

    probs = {}
    for item in getattr(info, "all_language_probs", None) or []:
        try:
            probs[str(item[0])] = float(item[1])
        except Exception:
            pass
    chinese_score = probs.get("zh", 0.0) + probs.get("yue", 0.0)

    # Cantonese is often mis-detected as zh / ja / ko / vi etc. on small models -> force Cantonese decode
    if det in ("zh", "yue") or (det in _CONFUSABLE_WITH_CANTONESE and prob < 0.8) or (det != "en" and chinese_score >= 0.15):
        text = _decode(model, audio, canto_lang, CANTONESE_PROMPT)
        if text:
            return text
    text = " ".join(seg.text.strip() for seg in segments if getattr(seg, "text", "").strip()).strip()
    if not text and det != "en":
        text = _decode(model, audio, canto_lang, CANTONESE_PROMPT)
    return text
