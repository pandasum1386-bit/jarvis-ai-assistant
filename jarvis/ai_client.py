"""Multi-provider AI client with vision and tool-calling loop for J.A.R.V.I.S."""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Callable, Dict, List, Optional

import requests

from .config import JarvisConfig
from .tools import TOOL_SCHEMAS, ToolExecutor


def _compact_schema_params(params: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(params)
    props = params.get("properties")
    if isinstance(props, dict):
        slim_props: Dict[str, Any] = {}
        for k, v in props.items():
            if isinstance(v, dict):
                sv = {pk: pv for pk, pv in v.items() if pk != "description"}
                slim_props[k] = sv
            else:
                slim_props[k] = v
        out["properties"] = slim_props
    return out


def _filtered_schemas(
    harness_mode: str = "standard",
    disabled_plugins: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    from .harness import is_tool_enabled

    return [t for t in TOOL_SCHEMAS if is_tool_enabled(t["name"], harness_mode, disabled_plugins)]


# Focused core toolset for small local models (e.g. Gemma 3n E4B / 1B-4B Ollama)
# Cuts tool schema tokens by ~75% so small models think clearly and actually call tools!
_SMALL_LOCAL_CORE_TOOLS = frozenset({
    "capture_screen",
    "list_ui_buttons",
    "click_ui_button",
    "click_mouse",
    "type_text",
    "press_hotkey",
    "scroll_screen",
    "launch_app",
    "open_website",
    "search_web",
    "read_file",
    "write_file",
    "wait_seconds",
    "update_task_plan",
})


def _is_small_local_model(model_name: str, is_local: bool) -> bool:
    """Return True for small local models (e.g. gemma3n:e4b, e2b, 1b-4b, mini/tiny/phi)."""
    if not is_local:
        return False
    m = (model_name or "").lower()
    return any(tok in m for tok in ("e2b", "e4b", "gemma3n", "gemma", ":1b", ":2b", ":3b", ":4b", "1.5b", "tiny", "mini", "phi", "smollm"))


def _extract_text_tool_calls(text: str) -> List[Dict[str, Any]]:
    """Fallback parser when small local models output JSON tool calls in plain text instead of tool_calls."""
    if not text:
        return []
    decoder = json.JSONDecoder()
    objs: List[Any] = []
    for m in re.finditer(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S | re.I):
        try:
            obj, _ = decoder.raw_decode(m.group(1).strip())
            objs.append(obj)
        except Exception:
            continue
    if not objs:
        idx = 0
        while len(objs) < 3:
            m = re.search(r"\{\s*\"(?:name|tool|function)\"\s*:", text[idx:])
            if not m:
                break
            start = idx + m.start()
            try:
                obj, end = decoder.raw_decode(text, start)
                objs.append(obj)
                idx = end
            except Exception:
                idx = start + 1

    known = {t["name"] for t in TOOL_SCHEMAS}
    calls: List[Dict[str, Any]] = []
    for obj in objs[:3]:
        if not isinstance(obj, dict):
            continue
        fname = str(obj.get("name") or obj.get("tool") or obj.get("function") or "").strip()
        fargs = obj.get("arguments")
        if fargs is None:
            fargs = obj.get("args")
        if fargs is None:
            fargs = obj.get("parameters")
        if isinstance(fargs, str):
            try:
                fargs = json.loads(fargs)
            except Exception:
                fargs = {}
        if not isinstance(fargs, dict):
            fargs = {}
        if fname in known:
            calls.append({
                "id": f"txt_{uuid.uuid4().hex[:8]}",
                "type": "function",
                "function": {"name": fname, "arguments": json.dumps(fargs, ensure_ascii=False)},
            })
    return calls


def _openai_tools(
    compact: bool = False,
    harness_mode: str = "standard",
    disabled_plugins: Optional[List[str]] = None,
    small_local: bool = False,
) -> List[Dict[str, Any]]:
    schemas = _filtered_schemas(harness_mode, disabled_plugins)
    if small_local:
        schemas = [t for t in schemas if t["name"] in _SMALL_LOCAL_CORE_TOOLS]
    if not compact:
        return [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in schemas
        ]
    slim = []
    for t in schemas:
        desc = str(t["description"]).split(".")[0].strip()[:64 if small_local else 75]
        slim.append(
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": desc,
                    "parameters": _compact_schema_params(t["parameters"]),
                },
            }
        )
    return slim


def _anthropic_tools(
    harness_mode: str = "standard",
    disabled_plugins: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["parameters"],
        }
        for t in _filtered_schemas(harness_mode, disabled_plugins)
    ]


def _gemini_tools(
    harness_mode: str = "standard",
    disabled_plugins: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    return [
        {
            "function_declarations": [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                }
                for t in _filtered_schemas(harness_mode, disabled_plugins)
            ]
        }
    ]


def _normalize_openai_endpoint(base_url: str) -> str:
    url = base_url.rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    return f"{url}/chat/completions"


