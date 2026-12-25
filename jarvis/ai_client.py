"""Multi-provider AI client with vision and tool-calling loop for J.A.R.V.I.S."""

from __future__ import annotations

import json
import uuid
from typing import Any, Callable, Dict, List, Optional

import requests

from .config import JarvisConfig
from .tools import TOOL_SCHEMAS, ToolExecutor


def _openai_tools() -> List[Dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            },
        }
        for t in TOOL_SCHEMAS
    ]


def _anthropic_tools() -> List[Dict[str, Any]]:
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["parameters"],
        }
        for t in TOOL_SCHEMAS
    ]


def _gemini_tools() -> List[Dict[str, Any]]:
    return [
        {
            "function_declarations": [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                }
                for t in TOOL_SCHEMAS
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

    def __init__(self, config: JarvisConfig) -> None:
        self.config = config

    def _build_system_prompt(self, extra_context: str = "") -> str:
        from .memory import build_context_block

        ctx_extra = extra_context or getattr(self, "_turn_extra_context", "")
        context_block = build_context_block(self.config)
        watch_block = f"\n\n{ctx_extra.strip()}" if ctx_extra and ctx_extra.strip() else ""
        agent_block = ""
        if getattr(self.config, "agent_mode", False):
            agent_block = (
                "\n\n[AGENT MODE: ACTIVE]\n"
                "You are operating in autonomous Agent Mode (like Antigravity Agent Mode). "
                "When given a multi-step goal, observe the screen yourself using capture_screen whenever needed, "
                "plan clearly, execute steps autonomously using your tools (saying politely 'Should I do that, Sir?' "
                "only when confirmation is requested), verify the result on screen, and report completion concisely."
            )
        scope_label = "FULL PC (all drives & folders)" if getattr(self.config, "full_pc_access", False) else "Mounted Workspace Folder only"
        return (
            f"{self.config.system_prompt.strip()}\n\n"
            f"{context_block}{watch_block}{agent_block}\n\n"
            f"[File Access Scope] {scope_label}\n"
            f"[THINK FIRST → OBSERVE → ACT → VERIFY]\n"
            f"1. ALWAYS think first before acting: briefly plan what could be blocking the step.\n"
            f"2. After calling `launch_app` or `open_website`, ALWAYS call `capture_screen` to SEE what actually opened!\n"
            f"3. Check for blockers BEFORE typing — for example, if Chrome shows 'Who's using Chrome?' (user/profile picker), "
            f"a cookie banner, or an unfocused search box, handle that FIRST (click the profile or ask the user which profile to pick), "
            f"then `capture_screen` again, and ONLY THEN click the input box and call `type_text` (passing `x, y` of the input box + `label`).\n"
            f"4. After typing or clicking, verify on screen with `capture_screen` if unsure whether it worked.\n\n"
            f"[Mandatory Safety Rules]\n"
            f"- NEVER send any file or message to any other human or bot (email, WhatsApp, Discord, Telegram, Slack, etc.) "
            f"without calling `send_external_action` first so the user can enter their Security Password.\n"
            f"- Deleting any file ALWAYS requires explicit confirmation via `delete_file`.\n"
            f"- Always pass descriptive `label` text to `move_mouse`, `click_mouse`, and `type_text` so the user sees what you are clicking/typing beside the blue AI cursor.\n\n"
            f"[Available Tools]\n"
            f"capture_screen, open_website, search_web, fetch_webpage, "
            f"list_files, search_files, read_file, write_file, move_file, open_file, delete_file, "
            f"save_memory, load_skill, launch_app, explorer_find_and_inspect, send_external_action, "
            f"move_mouse, click_mouse, drag_mouse, type_text, press_hotkey, scroll_screen.\n"
            f"[Tip] When the user asks to find a file in File Explorer and open its Properties (內容), "
            f"select it, or open it (e.g. '打開檔案總管找 xxx.exe 打開內容'), call explorer_find_and_inspect directly in one step."
        )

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
    ) -> str:
        """Run a full assistant turn including optional tool calls."""
        mode = self.config.effective_provider_mode()
        if not self.config.is_local_provider() and not self.config.api_key.strip():
            raise ValueError(
                "No API key configured. Click SETTINGS to paste your DeepSeek / API key, "
                "or pick Ollama / LM Studio to run a local model."
            )

        self._turn_extra_context = extra_context
        try:
            if mode == "openai":
                return self._run_openai(history, user_text, image_b64_jpeg, executor, on_status, on_tool_log)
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
    ) -> str:
        from .screen_capture import extract_text_from_jpeg_b64

        url = _normalize_openai_endpoint(self.config.normalized_base_url())
        headers = {"Content-Type": "application/json"}
        if self.config.api_key.strip():
            headers["Authorization"] = f"Bearer {self.config.api_key.strip()}"

        use_image_vision = self.config.expects_image_vision()
        messages: List[Dict[str, Any]] = [{"role": "system", "content": self._build_system_prompt()}]
        for turn in history[-max(16, int(getattr(self.config, "max_history_turns", 48))):]:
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

        tools = _openai_tools()
        is_reasoner = "reasoner" in self.config.model.lower()

        for _step in range(self.config.agent_max_steps if getattr(self.config, "agent_mode", False) else self.config.max_tool_steps):
            if on_status:
                on_status("THINKING")
            payload: Dict[str, Any] = {
                "model": self.config.model,
                "messages": messages,
                "max_tokens": self.config.max_tokens,
            }
            if not is_reasoner:
                payload["temperature"] = self.config.temperature
                payload["tools"] = tools
                payload["tool_choice"] = "auto"

            resp = requests.post(url, headers=headers, json=payload, timeout=120)
            if not resp.ok and resp.status_code in (400, 404, 422):
                err_low = resp.text.lower()
                # Fallback 1: endpoint rejected tools/function calling (common on some local models)
                if "tool" in err_low and "tools" in payload:
                    payload.pop("tools", None)
                    payload.pop("tool_choice", None)
                    resp = requests.post(url, headers=headers, json=payload, timeout=120)
                # Fallback 2: endpoint rejected image_url (text-only local model) -> retry via OCR
                if not resp.ok and use_image_vision and image_b64_jpeg and any(
                    k in resp.text.lower() for k in ("image", "vision", "multimodal", "content")
                ):
                    use_image_vision = False
                    ocr_text = extract_text_from_jpeg_b64(image_b64_jpeg)
                    if on_tool_log:
                        on_tool_log("screen_ocr", "Model rejected image_url; fell back to local OCR")
                    messages[-1] = {
                        "role": "user",
                        "content": f"{user_text}\n\n[Attached Screen Capture Analysis]\n{ocr_text}",
                    }
                    payload["messages"] = messages
                    resp = requests.post(url, headers=headers, json=payload, timeout=120)

            if not resp.ok:
                raise RuntimeError(f"HTTP {resp.status_code}: {_extract_error_message(resp)}")

            data = resp.json()
            msg = data["choices"][0]["message"]
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                return str(msg.get("content") or "").strip() or "(Empty response)"

            messages.append(msg)
            pending_screenshots: List[str] = []
            for tc in tool_calls:
                fn = tc.get("function", {})
                name = str(fn.get("name", ""))
                raw_args = fn.get("arguments") or "{}"
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except json.JSONDecodeError:
                    args = {}

                if on_status:
                    on_status("SCANNING" if name == "capture_screen" else "EXECUTING")
                executor.last_captured_image_b64 = None
                result = executor.execute(name, args)
                if on_tool_log:
                    on_tool_log(name, result[:220])
                if executor.last_captured_image_b64:
                    cap_b64 = executor.last_captured_image_b64
                    executor.last_captured_image_b64 = None
                    if use_image_vision:
                        pending_screenshots.append(cap_b64)
                    else:
                        ocr_text = extract_text_from_jpeg_b64(cap_b64)
                        if on_tool_log:
                            on_tool_log("screen_ocr", f"Extracted {len(ocr_text)} chars")
                        result = f"{result}\n\n{ocr_text}"

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id", f"call_{uuid.uuid4().hex[:8]}"),
                        "content": result,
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

        return "Reached maximum tool steps without a final answer."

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

        return "Reached maximum tool steps without a final answer."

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

        return "Reached maximum tool steps without a final answer."
