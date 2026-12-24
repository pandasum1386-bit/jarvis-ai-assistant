"""Real-time Gemini Live WebSocket engine with barge-in interrupt & live screen vision.

Uses Gemini's BidiGenerateContent WebSocket API directly with `websockets` and
optional `sounddevice` for low-latency 16 kHz mic input / 24 kHz PCM speaker output.
"""

from __future__ import annotations

import asyncio
import base64
import json
import queue
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from .config import JarvisConfig
from .memory import build_context_block
from .tools import TOOL_SCHEMAS, ToolExecutor

GEMINI_LIVE_WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)

INPUT_SAMPLE_RATE = 16000
OUTPUT_SAMPLE_RATE = 24000
CHUNK_FRAMES = 512  # ~32 ms at 16 kHz


def build_live_setup_payload(config: JarvisConfig) -> Dict[str, Any]:
    """Construct the initial `setup` JSON frame for Gemini Live."""
    model_name = config.gemini_live_model.strip()
    if not model_name.startswith("models/"):
        model_name = f"models/{model_name}"

    sys_text = (
        f"{config.system_prompt.strip()}\n\n"
        f"{build_context_block(config)}\n\n"
        "You are in LIVE real-time voice mode. Keep answers crisp, conversational, "
        "and natural. The user may interrupt you at any time."
    )

    function_declarations: List[Dict[str, Any]] = [
        {
            "name": t["name"],
            "description": t["description"],
            "parameters": t["parameters"],
        }
        for t in TOOL_SCHEMAS
    ]

    return {
        "setup": {
            "model": model_name,
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": config.gemini_voice or "Charon",
                        }
                    }
                },
            },
            "systemInstruction": {
                "parts": [{"text": sys_text}],
            },
            "tools": [
                {"functionDeclarations": function_declarations},
            ],
            "outputAudioTranscription": {},
            "inputAudioTranscription": {},
        }
    }


def parse_server_audio_chunks(message: Dict[str, Any]) -> List[bytes]:
    """Extract raw PCM24k audio bytes from a Gemini Live server message."""
    chunks: List[bytes] = []
    server_content = message.get("serverContent") or {}
    model_turn = server_content.get("modelTurn") or {}
    for part in model_turn.get("parts") or []:
        inline = part.get("inlineData") or {}
        mime = str(inline.get("mimeType", ""))
        data = inline.get("data")
        if data and mime.startswith("audio/"):
            try:
                chunks.append(base64.b64decode(data))
            except Exception:
                pass
    return chunks


class _AudioOutputPlayer:
    """Thread-safe interruptible PCM 24kHz playback buffer using sounddevice."""

    def __init__(self, sample_rate: int = OUTPUT_SAMPLE_RATE) -> None:
        self.sample_rate = sample_rate
        self._buf = bytearray()
        self._lock = threading.Lock()
        self._stream = None
        self.available = False
        self._speaking = False
        self._last_audio_ts = 0.0

    def start(self) -> bool:
        try:
            import sounddevice as sd  # type: ignore

            def _callback(outdata, frames, _time_info, _status):
                needed = frames * 2  # int16 mono = 2 bytes/frame
                with self._lock:
                    if len(self._buf) >= needed:
                        outdata[:] = bytes(self._buf[:needed])
                        del self._buf[:needed]
                        self._speaking = True
                    elif len(self._buf) > 0:
                        chunk = bytes(self._buf)
                        self._buf.clear()
                        outdata[: len(chunk)] = chunk
                        outdata[len(chunk) :] = b"\x00" * (needed - len(chunk))
                        self._speaking = True
                    else:
                        outdata[:] = b"\x00" * needed
                        if time.time() - self._last_audio_ts > 0.25:
                            self._speaking = False

            self._stream = sd.RawOutputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="int16",
                callback=_callback,
                blocksize=1024,
            )
            self._stream.start()
            self.available = True
            return True
        except Exception:
            self.available = False
            return False

    def enqueue(self, pcm_bytes: bytes) -> None:
        if not pcm_bytes:
            return
        with self._lock:
            self._buf.extend(pcm_bytes)
            self._last_audio_ts = time.time()
            self._speaking = True

    def flush(self) -> None:
        """Immediately stop/clear queued audio (barge-in interrupt)."""
        with self._lock:
            self._buf.clear()
            self._speaking = False

    def is_speaking(self) -> bool:
        with self._lock:
            return self._speaking or len(self._buf) > 0

    def stop(self) -> None:
        self.flush()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None