def _extract_error_message(resp: requests.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            if "error" in data:
                err = data["error"]
                if isinstance(err, dict):
                    return str(err.get("message") or err)
                return str(err)
            if "message" in data:
                return str(data["message"])
    except Exception:
        pass
    return resp.text[:400] or f"HTTP {resp.status_code}"


class JarvisAIClient:
    """Unified chat + vision + tool-calling client."""

    def __init__(self, config: JarvisConfig, cancel_event: Any = None) -> None:
        from .harness import HarnessTelemetry, HarnessWatchdog

        self.config = config
        self._http = requests.Session()
        self.telemetry = HarnessTelemetry()
        self.watchdog = HarnessWatchdog()
        self.session_store: Any = None
        self.on_telemetry: Optional[Callable[[str], None]] = None
        self._cancel_event = cancel_event

    MAX_TOOL_RESULT_CHARS = 2200

    def _trim_tool_result(self, text: str) -> str:
        s = str(text or "")
        if len(s) > self.MAX_TOOL_RESULT_CHARS:
            return s[: self.MAX_TOOL_RESULT_CHARS] + "\n...[trimmed]"
        return s

    def _build_system_prompt(self, extra_context: str = "") -> str:
        from .memory import build_context_block

        is_local = self.config.is_local_provider()
        ctx_extra = extra_context or getattr(self, "_turn_extra_context", "")
        context_block = build_context_block(self.config, compact=is_local)
        watch_block = f"\n{ctx_extra.strip()}" if ctx_extra and ctx_extra.strip() else ""
        scope = "FULL PC" if getattr(self.config, "full_pc_access", False) else "workspace"
        h_mode = getattr(self.config, "harness_mode", "standard")
        s_policy = getattr(self.config, "sandbox_policy", "workspace_write")
        ptc_hint = " Use run_python_ptc to batch multiple file/grep/shell steps in one call." if h_mode == "ptc" else ""
        if is_local:
            agent = " | AGENT: SEE->THINK->WONDER->DO until ALL done." if getattr(self.config, "agent_mode", False) else ""
            base = (
                f"{self.config.system_prompt.strip()[:120]}{agent}\n"
                f"Scope:{scope}|{h_mode}. NO shell/cmd unless strictly necessary; use blue cursor/keys (list_ui_buttons->click_ui_button).{ptc_hint}"
            )
        else:
            agent = (
                " | AGENT MODE: 1) Call update_task_plan FIRST with EVERY step. "
                "2) Loop SEE -> THINK -> WONDER -> DO using the blue AI cursor & keyboard like a human user "
                "(capture_screen -> list_ui_buttons -> click_ui_button -> click_mouse / type_text / press_hotkey / scroll_screen) "
                "and direct tools (launch_app, open_website, read_file, write_file). "
                "NO shell/cmd/PowerShell unless strictly necessary with zero GUI way. "
                "3) Fix & re-test any bug until done. 4) Update update_task_plan until ALL done."
                if getattr(self.config, "agent_mode", False)
                else ""
            )
            wa_note = (
                " | WA AUTO MODE ON: Open WhatsApp, click Unread, reply politely to every unreplied message, and verify checkmarks."
                if getattr(self.config, "whatsapp_auto_mode", False)
                else ""
            )
            base = (
                f"{self.config.system_prompt.strip()}{agent}{wa_note}\n"
                f"Scope:{scope}|{h_mode}/{s_policy}.{ptc_hint} NO shell/cmd unless needed; use blue cursor/keys."
            )
        style = "\nStyle: 1 short sentence, zero fluff, minimal punctuation."
        return (
            f"{base}{style}"
            f"{('\n' + context_block) if context_block else ''}"
            f"{watch_block}"
        )

    @staticmethod
    def _is_context_length_error(resp: requests.Response) -> bool:
        low = (resp.text or "").lower()
        return resp.status_code == 400 and any(
            k in low for k in ("context length", "too long", "maximum context", "token limit", "num_ctx")
        )

    @staticmethod
    def _estimate_chars(messages: List[Dict[str, Any]]) -> int:
        total = 0
        for m in messages:
            c = m.get("content")
            if isinstance(c, str):
                total += len(c)
            elif isinstance(c, list):
                for part in c:
                    if isinstance(part, dict):
                        if part.get("type") == "text":
                            total += len(str(part.get("text", "")))
                        elif part.get("type") == "image_url":
                            total += 900  # rough vision token weight
            if m.get("tool_calls"):
                total += len(json.dumps(m["tool_calls"]))
        return total

    @classmethod
    def _prune_openai_messages(
        cls,
        messages: List[Dict[str, Any]],
        max_chars: int = 12_000,
    ) -> List[Dict[str, Any]]:
        """Keep system message + latest turns within context budget and drop old screenshots."""
        if not messages:
            return messages
        system_msg = messages[0]
        rest = list(messages[1:])

        # Strip older image_url parts, keeping only the very latest screenshot message
        seen_img = False
        for i in range(len(rest) - 1, -1, -1):
            c = rest[i].get("content")
            if isinstance(c, list) and any(isinstance(p, dict) and p.get("type") == "image_url" for p in c):
                if seen_img:
                    texts = [str(p.get("text", "")) for p in c if isinstance(p, dict) and p.get("type") == "text"]
                    rest[i] = {"role": rest[i]["role"], "content": " ".join(texts) + " [older screenshot omitted]"}
                else:
                    seen_img = True

        # Drop oldest complete messages (avoid leaving orphaned tool messages at start)
        while len(rest) > 2 and cls._estimate_chars([system_msg] + rest) > max_chars:
            rest.pop(0)
            while rest and rest[0].get("role") == "tool":
                rest.pop(0)
        return [system_msg] + rest

    def list_available_models(self) -> List[str]:
        """Query the configured endpoint for available models (works with Ollama, LM Studio, DeepSeek, OpenAI)."""
        mode = self.config.effective_provider_mode()
        base = self.config.normalized_base_url()
        if mode == "openai":
            url = f"{base}/models" if not base.endswith("/models") else base
            headers = {}
            if self.config.api_key.strip():
                headers["Authorization"] = f"Bearer {self.config.api_key.strip()}"
            resp = requests.get(url, headers=headers, timeout=15)
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")
            data = resp.json()
            items = data.get("data") or data.get("models") or []
            names: List[str] = []
            for item in items:
                if isinstance(item, dict):
                    mid = item.get("id") or item.get("name")
                    if mid:
                        names.append(str(mid))
                elif isinstance(item, str):
                    names.append(item)
            return sorted(set(names))
        if mode == "gemini":
            url = f"{base}/models?key={self.config.api_key.strip()}"
            resp = requests.get(url, timeout=15)
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")
            data = resp.json()
            return sorted(
                str(m.get("name", "")).replace("models/", "")
                for m in data.get("models", [])
                if m.get("name")
            )
        return [self.config.model]

    def test_connection(self) -> str:
        """Send a lightweight ping to confirm API key, URL, and model work."""
        if not self.config.is_local_provider() and not self.config.api_key.strip():
            raise ValueError("Please enter an API key first (or select Ollama / LM Studio for local models).")

        dummy_reply = self._simple_ping()
        return f"UPLINK ONLINE ({self.config.model}): {dummy_reply[:80]}"

    def _simple_ping(self) -> str:
        mode = self.config.effective_provider_mode()
        if mode == "openai":
            url = _normalize_openai_endpoint(self.config.normalized_base_url())
            headers = {"Content-Type": "application/json"}
            if self.config.api_key.strip():
                headers["Authorization"] = f"Bearer {self.config.api_key.strip()}"
            payload = {
                "model": self.config.model,
                "messages": [{"role": "user", "content": "Reply with: ONLINE"}],
                "max_tokens": 20,
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=30)
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")
            data = resp.json()
            return str(data["choices"][0]["message"].get("content", "ONLINE")).strip()

        if mode == "anthropic":
            url = f"{self.config.normalized_base_url()}/messages"
            headers = {
                "Content-Type": "application/json",
                "x-api-key": self.config.api_key.strip(),
                "anthropic-version": "2023-06-01",
            }
            payload = {
                "model": self.config.model,
                "max_tokens": 20,
                "messages": [{"role": "user", "content": "Reply with: ONLINE"}],
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=30)
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")
            data = resp.json()
            parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
            return " ".join(parts).strip() or "ONLINE"

        # Gemini
        url = (
            f"{self.config.normalized_base_url()}/models/{self.config.model}:generateContent"
            f"?key={self.config.api_key.strip()}"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": "Reply with: ONLINE"}]}],
            "generationConfig": {"maxOutputTokens": 20},
        }
        resp = requests.post(url, json=payload, timeout=30)
        if not resp.ok:
            raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")
        data = resp.json()
        parts = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [])
        )
        return " ".join(p.get("text", "") for p in parts).strip() or "ONLINE"

    def run_turn(
        self,
        history: List[Dict[str, str]],
        user_text: str,
        image_b64_jpeg: Optional[str],
        executor: ToolExecutor,
        on_status: Optional[Callable[[str], None]] = None,
        on_tool_log: Optional[Callable[[str, str], None]] = None,
        extra_context: str = "",
        on_thinking: Optional[Callable[[str], None]] = None,
    ) -> str:
        """Run a full assistant turn including optional tool calls."""
        mode = self.config.effective_provider_mode()
        if not self.config.is_local_provider() and not self.config.api_key.strip():
            raise ValueError(
                "No API key configured. Click SETTINGS to paste your DeepSeek / API key, "
                "or pick Ollama / LM Studio to run a local model."
            )

        self._turn_extra_context = extra_context
        if getattr(executor, "reset_task_plan", None) is not None:
            executor.reset_task_plan()
        try:
            if mode == "openai":
                return self._run_openai(history, user_text, image_b64_jpeg, executor, on_status, on_tool_log, on_thinking)
            if mode == "anthropic":
                return self._run_anthropic(history, user_text, image_b64_jpeg, executor, on_status, on_tool_log)
            return self._run_gemini(history, user_text, image_b64_jpeg, executor, on_status, on_tool_log)
        finally:
            self._turn_extra_context = ""

    # ------------------------------------------------------------------
    # OpenAI / OpenAI-compatible (DeepSeek, Ollama, LM Studio, OpenRouter...)
    # ------------------------------------------------------------------
    def _run_openai(
        self,
        history: List[Dict[str, str]],
        user_text: str,
        image_b64_jpeg: Optional[str],
        executor: ToolExecutor,
        on_status: Optional[Callable[[str], None]],
        on_tool_log: Optional[Callable[[str, str], None]],
        on_thinking: Optional[Callable[[str], None]] = None,
    ) -> str:
        from .screen_capture import extract_text_from_jpeg_b64

        url = _normalize_openai_endpoint(self.config.normalized_base_url())
        headers = {"Content-Type": "application/json"}
        if self.config.api_key.strip():
            headers["Authorization"] = f"Bearer {self.config.api_key.strip()}"

        is_local = self.config.is_local_provider()
        use_image_vision = self.config.expects_image_vision()
        messages: List[Dict[str, Any]] = [{"role": "system", "content": self._build_system_prompt()}]
        hist_lim = 6 if is_local else max(16, int(getattr(self.config, "max_history_turns", 48)))
        for turn in history[-hist_lim:]:
            messages.append({"role": turn["role"], "content": turn["content"]})

        if image_b64_jpeg:
            if use_image_vision:
                user_content: Any = [
                    {"type": "text", "text": user_text},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image_b64_jpeg}"},
                    },
                ]
            else:
                if on_status:
                    on_status("SCANNING")
                ocr_text = extract_text_from_jpeg_b64(image_b64_jpeg)
                if on_tool_log:
                    on_tool_log("screen_ocr", f"Extracted {len(ocr_text)} chars for {self.config.model}")
                user_content = f"{user_text}\n\n[Attached Screen Capture Analysis]\n{ocr_text}"
        else:
            user_content = user_text
        messages.append({"role": "user", "content": user_content})

        h_mode = getattr(self.config, "harness_mode", "standard")
        disabled_plugins = getattr(self.config, "disabled_plugins", [])
        small_local = _is_small_local_model(self.config.model, is_local)
        tools = _openai_tools(
            compact=is_local,
            harness_mode=h_mode,
            disabled_plugins=disabled_plugins,
            small_local=small_local,
        )
        self.watchdog.reset()
        is_reasoner = "reasoner" in self.config.model.lower()
        is_deepseek = (self.config.provider == "deepseek") or ("deepseek.com" in url)
        is_ollama = (self.config.provider == "ollama") or (":11434" in url)
        char_budget = 3_800 if small_local else (4_500 if is_local else 20_000)
        step_limit = self.config.agent_max_steps if getattr(self.config, "agent_mode", False) else self.config.max_tool_steps
        agent_on = bool(getattr(self.config, "agent_mode", False))
        agent_nudge_cap = 6 if small_local else 20
        agent_nudges = 0
        verify_nudges = 0
        ui_actions_done = 0
        last_tool_name = ""
        recent_sigs: List[str] = []
        executed_log: List[str] = []

        for _step in range(max(1, int(step_limit))):
            if self._cancel_event is not None and self._cancel_event.is_set():
                return "Cancelled."
            if on_status:
                on_status("THINKING")
            messages = self._prune_openai_messages(messages, max_chars=char_budget)
            payload: Dict[str, Any] = {
                "model": self.config.model,
                "messages": messages,
                "max_tokens": min(int(self.config.max_tokens), 512 if small_local else (768 if is_local else (4096 if is_deepseek else 2048))),
                "stream": False,
            }
            if is_ollama:
                payload["keep_alive"] = "30m"
                payload["options"] = {"num_ctx": 8192 if small_local else 8192}
            if not is_reasoner:
                payload["temperature"] = self.config.temperature
            if tools and (not is_reasoner or is_deepseek):
                payload["tools"] = tools
                payload["tool_choice"] = "auto"

            import time as _time

            t0 = _time.perf_counter()
            resp = requests.post(url, headers=headers, json=payload, timeout=120)
            # Auto-recover from local model context-length HTTP 400 by pruning harder and retrying!
            if not resp.ok and self._is_context_length_error(resp):
                if on_tool_log:
                    on_tool_log("context_prune", "Prompt exceeded model context; compacting and retrying...")
                char_budget = max(2_600, int(char_budget * 0.55))
                messages = self._prune_openai_messages(messages, max_chars=char_budget)
                payload["messages"] = messages
                resp = requests.post(url, headers=headers, json=payload, timeout=120)

            if not resp.ok and resp.status_code in (429, 500, 502, 503, 504):
                # Step A: transient 5xx/429 retry
                if on_tool_log:
                    on_tool_log("http_retry", f"HTTP {resp.status_code}; retrying with lighter payload...")
                _time.sleep(0.55)
                resp = requests.post(url, headers=headers, json=payload, timeout=120)

            if not resp.ok and resp.status_code in (400, 404, 422, 500, 502, 503):
                err_low = resp.text.lower()
                # Step B: drop Ollama-specific options and compact prompt context on 500/400
                if resp.status_code in (500, 502, 503) or "options" in err_low or "num_ctx" in err_low:
                    payload.pop("options", None)
                    char_budget = max(2_400, int(char_budget * 0.55))
                    messages = self._prune_openai_messages(messages, max_chars=char_budget)
                    payload["messages"] = messages
                    resp = requests.post(url, headers=headers, json=payload, timeout=120)
                # Step C: endpoint rejected tools/function calling or threw 500 in tool template
                if not resp.ok and ("tool" in err_low or "reasoner" in err_low or small_local or resp.status_code == 500) and "tools" in payload:
                    if on_tool_log:
                        on_tool_log("tools_fallback", f"HTTP {resp.status_code} with tools; retrying in JSON-text mode")
                    payload.pop("tools", None)
                    payload.pop("tool_choice", None)
                    resp = requests.post(url, headers=headers, json=payload, timeout=120)
                # Step D: endpoint rejected image_url (text-only model) -> retry via OCR
                if not resp.ok and use_image_vision and image_b64_jpeg and (
                    resp.status_code == 500 or any(k in resp.text.lower() for k in ("image", "vision", "multimodal", "content"))
                ):
                    use_image_vision = False
                    ocr_text = extract_text_from_jpeg_b64(image_b64_jpeg)
                    if on_tool_log:
                        on_tool_log("screen_ocr", "Model rejected image_url; fell back to local OCR")
                    messages[-1] = {
                        "role": "user",
                        "content": f"{user_text}\n\n[Screen OCR]\n{ocr_text[:1400]}",
                    }
                    payload["messages"] = messages
                    resp = requests.post(url, headers=headers, json=payload, timeout=120)

            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")

            dt = max(0.01, _time.perf_counter() - t0)
            data = resp.json()
            usage = data.get("usage") or {}
            p_tok = int(usage.get("prompt_tokens") or 0)
            c_tok = int(usage.get("completion_tokens") or 0)
            cached = int(
                usage.get("prompt_cache_hit_tokens")
                or (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
                or 0
            )
            self.telemetry.record(p_tok, c_tok, cached, dt)
            if self.on_telemetry is not None:
                try:
                    self.on_telemetry(self.telemetry.format_summary())
                except Exception:
                    pass
            msg = dict(data["choices"][0]["message"])
            if msg.get("content") is None:
                msg["content"] = ""
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls and msg.get("content"):
                # Small local models (like Gemma E4B) sometimes output JSON tool calls as plain text
                parsed_txt_calls = _extract_text_tool_calls(str(msg.get("content") or ""))
                if parsed_txt_calls:
                    tool_calls = parsed_txt_calls
                    msg["tool_calls"] = tool_calls
            if on_thinking is not None:
                thought_raw = str(msg.get("reasoning_content") or "").strip()
                if not thought_raw:
                    m_th = re.search(r"(?is)<think>(.*?)</think>", str(msg.get("content") or ""))
                    if m_th:
                        thought_raw = m_th.group(1).strip()
                    elif tool_calls and msg.get("content"):
                        thought_raw = str(msg.get("content") or "").strip()
                if thought_raw:
                    try:
                        on_thinking(f"🧠 {thought_raw[:180]}")
                    except Exception:
                        pass
            if not tool_calls:
                raw_reply = str(msg.get("content") or "").strip()
                clean_reply = re.sub(r"(?is)<think>.*?</think>", "", raw_reply).strip() or raw_reply
                reply_low = clean_reply.lower()
                has_plan = bool(getattr(executor, "current_task_steps", []))
                has_unfinished = getattr(executor, "has_unfinished_tasks", lambda: False)()
                asks_to_continue = any(
                    k in reply_low
                    for k in (
                        "would you like me to",
                        "shall i",
                        "can i proceed",
                        "can i do",
                        "want me to continue",
                        "next step",
                        "let me know if you want",
                        "do you want me to",
                        "say go",
                        "ready when you",
                        "未完成",
                        "下一步",
                        "你話一聲",
                        "話一聲",
                        "進度報告",
                        "收尾",
                        "待完成",
                        "尚未",
                        "要我繼續",
                        "繼續嗎",
                        "是否繼續",
                        "「go」",
                        "'go'",
                    )
                )
                if agent_on and not has_plan and agent_nudges < agent_nudge_cap:
                    agent_nudges += 1
                    if on_thinking:
                        on_thinking("🧠 Planning all steps & inspecting screen buttons...")
                    messages.append(msg)
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "[AGENT LOOP — PLAN & ACT]\n"
                                f"Goal: {user_text}\n"
                                "Call update_task_plan first, then call list_ui_buttons (or capture_screen) to see exact button names. "
                                "Use click_ui_button(name) to click accurately without guessing pixels."
                            ),
                        }
                    )
                    continue
                if agent_on and (has_unfinished or asks_to_continue) and agent_nudges < agent_nudge_cap:
                    agent_nudges += 1
                    if on_thinking:
                        on_thinking("🧠 Continuing unfinished steps autonomously...")
                    reminder = executor.format_task_reminder()
                    messages.append(msg)
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "[AGENT LOOP — SEE, THINK, ACT, VERIFY]\n"
                                f"{reminder}\n"
                                "Do NOT ask the user to say 'go'. "
                                "1) Call list_ui_buttons or capture_screen to inspect real buttons. "
                                "2) Call click_ui_button(name), type_text, or press_hotkey. "
                                "3) Update update_task_plan until ALL steps are 'done'."
                            ),
                        }
                    )
                    continue
                if agent_on and verify_nudges < 1:
                    verify_nudges += 1
                    if on_thinking:
                        on_thinking("🔍 Fact-checking & verifying everything before finishing...")
                    messages.append(msg)
                    check_hint = (
                        "Call capture_screen right now to SEE the screen and verify EVERY part of the goal is actually completed "
                        "(e.g. app opened, new file opened, code typed/saved/run with no errors)."
                        if ui_actions_done > 0
                        else "Verify your code/files/facts using tools (read_file, run_shell, grep_search, or search_web) "
                        "to confirm zero mistakes, zero bugs, and 100% factual accuracy."
                    )
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "[FINAL FACT-CHECK & SELF-CORRECTION]\n"
                                f"Original goal: {user_text}\n"
                                f"Draft reply to verify: {clean_reply[:400]}\n"
                                f"{check_hint}\n"
                                "If anything is wrong, incomplete, or unverified, fix it right now before giving your final reply."
                            ),
                        }
                    )
                    continue
                return clean_reply or "(Empty response)"

            messages.append(msg)
            pending_screenshots: List[str] = []
            break_loop = False
            for tc in tool_calls:
                fn = tc.get("function", {})
                name = str(fn.get("name", ""))
                raw_args = fn.get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except json.JSONDecodeError:
                    args = {}

                sig = f"{name}:{json.dumps(args, sort_keys=True, ensure_ascii=False)}"
                recent_sigs.append(sig)
                if len(recent_sigs) > 10:
                    recent_sigs.pop(0)
                repeat_count = recent_sigs.count(sig)

                if on_status:
                    on_status("SCANNING" if name == "capture_screen" else "EXECUTING")
                if on_thinking is not None:
                    try:
                        brief = ", ".join(f"{k}={str(v)[:32]}" for k, v in list(args.items())[:2])
                        on_thinking(f"⚡ Doing: {name}({brief})")
                    except Exception:
                        pass
                executor.last_captured_image_b64 = None
                _t_tool = _time.perf_counter()
                result = executor.execute(name, args)
                _tool_ms = int((_time.perf_counter() - _t_tool) * 1000)
                last_tool_name = name
                if name in ("click_mouse", "type_text", "press_hotkey", "launch_app", "drag_mouse", "scroll_screen"):
                    ui_actions_done += 1
                executed_log.append(f"{name}: {result[:140]}")
                if on_tool_log:
                    on_tool_log(name, result[:220])
                if self.session_store is not None and getattr(self.config, "active_session_id", ""):
                    try:
                        self.session_store.append_event(
                            self.config.active_session_id,
                            "tool",
                            "tool",
                            f"{name} ({_tool_ms}ms)",
                            tool_name=name,
                            tool_args=args,
                            tool_result=result,
                            duration_ms=_tool_ms,
                        )
                    except Exception:
                        pass
                wd_hint = self.watchdog.observe(name, args, result)
                if wd_hint:
                    result = f"{result}\n\n{wd_hint}"
                if agent_on and any(
                    k in (result or "").lower()
                    for k in ("traceback", "syntaxerror", "nameerror", "typeerror", "exit code: 1", "exit code: 2", "error:")
                ):
                    if on_thinking:
                        on_thinking(f"🔧 Bug detected in {name} — diagnosing & fixing...")
                    result += (
                        "\n\n[AUTO-DEBUG & FIX]\n"
                        "An error/bug was detected above. Diagnose the root cause, fix the code/action yourself, "
                        "and re-run/verify until it passes with zero errors."
                    )
                if executor.last_captured_image_b64:
                    cap_b64 = executor.last_captured_image_b64
                    executor.last_captured_image_b64 = None
                    if use_image_vision:
                        pending_screenshots.append(cap_b64)
                    else:
                        ocr_text = extract_text_from_jpeg_b64(cap_b64)
                        if on_tool_log:
                            on_tool_log("screen_ocr", f"Extracted {len(ocr_text)} chars")
                        result = f"{result}\n\n{ocr_text[:1400]}"

                if repeat_count >= 4:
                    break_loop = True
                elif repeat_count >= 3:
                    result += (
                        "\n\n[SYSTEM NOTE: You already ran this exact action 3+ times recently. "
                        "Do NOT repeat it again. Either try a different approach or give the user a clear final answer now.]"
                    )

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id", f"call_{uuid.uuid4().hex[:8]}"),
                        "content": self._trim_tool_result(result),
                    }
                )

            if agent_on and getattr(executor, "has_unfinished_tasks", lambda: False)():
                rem = executor.format_task_reminder()
                if rem:
                    messages.append(
                        {
                            "role": "user",
                            "content": f"[TASK BAR REMINDER]\n{rem}\nKeep going until all steps are [DONE], updating update_task_plan as you progress.",
                        }
                    )

            if pending_screenshots:
                # Attach captured screen image(s) as a follow-up user vision message
                content_parts: List[Dict[str, Any]] = [
                    {"type": "text", "text": "Here is the screenshot captured by capture_screen."}
                ]
                for img_b64 in pending_screenshots:
                    content_parts.append(
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"},
                        }
                    )
                messages.append({"role": "user", "content": content_parts})

            if break_loop:
                break

        # Force one final tool-free wrap-up turn so JARVIS never says "Reached maximum tool steps..."
        try:
            if on_status:
                on_status("THINKING")
            wrap_messages = self._prune_openai_messages(messages, max_chars=char_budget)
            wrap_messages.append(
                {
                    "role": "user",
                    "content": (
                        "Provide your final answer to the user now based on the actions and results above. "
                        "Be concise and direct; do not mention tool step limits."
                    ),
                }
            )
            wrap_payload: Dict[str, Any] = {
                "model": self.config.model,
                "messages": wrap_messages,
                "max_tokens": self.config.max_tokens,
            }
            if is_ollama:
                wrap_payload["keep_alive"] = "20m"
            if not is_reasoner:
                wrap_payload["temperature"] = self.config.temperature
            wresp = requests.post(url, headers=headers, json=wrap_payload, timeout=90)
            if wresp.ok:
                wtext = str(wresp.json()["choices"][0]["message"].get("content") or "").strip()
                if wtext:
                    return wtext
        except Exception:
            pass
        if executed_log:
            return "Completed actions:\n- " + "\n- ".join(executed_log[-5:])
        return "Done."

    # ------------------------------------------------------------------
    # Anthropic Claude Messages API
    # ------------------------------------------------------------------
    def _run_anthropic(
        self,
        history: List[Dict[str, str]],
        user_text: str,
        image_b64_jpeg: Optional[str],
        executor: ToolExecutor,
        on_status: Optional[Callable[[str], None]],
        on_tool_log: Optional[Callable[[str, str], None]],
    ) -> str:
        url = f"{self.config.normalized_base_url()}/messages"
        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.config.api_key.strip(),
            "anthropic-version": "2023-06-01",
        }
        messages: List[Dict[str, Any]] = [
            {"role": turn["role"], "content": turn["content"]} for turn in history[-max(16, int(getattr(self.config, "max_history_turns", 48))):]
        ]
        user_blocks: List[Dict[str, Any]] = []
        if image_b64_jpeg:
            user_blocks.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/jpeg",
                        "data": image_b64_jpeg,
                    },
                }
            )
        user_blocks.append({"type": "text", "text": user_text})
        messages.append({"role": "user", "content": user_blocks})

        tools = _anthropic_tools()
        for _step in range(self.config.agent_max_steps if getattr(self.config, "agent_mode", False) else self.config.max_tool_steps):
            if self._cancel_event is not None and self._cancel_event.is_set():
                return "Cancelled."
            if on_status:
                on_status("THINKING")
            payload = {
                "model": self.config.model,
                "system": self._build_system_prompt(),
                "messages": messages,
                "tools": tools,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=90)
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")

            data = resp.json()
            blocks = data.get("content", [])
            tool_uses = [b for b in blocks if b.get("type") == "tool_use"]
            if not tool_uses:
                texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
                return "\n".join(texts).strip() or "(Empty response)"

            messages.append({"role": "assistant", "content": blocks})
            tool_results: List[Dict[str, Any]] = []
            for tu in tool_uses:
                name = str(tu.get("name", ""))
                args = tu.get("input") or {}
                if on_status:
                    on_status("SCANNING" if name == "capture_screen" else "EXECUTING")
                executor.last_captured_image_b64 = None
                result = executor.execute(name, args)
                if on_tool_log:
                    on_tool_log(name, result[:220])
                if executor.last_captured_image_b64:
                    img_b64 = executor.last_captured_image_b64
                    executor.last_captured_image_b64 = None
                    content_payload: Any = [
                        {"type": "text", "text": result},
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": img_b64,
                            },
                        },
                    ]
                else:
                    content_payload = result

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu.get("id", ""),
                        "content": content_payload,
                    }
                )
            messages.append({"role": "user", "content": tool_results})

        # Final tool-free wrap-up turn so JARVIS never outputs a max-steps error
        try:
            if on_status:
                on_status("THINKING")
            messages.append(
                {
                    "role": "user",
                    "content": "Give your final answer now in 1-2 short sentences, like: Sir, here is what I found — brief note.",
                }
            )
            wresp = requests.post(
                url,
                headers=headers,
                json={
                    "model": self.config.model,
                    "system": self._build_system_prompt(),
                    "messages": messages,
                    "temperature": self.config.temperature,
                    "max_tokens": self.config.max_tokens,
                },
                timeout=90,
            )
            if wresp.ok:
                texts = [b.get("text", "") for b in wresp.json().get("content", []) if b.get("type") == "text"]
                out = "\n".join(texts).strip()
                if out:
                    return out
        except Exception:
            pass
        return "Done."

    # ------------------------------------------------------------------
    # Google Gemini REST API
    # ------------------------------------------------------------------
    def _run_gemini(
        self,
        history: List[Dict[str, str]],
        user_text: str,
        image_b64_jpeg: Optional[str],
        executor: ToolExecutor,
        on_status: Optional[Callable[[str], None]],
        on_tool_log: Optional[Callable[[str, str], None]],
    ) -> str:
        url = (
            f"{self.config.normalized_base_url()}/models/{self.config.model}:generateContent"
            f"?key={self.config.api_key.strip()}"
        )
        contents: List[Dict[str, Any]] = []
        for turn in history[-max(16, int(getattr(self.config, "max_history_turns", 48))):]:
            role = "model" if turn["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": turn["content"]}]})

        user_parts: List[Dict[str, Any]] = [{"text": user_text}]
        if image_b64_jpeg:
            user_parts.append(
                {
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": image_b64_jpeg,
                    }
                }
            )
        contents.append({"role": "user", "parts": user_parts})

        tools = _gemini_tools()
        for _step in range(self.config.agent_max_steps if getattr(self.config, "agent_mode", False) else self.config.max_tool_steps):
            if self._cancel_event is not None and self._cancel_event.is_set():
                return "Cancelled."
            if on_status:
                on_status("THINKING")
            payload = {
                "system_instruction": {"parts": [{"text": self._build_system_prompt()}]},
                "contents": contents,
                "tools": tools,
                "generationConfig": {
                    "temperature": self.config.temperature,
                    "maxOutputTokens": self.config.max_tokens,
                },
            }
            resp = requests.post(url, json=payload, timeout=90)
            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")

            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError("Gemini returned no candidates.")
            content_obj = candidates[0].get("content") or {}
            parts = content_obj.get("parts") or []
            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not fn_calls:
                texts = [p.get("text", "") for p in parts if "text" in p]
                return "\n".join(texts).strip() or "(Empty response)"

            contents.append({"role": "model", "parts": parts})
            response_parts: List[Dict[str, Any]] = []
            extra_images: List[str] = []
            for fc in fn_calls:
                name = str(fc.get("name", ""))
                args = fc.get("args") or {}
                if on_status:
                    on_status("SCANNING" if name == "capture_screen" else "EXECUTING")
                executor.last_captured_image_b64 = None
                result = executor.execute(name, args)
                if on_tool_log:
                    on_tool_log(name, result[:220])
                if executor.last_captured_image_b64:
                    extra_images.append(executor.last_captured_image_b64)
                    executor.last_captured_image_b64 = None
                response_parts.append(
                    {
                        "functionResponse": {
                            "name": name,
                            "response": {"result": result},
                        }
                    }
                )
            for img_b64 in extra_images:
                response_parts.append(
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": img_b64,
                        }
                    }
                )
            contents.append({"role": "user", "parts": response_parts})

        # Final tool-free wrap-up turn so JARVIS never outputs a max-steps error
        try:
            if on_status:
                on_status("THINKING")
            contents.append(
                {
                    "role": "user",
                    "parts": [{"text": "Give your final answer now in 1-2 short sentences, like: Sir, here is what I found — brief note."}],
                }
            )
            wresp = requests.post(
                url,
                json={
                    "system_instruction": {"parts": [{"text": self._build_system_prompt()}]},
                    "contents": contents,
                    "generationConfig": {
                        "temperature": self.config.temperature,
                        "maxOutputTokens": self.config.max_tokens,
                    },
                },
                timeout=90,
            )
            if wresp.ok:
                cands = wresp.json().get("candidates") or []
                if cands:
                    wparts = (cands[0].get("content") or {}).get("parts") or []
                    out = "\n".join(p.get("text", "") for p in wparts if "text" in p).strip()
                    if out:
                        return out
        except Exception:
            pass
        return "Done."
