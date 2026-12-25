"""Auto-start Ollama server and preload the selected local model when J.A.R.V.I.S. opens."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional, Tuple
from urllib.parse import urlparse

import requests


def _ollama_root_url(base_url: str) -> str:
    """Convert OpenAI-compat URL like 'http://localhost:11434/v1' to 'http://localhost:11434'."""
    raw = (base_url or "http://localhost:11434").strip().rstrip("/")
    parsed = urlparse(raw)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return "http://localhost:11434"


def find_ollama_executable() -> Optional[str]:
    """Locate the `ollama` binary on PATH or common Windows install locations."""
    found = shutil.which("ollama")
    if found:
        return found
    if sys.platform.startswith("win"):
        candidates = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
            Path(os.environ.get("PROGRAMFILES", "")) / "Ollama" / "ollama.exe",
        ]
        for c in candidates:
            if c.exists():
                return str(c)
    return None


def is_ollama_running(base_url: str = "http://localhost:11434/v1", timeout: float = 1.5) -> bool:
    """Return True if the local Ollama HTTP API responds."""
    root = _ollama_root_url(base_url)
    try:
        resp = requests.get(f"{root}/api/tags", timeout=timeout)
        return resp.ok
    except Exception:
        return False


def start_ollama_server(
    base_url: str = "http://localhost:11434/v1",
    wait_seconds: float = 14.0,
) -> Tuple[bool, str]:
    """Start `ollama serve` silently in the background if it isn't already running."""
    if is_ollama_running(base_url):
        return True, "Ollama server is already running."

    exe = find_ollama_executable()
    if not exe:
        return (
            False,
            "Ollama executable not found. Install Ollama from https://ollama.com/download first.",
        )

    try:
        kwargs = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "stdin": subprocess.DEVNULL,
        }
        if sys.platform.startswith("win"):
            # CREATE_NO_WINDOW | DETACHED_PROCESS so no black console window flashes
            kwargs["creationflags"] = 0x08000000 | 0x00000008
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen([exe, "serve"], **kwargs)
    except Exception as exc:
        return False, f"Failed to launch Ollama server: {exc}"

    deadline = time.time() + max(2.0, float(wait_seconds))
    while time.time() < deadline:
        if is_ollama_running(base_url, timeout=1.0):
            return True, "Ollama server started automatically."
        time.sleep(0.5)

    return False, "Started Ollama process, but server did not respond in time."


def preload_ollama_model(
    base_url: str,
    model_name: str,
    keep_alive: str = "30m",
    timeout: float = 120.0,
) -> Tuple[bool, str]:
    """Warm up the selected model into RAM/VRAM via Ollama's official empty-prompt preload API."""
    model = (model_name or "").strip()
    if not model:
        return False, "No Ollama model selected."
    root = _ollama_root_url(base_url)
    try:
        resp = requests.post(
            f"{root}/api/generate",
            json={"model": model, "prompt": "", "keep_alive": keep_alive},
            timeout=timeout,
        )
        if not resp.ok:
            return False, f"Could not preload '{model}' (HTTP {resp.status_code}): {resp.text[:200]}"
        return True, f"Model '{model}' loaded and ready (keep_alive={keep_alive})."
    except Exception as exc:
        return False, f"Error preloading '{model}': {exc}"


def ensure_ollama_ready(
    base_url: str,
    model_name: str,
    on_log: Optional[Callable[[str], None]] = None,
) -> Tuple[bool, str]:
    """Start Ollama server if needed, then preload the selected model."""
    if on_log:
        on_log("Checking local Ollama server...")
    ok, msg = start_ollama_server(base_url=base_url)
    if on_log:
        on_log(msg)
    if not ok:
        return False, msg

    if model_name and model_name.strip():
        if on_log:
            on_log(f"Loading model '{model_name}' into memory...")
        ok_m, msg_m = preload_ollama_model(base_url=base_url, model_name=model_name)
        if on_log:
            on_log(msg_m)
        return ok_m, msg_m
    return True, msg