class GeminiLiveSession:
    """Manages one active Gemini Live bidirectional voice/vision/tool session."""

    def __init__(
        self,
        config: JarvisConfig,
        executor: ToolExecutor,
        on_status: Callable[[str], None],
        on_transcript: Callable[[str, str], None],  # (speaker, text)
        on_tool_log: Callable[[str, str], None],
        on_error: Callable[[str], None],
        on_closed: Callable[[], None],
        capture_screen_cb: Optional[Callable[[int], tuple[str, str]]] = None,
    ) -> None:
        self.config = config
        self.executor = executor
        self.on_status = on_status
        self.on_transcript = on_transcript
        self.on_tool_log = on_tool_log
        self.on_error = on_error
        self.on_closed = on_closed
        self.capture_screen_cb = capture_screen_cb

        self._stop_event = threading.Event()
        self._share_screen = bool(config.live_share_screen)
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._out_queue: "queue.Queue[Dict[str, Any]]" = queue.Queue()
        self._player = _AudioOutputPlayer()
        self._mic_stream = None
        self._user_transcript_buf: List[str] = []
        self._model_transcript_buf: List[str] = []

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def set_screen_share(self, enabled: bool) -> None:
        self._share_screen = enabled
        self.on_tool_log("live_screen", "Enabled" if enabled else "Paused")

    def start(self) -> None:
        if self.is_running():
            return
        api_key = self.config.effective_gemini_key()
        if not api_key:
            self.on_error("Gemini Live requires a Gemini API key in Settings.")
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_thread, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._player.flush()

    def interrupt(self) -> None:
        """Barge-in: immediately silence JARVIS audio output."""
        self._player.flush()
        self._model_transcript_buf.clear()
        self.on_status("LISTENING")
        self.on_tool_log("barge_in", "Speech interrupted by user")

    def send_text(self, text: str) -> None:
        """Send a typed message into the active Gemini Live session."""
        cleaned = (text or "").strip()
        if not cleaned or not self.is_running():
            return
        self._player.flush()
        self._out_queue.put(
            {
                "clientContent": {
                    "turns": [{"role": "user", "parts": [{"text": cleaned}]}],
                    "turnComplete": True,
                }
            }
        )

    def send_screen_frame(self, jpeg_b64: str) -> None:
        """Send one JPEG frame into the active Gemini Live session."""
        if not jpeg_b64 or not self.is_running():
            return
        self._out_queue.put(
            {
                "realtimeInput": {
                    "mediaChunks": [
                        {
                            "mimeType": "image/jpeg",
                            "data": jpeg_b64,
                        }
                    ]
                }
            }
        )

    def _run_thread(self) -> None:
        try:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._loop.run_until_complete(self._async_main())
        except Exception as exc:
            self.on_error(f"Gemini Live error: {exc}")
        finally:
            self._stop_mic()
            self._player.stop()
            if self._loop:
                self._loop.close()
                self._loop = None
            self.on_closed()

    def _start_mic(self) -> bool:
        try:
            import sounddevice as sd  # type: ignore

            def _mic_cb(indata, _frames, _time_info, _status):
                if self._stop_event.is_set():
                    return
                pcm = bytes(indata)
                b64 = base64.b64encode(pcm).decode("ascii")
                self._out_queue.put(
                    {
                        "realtimeInput": {
                            "mediaChunks": [
                                {
                                    "mimeType": f"audio/pcm;rate={INPUT_SAMPLE_RATE}",
                                    "data": b64,
                                }
                            ]
                        }
                    }
                )

            self._mic_stream = sd.RawInputStream(
                samplerate=INPUT_SAMPLE_RATE,
                channels=1,
                dtype="int16",
                blocksize=CHUNK_FRAMES,
                callback=_mic_cb,
            )
            self._mic_stream.start()
            return True
        except Exception as exc:
            self.on_tool_log("mic", f"Audio input unavailable (text-only Live mode): {exc}")
            return False

    def _stop_mic(self) -> None:
        if self._mic_stream is not None:
            try:
                self._mic_stream.stop()
                self._mic_stream.close()
            except Exception:
                pass
            self._mic_stream = None

    async def _async_main(self) -> None:
        try:
            import websockets  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Gemini Live requires the 'websockets' package. Install with: pip install websockets"
            ) from exc

        api_key = self.config.effective_gemini_key()
        ws_url = f"{GEMINI_LIVE_WS_URL}?key={api_key}"

        self.on_status("THINKING")
        async with websockets.connect(ws_url, max_size=16 * 1024 * 1024) as ws:
            await ws.send(json.dumps(build_live_setup_payload(self.config)))

            audio_out_ok = self._player.start()
            audio_in_ok = self._start_mic()
            if audio_out_ok and audio_in_ok:
                self.on_tool_log("gemini_live", f"Voice duplex online ({self.config.gemini_voice})")
            else:
                self.on_tool_log(
                    "gemini_live",
                    "Connected in text/vision Live mode (install 'sounddevice' for mic/speaker duplex)",
                )
            self.on_status("LISTENING")

            sender = asyncio.create_task(self._sender_loop(ws))
            receiver = asyncio.create_task(self._receiver_loop(ws))
            screen_task = asyncio.create_task(self._screen_loop())

            try:
                while not self._stop_event.is_set():
                    if sender.done() or receiver.done():
                        break
                    await asyncio.sleep(0.05)
            finally:
                for task in (sender, receiver, screen_task):
                    task.cancel()
                await asyncio.gather(sender, receiver, screen_task, return_exceptions=True)

    async def _sender_loop(self, ws) -> None:
        while not self._stop_event.is_set():
            try:
                payload = self._out_queue.get_nowait()
                await ws.send(json.dumps(payload))
            except queue.Empty:
                await asyncio.sleep(0.015)

    async def _screen_loop(self) -> None:
        interval = max(1.5, float(self.config.live_screen_interval_sec or 2.5))
        while not self._stop_event.is_set():
            await asyncio.sleep(interval)
            if self._share_screen and self.capture_screen_cb is not None:
                try:
                    b64, _summary = await asyncio.to_thread(self.capture_screen_cb, 1)
                    if b64:
                        self.send_screen_frame(b64)
                except Exception:
                    pass

    async def _receiver_loop(self, ws) -> None:
        async for raw_msg in ws:
            if self._stop_event.is_set():
                break
            if isinstance(raw_msg, bytes):
                raw_msg = raw_msg.decode("utf-8", errors="ignore")
            try:
                msg = json.loads(raw_msg)
            except json.JSONDecodeError:
                continue

            if "setupComplete" in msg:
                self.on_status("LISTENING")
                continue

            # Handle live tool calls from Gemini
            tool_call = msg.get("toolCall")
            if tool_call:
                await self._handle_tool_calls(ws, tool_call)
                continue

            server_content = msg.get("serverContent") or {}
            if server_content.get("interrupted"):
                self._player.flush()
                self._model_transcript_buf.clear()
                self.on_status("LISTENING")
                self.on_tool_log("barge_in", "Interrupted mid-sentence")
                continue

            # Incoming transcripts
            in_tr = server_content.get("inputTranscription") or {}
            if in_tr.get("text"):
                self._user_transcript_buf.append(str(in_tr["text"]))

            out_tr = server_content.get("outputTranscription") or {}
            if out_tr.get("text"):
                self._model_transcript_buf.append(str(out_tr["text"]))

            # Fallback text parts (if server emits text directly)
            model_turn = server_content.get("modelTurn") or {}
            for part in model_turn.get("parts") or []:
                if part.get("text") and not out_tr.get("text"):
                    self._model_transcript_buf.append(str(part["text"]))

            # Incoming audio chunks
            audio_chunks = parse_server_audio_chunks(msg)
            if audio_chunks:
                self.on_status("SPEAKING")
                for pcm in audio_chunks:
                    self._player.enqueue(pcm)

            if server_content.get("turnComplete"):
                if self._user_transcript_buf:
                    u_txt = "".join(self._user_transcript_buf).strip()
                    self._user_transcript_buf.clear()
                    if u_txt:
                        self.on_transcript("YOU", u_txt)
                if self._model_transcript_buf:
                    m_txt = "".join(self._model_transcript_buf).strip()
                    self._model_transcript_buf.clear()
                    if m_txt:
                        self.on_transcript("J.A.R.V.I.S.", m_txt)
                if not self._player.is_speaking():
                    self.on_status("LISTENING")

    async def _handle_tool_calls(self, ws, tool_call: Dict[str, Any]) -> None:
        responses: List[Dict[str, Any]] = []
        extra_images: List[str] = []
        for fc in tool_call.get("functionCalls") or []:
            call_id = fc.get("id", "")
            name = str(fc.get("name", ""))
            args = fc.get("args") or {}
            self.on_status("SCANNING" if name == "capture_screen" else "EXECUTING")
            self.executor.last_captured_image_b64 = None
            result = await asyncio.to_thread(self.executor.execute, name, args)
            self.on_tool_log(name, result[:200])
            if self.executor.last_captured_image_b64:
                extra_images.append(self.executor.last_captured_image_b64)
                self.executor.last_captured_image_b64 = None
            responses.append(
                {
                    "id": call_id,
                    "name": name,
                    "response": {"result": result},
                }
            )

        await ws.send(json.dumps({"toolResponse": {"functionResponses": responses}}))
        for img_b64 in extra_images:
            self.send_screen_frame(img_b64)
        self.on_status("LISTENING")
