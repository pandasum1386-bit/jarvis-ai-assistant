"""Unit tests for J.A.R.V.I.S. core modules (non-GUI)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from jarvis.ai_client import JarvisAIClient
from jarvis.config import JarvisConfig, load_config, save_config
from jarvis.tools import (
    ToolExecutor,
    resolve_safe_path,
    strip_html_to_text,
    validate_http_url,
)
from jarvis.voice import strip_markdown_for_speech


class TestConfig(unittest.TestCase):
    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = JarvisConfig(
                provider="gemini",
                api_key="test-key-123",
                base_url="https://generativelanguage.googleapis.com/v1beta",
                model="gemini-2.5-flash",
                workspace_dir="/some/dir",
            )
            cfg.add_recent_folder("/folder/a")
            cfg.add_recent_folder("/folder/b")
            cfg.add_recent_folder("/folder/a")
            save_config(cfg, cfg_path)

            loaded = load_config(cfg_path)
            self.assertEqual(loaded.provider, "gemini")
            self.assertEqual(loaded.api_key, "test-key-123")
            self.assertEqual(loaded.effective_provider_mode(), "gemini")
            import os
            self.assertEqual(loaded.recent_folders[0], os.path.abspath("/folder/a"))
            self.assertEqual(len(loaded.recent_folders), 2)

    def test_unknown_fields_ignored(self) -> None:
        cfg = JarvisConfig.from_dict({"provider": "anthropic", "unknown_future_key": 42})
        self.assertEqual(cfg.provider, "anthropic")
        self.assertEqual(cfg.effective_provider_mode(), "anthropic")


class TestToolsAndSandbox(unittest.TestCase):
    def test_validate_http_url(self) -> None:
        self.assertEqual(validate_http_url("youtube.com"), "https://youtube.com")
        self.assertEqual(validate_http_url("http://example.com/a"), "http://example.com/a")
        with self.assertRaises(ValueError):
            validate_http_url("javascript:alert(1)")
        with self.assertRaises(ValueError):
            validate_http_url("not a url")

    def test_strip_html_to_text(self) -> None:
        raw = "<html><head><style>body{color:red}</style></head><body><h1>Hello</h1><p>Stark &amp; Co</p></body></html>"
        text = strip_html_to_text(raw)
        self.assertIn("Hello", text)
        self.assertIn("Stark & Co", text)
        self.assertNotIn("color:red", text)

    def test_resolve_safe_path_blocks_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "workspace"
            ws.mkdir()
            (ws / "notes.txt").write_text("hi", encoding="utf-8")
            self.assertEqual(resolve_safe_path(str(ws), "notes.txt"), (ws / "notes.txt").resolve())
            with self.assertRaises(PermissionError):
                resolve_safe_path(str(ws), "../secret.txt")
            with self.assertRaises(PermissionError):
                resolve_safe_path("", "notes.txt")

    def test_executor_file_operations_and_confirmations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            confirm_calls = []

            def confirm_deny(title: str, _msg: str) -> bool:
                confirm_calls.append(title)
                return False

            def confirm_allow(title: str, _msg: str) -> bool:
                confirm_calls.append(title)
                return True

            exec_deny = ToolExecutor(
                get_workspace_dir=lambda: str(ws),
                capture_screen_cb=lambda m: ("AAA", f"monitor {m}"),
                confirm_cb=confirm_deny,
            )
            res = exec_deny.execute("write_file", {"path": "sub/hello.txt", "content": "Jarvis"})
            self.assertIn("CANCELLED", res)
            self.assertFalse((ws / "sub/hello.txt").exists())

            exec_allow = ToolExecutor(
                get_workspace_dir=lambda: str(ws),
                capture_screen_cb=lambda m: ("BBB", f"monitor {m}"),
                confirm_cb=confirm_allow,
            )
            res = exec_allow.execute("write_file", {"path": "sub/hello.txt", "content": "Jarvis online"})
            self.assertIn("Saved", res)
            self.assertEqual(exec_allow.execute("read_file", {"path": "sub/hello.txt"}), "Jarvis online")
            self.assertIn("sub/", exec_allow.execute("list_files", {"subpath": "."}))
            self.assertIn("sub/hello.txt", exec_allow.execute("search_files", {"query": "online", "search_content": True}))
            self.assertIn("Deleted", exec_allow.execute("delete_file", {"path": "sub/hello.txt"}))
            self.assertFalse((ws / "sub/hello.txt").exists())

    def test_executor_open_website_and_screen_capture(self) -> None:
        exec_obj = ToolExecutor(
            get_workspace_dir=lambda: "",
            capture_screen_cb=lambda m: ("BASE64DATA", f"Screen ok ({m})"),
        )
        with patch("jarvis.tools.webbrowser.open") as mock_open:
            res = exec_obj.execute("open_website", {"url": "example.com"})
            mock_open.assert_called_once_with("https://example.com", new=2)
            self.assertIn("https://example.com", res)

            res2 = exec_obj.execute("search_web", {"query": "iron man hud", "engine": "youtube"})
            self.assertIn("youtube.com/results", res2)

        cap_res = exec_obj.execute("capture_screen", {"monitor_index": 1})
        self.assertIn("Screen ok (1)", cap_res)
        self.assertEqual(exec_obj.last_captured_image_b64, "BASE64DATA")


class TestAIClient(unittest.TestCase):
    def test_openai_tool_call_loop_with_screen_capture(self) -> None:
        cfg = JarvisConfig(provider="openai", api_key="sk-test", model="gpt-4o-mini")
        client = JarvisAIClient(cfg)
        executor = ToolExecutor(
            get_workspace_dir=lambda: "",
            capture_screen_cb=lambda _m: ("IMG_B64", "Captured 1280x720"),
        )

        resp1 = MagicMock()
        resp1.ok = True
        resp1.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {"name": "capture_screen", "arguments": json.dumps({"monitor_index": 1})},
                            }
                        ],
                    }
                }
            ]
        }

        resp2 = MagicMock()
        resp2.ok = True
        resp2.json.return_value = {
            "choices": [{"message": {"role": "assistant", "content": "I see your desktop, Sir."}}]
        }

        logs = []
        with patch("jarvis.ai_client.requests.post", side_effect=[resp1, resp2]) as mock_post:
            reply = client.run_turn(
                history=[],
                user_text="What is on my screen?",
                image_b64_jpeg=None,
                executor=executor,
                on_tool_log=lambda n, r: logs.append((n, r)),
            )

        self.assertEqual(reply, "I see your desktop, Sir.")
        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(logs[0][0], "capture_screen")
        # Ensure screenshot was attached to second request
        second_payload = mock_post.call_args_list[1].kwargs["json"]
        has_image = any(
            isinstance(m.get("content"), list)
            and any(part.get("type") == "image_url" for part in m["content"])
            for m in second_payload["messages"]
        )
        self.assertTrue(has_image)


class TestVoiceHelpers(unittest.TestCase):
    def test_strip_markdown_for_speech(self) -> None:
        text = "# Status\nAll **systems** online. ```print('secret')``` See [docs](https://example.com)."
        out = strip_markdown_for_speech(text)
        self.assertNotIn("**", out)
        self.assertNotIn("print", out)
        self.assertIn("docs", out)

    def test_contains_cjk_and_choose_neural_voice(self) -> None:
        from jarvis.voice import VoiceEngine, choose_neural_voice, contains_cjk

        self.assertFalse(contains_cjk("Hello Sir, all systems online."))
        self.assertTrue(contains_cjk("你好，系統已啟動。"))
        self.assertEqual(
            choose_neural_voice("Hello Sir", default_voice="en-GB-RyanNeural", auto_lang=True),
            "en-GB-RyanNeural",
        )
        self.assertEqual(
            choose_neural_voice("你好，已經幫你打開檔案總管。", default_voice="en-GB-RyanNeural", auto_lang=True),
            "zh-HK-WanLungNeural",
        )
        self.assertEqual(
            choose_neural_voice("All systems online", default_voice="zh-HK-WanLungNeural", auto_lang=True),
            "en-GB-RyanNeural",
        )
        self.assertEqual(
            choose_neural_voice("你好，測試", default_voice="en-GB-ThomasNeural", auto_lang=False),
            "en-GB-ThomasNeural",
        )

        engine = VoiceEngine()
        engine._speaking = True
        engine.stop()
        self.assertFalse(engine.is_speaking())

        cfg = JarvisConfig(listen_enabled=False, voice_enabled=True)
        loaded = JarvisConfig.from_dict(cfg.to_dict())
        self.assertFalse(loaded.listen_enabled)
        self.assertTrue(loaded.voice_enabled)

    def test_trilingual_detection_and_segment_splitting(self) -> None:
        from jarvis.voice import choose_neural_voice, detect_speech_language, split_speech_segments

        self.assertEqual(detect_speech_language("All systems online, Sir."), "en")
        self.assertEqual(detect_speech_language("唔該，我而家幫你搵嗰個檔案。"), "yue")
        self.assertEqual(detect_speech_language("好的，我现在帮你打开文件。"), "zh")

        self.assertEqual(
            choose_neural_voice(
                "唔好意思，冇問題。",
                default_voice="en-GB-RyanNeural",
                cantonese_voice="zh-HK-WanLungNeural",
                mandarin_voice="zh-CN-YunxiNeural",
            ),
            "zh-HK-WanLungNeural",
        )
        self.assertEqual(
            choose_neural_voice(
                "你好，我现在已经完成了。",
                default_voice="en-GB-RyanNeural",
                cantonese_voice="zh-HK-WanLungNeural",
                mandarin_voice="zh-CN-YunxiNeural",
            ),
            "zh-CN-YunxiNeural",
        )

        mixed = "All systems online, Sir. 我已經幫你睇咗個檔案。 现在可以开始工作。"
        segs = split_speech_segments(
            mixed,
            english_voice="en-GB-RyanNeural",
            cantonese_voice="zh-HK-WanLungNeural",
            mandarin_voice="zh-CN-YunxiNeural",
            auto_lang=True,
        )
        self.assertEqual([v for v, _ in segs], ["en-GB-RyanNeural", "zh-HK-WanLungNeural", "zh-CN-YunxiNeural"])


class TestSecondBrainAndLive(unittest.TestCase):
    def test_memory_append_and_skills_discovery(self) -> None:
        from jarvis.memory import append_memory, build_context_block, discover_skills, load_skill_content

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wiki = root / "wiki"
            skills = root / "skills"
            (skills / "youtube_helper").mkdir(parents=True)
            wiki.mkdir()
            (skills / "youtube_helper" / "SKILL.md").write_text(
                "---\nname: youtube-helper\ndescription: Helps fill YouTube info cards\n---\n# Steps\nOpen studio.",
                encoding="utf-8",
            )
            cfg = JarvisConfig(
                workspace_dir=str(root),
                brain_wiki_dir=str(wiki),
                brain_skills_dir=str(skills),
            )
            append_memory(cfg, "User builds Iron Man style AI apps", category="profile")
            found = discover_skills(cfg)
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0][0], "youtube-helper")
            self.assertIn("Open studio.", load_skill_content(cfg, "youtube-helper"))
            ctx = build_context_block(cfg)
            self.assertIn("User builds Iron Man style AI apps", ctx)
            self.assertIn("youtube-helper", ctx)

    def test_gemini_live_setup_and_audio_parser(self) -> None:
        import base64
        from jarvis.gemini_live import build_live_setup_payload, parse_server_audio_chunks

        cfg = JarvisConfig(gemini_voice="Puck", gemini_live_model="gemini-2.5-flash-native-audio-preview-12-2025")
        setup = build_live_setup_payload(cfg)
        self.assertEqual(
            setup["setup"]["generationConfig"]["speechConfig"]["voiceConfig"]["prebuiltVoiceConfig"]["voiceName"],
            "Puck",
        )
        self.assertIn("models/", setup["setup"]["model"])

        pcm = b"\x00\x01\x02\x03"
        msg = {
            "serverContent": {
                "modelTurn": {
                    "parts": [
                        {
                            "inlineData": {
                                "mimeType": "audio/pcm;rate=24000",
                                "data": base64.b64encode(pcm).decode("ascii"),
                            }
                        }
                    ]
                }
            }
        }
        chunks = parse_server_audio_chunks(msg)
        self.assertEqual(chunks, [pcm])


class TestDeepSeekAndLocalModels(unittest.TestCase):
    def test_vision_mode_heuristics(self) -> None:
        self.assertFalse(JarvisConfig(provider="deepseek", model="deepseek-chat").expects_image_vision())
        self.assertTrue(JarvisConfig(provider="ollama", model="qwen2.5vl:7b").expects_image_vision())
        self.assertFalse(JarvisConfig(provider="ollama", model="deepseek-r1:8b").expects_image_vision())
        self.assertTrue(JarvisConfig(provider="lmstudio", model="local-model").is_local_provider())
        self.assertFalse(JarvisConfig(provider="deepseek", model="deepseek-chat").is_local_provider())

    def test_deepseek_uses_ocr_text_instead_of_image_url(self) -> None:
        cfg = JarvisConfig(provider="deepseek", api_key="sk-ds", model="deepseek-chat")
        client = JarvisAIClient(cfg)
        executor = ToolExecutor(
            get_workspace_dir=lambda: "",
            capture_screen_cb=lambda _m: ("AAAA", "Captured 1280x720"),
        )
        resp = MagicMock()
        resp.ok = True
        resp.json.return_value = {
            "choices": [{"message": {"role": "assistant", "content": "I read the invoice on your screen."}}]
        }
        with patch("jarvis.screen_capture.extract_text_from_jpeg_b64", return_value="Invoice #42 Total $99"), patch(
            "jarvis.ai_client.requests.post", return_value=resp
        ) as mock_post:
            reply = client.run_turn(
                history=[],
                user_text="Read my screen",
                image_b64_jpeg="AAAA",
                executor=executor,
            )
        self.assertIn("invoice", reply.lower())
        sent_messages = mock_post.call_args.kwargs["json"]["messages"]
        self.assertIsInstance(sent_messages[-1]["content"], str)
        self.assertIn("Invoice #42", sent_messages[-1]["content"])

    def test_list_available_local_models(self) -> None:
        cfg = JarvisConfig(provider="ollama", base_url="http://localhost:11434/v1", model="qwen2.5vl:7b")
        client = JarvisAIClient(cfg)
        resp = MagicMock()
        resp.ok = True
        resp.json.return_value = {"data": [{"id": "deepseek-r1:8b"}, {"id": "qwen2.5vl:7b"}]}
        with patch("jarvis.ai_client.requests.get", return_value=resp):
            models = client.list_available_models()
        self.assertEqual(models, ["deepseek-r1:8b", "qwen2.5vl:7b"])


class TestPersonalCompanionAndWatcher(unittest.TestCase):
    def test_personal_profile_injected_into_context(self) -> None:
        from jarvis.memory import build_context_block

        cfg = JarvisConfig(
            user_name="Tony",
            preferred_language="Cantonese (廣東話)",
            user_profile="Building a personal JARVIS AI assistant in Hong Kong.",
        )
        ctx = build_context_block(cfg)
        self.assertIn("User:Tony", ctx)
        self.assertIn("Cantonese", ctx)
        self.assertIn("Hong Kong", ctx)

    def test_screen_watcher_dedup_and_context(self) -> None:
        from jarvis.screen_watcher import ScreenWatcher, frame_diff_ratio

        self.assertEqual(frame_diff_ratio([10, 20], [10, 20]), 0.0)
        self.assertGreater(frame_diff_ratio([0, 0], [255, 255]), 0.9)

        # Simulate two identical frames followed by one different frame
        frames = [
            (b"same_bytes", "QUFB", 1280, 720),
            (b"same_bytes", "QUFB", 1280, 720),
            (b"diff_bytes", "QkJC", 1280, 720),
        ]
        sigs = [[10] * 256, [10] * 256, [220] * 256]
        idx = {"i": 0}

        def fake_cap():
            item = frames[idx["i"]]
            idx["i"] += 1
            return item

        sig_idx = {"i": 0}

        def fake_sig(_b):
            s = sigs[sig_idx["i"]]
            sig_idx["i"] += 1
            return s

        watcher = ScreenWatcher(
            should_extract_ocr=lambda: True,
            capture_fn=fake_cap,
        )
        with patch("jarvis.screen_watcher.compute_frame_signature", side_effect=fake_sig), patch(
            "jarvis.screen_watcher.get_active_window_info", return_value="Active Window: VS Code - main.py"
        ), patch("jarvis.screen_watcher.extract_text_from_jpeg_b64", return_value="def main(): pass"):
            snap1 = watcher.capture_once()
            snap2 = watcher.capture_once()
            snap3 = watcher.capture_once()

        self.assertIsNotNone(snap1)
        self.assertIsNone(snap2)  # Unchanged screen frame skipped!
        self.assertIsNotNone(snap3)
        ctx = watcher.build_watch_context(include_latest_ocr=True)
        self.assertIn("Live Screen Watch Context", ctx)
        self.assertIn("VS Code - main.py", ctx)
        self.assertIn("def main(): pass", ctx)


class TestWindowsIntegration(unittest.TestCase):
    def test_startup_command_and_config_flag(self) -> None:
        from jarvis.windows_integration import build_startup_command

        cmd = build_startup_command(executable="/usr/bin/python3", main_script="/app/main.py")
        self.assertIn("main.py", cmd)
        self.assertTrue(cmd.startswith('"'))
        cfg = JarvisConfig(launch_at_startup=True)
        self.assertTrue(JarvisConfig.from_dict(cfg.to_dict()).launch_at_startup)


class TestPCControlAndPermissions(unittest.TestCase):
    def test_app_allow_and_block_rules(self) -> None:
        from jarvis.pc_control import check_app_permission

        ok, _ = check_app_permission("chrome", allowed_raw="chrome, notepad", blocked_raw="powershell, cmd")
        self.assertTrue(ok)
        ok_blocked, reason = check_app_permission("powershell", allowed_raw="chrome, powershell", blocked_raw="powershell, cmd")
        self.assertFalse(ok_blocked)
        self.assertIn("Blocked", reason)
        ok_not_listed, _ = check_app_permission("spotify", allowed_raw="chrome, notepad", blocked_raw="cmd")
        self.assertFalse(ok_not_listed)

    def test_domain_allow_and_block_rules(self) -> None:
        from jarvis.pc_control import check_domain_permission

        ok, _ = check_domain_permission("https://www.youtube.com/watch?v=1", allowed_raw="youtube.com, github.com")
        self.assertTrue(ok)
        ok_deny, _ = check_domain_permission("https://evil.com", allowed_raw="youtube.com")
        self.assertFalse(ok_deny)
        ok_blk, _ = check_domain_permission("https://paypal.com/login", blocked_raw="paypal.com")
        self.assertFalse(ok_blk)

    def test_pc_cursor_denied_when_disabled(self) -> None:
        cfg = JarvisConfig(allow_pc_control=False, blocked_domains="paypal.com")
        ex = ToolExecutor(
            get_workspace_dir=lambda: "",
            capture_screen_cb=lambda _m: ("AA", "ok"),
            get_config=lambda: cfg,
        )
        res = ex.execute("click_mouse", {"x": 100, "y": 100})
        self.assertIn("DENIED", res)
        res_web = ex.execute("open_website", {"url": "https://paypal.com"})
        self.assertIn("DENIED", res_web)
        res_app = ex.execute("launch_app", {"app_name": "powershell"})
        self.assertIn("DENIED", res_app)


class TestOpenClawExplorerAndBlueCursor(unittest.TestCase):
    def test_find_files_fast_and_dir_aliases(self) -> None:
        from jarvis.pc_control import find_files_fast, resolve_search_directory

        self.assertTrue(resolve_search_directory("下載").endswith("Downloads"))
        self.assertTrue(resolve_search_directory("桌面").endswith("Desktop"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "tools"
            sub.mkdir()
            exe = sub / "MyHelperApp.exe"
            exe.write_bytes(b"MZ")
            hits = find_files_fast(str(root), "MyHelperApp.exe")
            self.assertEqual(len(hits), 1)
            self.assertTrue(hits[0].endswith("MyHelperApp.exe"))
            glob_hits = find_files_fast(str(root), "*.exe")
            self.assertEqual(len(glob_hits), 1)

    def test_explorer_find_and_inspect_emits_blue_cursor_steps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "demo_tool.exe"
            target.write_bytes(b"MZ")
            cfg = JarvisConfig(
                allow_pc_control=True,
                virtual_cursor_only=True,
                confirm_pc_actions=False,
                allowed_apps="explorer, chrome",
                blocked_apps="cmd, powershell",
            )
            cursor_events = []
            ex = ToolExecutor(
                get_workspace_dir=lambda: str(root),
                capture_screen_cb=lambda _m: ("AA", "ok"),
                get_config=lambda: cfg,
                on_cursor_action=lambda x, y, lbl, clk: cursor_events.append((x, y, lbl, clk)),
            )
            with patch("jarvis.pc_control.open_explorer_folder") as mock_open, patch(
                "jarvis.pc_control.open_explorer_select"
            ) as mock_sel, patch(
                "jarvis.pc_control.open_file_properties_windows", return_value=True
            ) as mock_props, patch(
                "jarvis.pc_control.get_explorer_window_rect", return_value=(100, 100, 1100, 800)
            ), patch("time.sleep"):
                res = ex.execute(
                    "explorer_find_and_inspect",
                    {"query": "demo_tool.exe", "search_dir": str(root), "action": "properties"},
                )

            mock_open.assert_called_once()
            mock_sel.assert_called_once_with(str(target))
            mock_props.assert_called_once_with(str(target))
            self.assertIn("blue AI cursor", res)
            self.assertIn("Properties", res)
            labels = " | ".join(e[2] for e in cursor_events)
            self.assertIn("檔案總管", labels)
            self.assertIn("搜尋欄", labels)
            self.assertIn("demo_tool.exe", labels)
            self.assertIn("內容", labels)


class TestAgentModeAndHardSafety(unittest.TestCase):
    def test_security_password_hashing_and_send_gate(self) -> None:
        cfg = JarvisConfig()
        self.assertFalse(cfg.has_security_password())

        ex_no_pw = ToolExecutor(
            get_workspace_dir=lambda: "",
            capture_screen_cb=lambda _m: ("AA", "ok"),
            get_config=lambda: cfg,
            password_cb=lambda _t, _m: "anything",
        )
        res_block = ex_no_pw.execute("send_external_action", {"recipient": "Alice", "message": "hi"})
        self.assertIn("BLOCKED", res_block)

        cfg.set_security_password("Stark-2026!")
        self.assertTrue(cfg.has_security_password())
        self.assertFalse(cfg.verify_security_password("wrong"))
        self.assertTrue(cfg.verify_security_password("Stark-2026!"))
        self.assertNotEqual(cfg.security_password_hash, "Stark-2026!")

        ex_wrong = ToolExecutor(
            get_workspace_dir=lambda: "",
            capture_screen_cb=lambda _m: ("AA", "ok"),
            get_config=lambda: cfg,
            password_cb=lambda _t, _m: "wrong-pass",
        )
        self.assertIn("DENIED", ex_wrong.execute("send_external_action", {"recipient": "Alice", "message": "hi"}))

        ex_ok = ToolExecutor(
            get_workspace_dir=lambda: "",
            capture_screen_cb=lambda _m: ("AA", "ok"),
            get_config=lambda: cfg,
            password_cb=lambda _t, _m: "Stark-2026!",
        )
        self.assertIn("AUTHORIZED", ex_ok.execute("send_external_action", {"recipient": "Alice", "file_path": "report.pdf"}))

    def test_delete_always_confirms_even_when_always_permit_on(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "important.txt"
            target.write_text("keep me", encoding="utf-8")
            asked = []
            cfg = JarvisConfig(
                workspace_dir=str(root),
                allow_pc_control=True,
                confirm_pc_actions=False,
                confirm_file_writes=False,
                confirm_file_deletes=False,
            )
            ex = ToolExecutor(
                get_workspace_dir=lambda: str(root),
                capture_screen_cb=lambda _m: ("AA", "ok"),
                confirm_cb=lambda title, _msg: (asked.append(title) or False),
                confirm_writes=lambda: False,
                confirm_deletes=lambda: False,
                get_config=lambda: cfg,
            )
            res = ex.execute("delete_file", {"path": "important.txt"})
            self.assertEqual(len(asked), 1)
            self.assertIn("CANCELLED", res)
            self.assertTrue(target.exists())

    def test_full_pc_scope_and_move_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ws = base / "workspace"
            other = base / "other"
            ws.mkdir()
            other.mkdir()
            src = other / "note.txt"
            dst = other / "moved_note.txt"
            src.write_text("hello world", encoding="utf-8")

            cfg_restricted = JarvisConfig(workspace_dir=str(ws), full_pc_access=False, confirm_file_writes=False)
            ex_restricted = ToolExecutor(
                get_workspace_dir=lambda: str(ws),
                capture_screen_cb=lambda _m: ("AA", "ok"),
                confirm_writes=lambda: False,
                get_config=lambda: cfg_restricted,
            )
            self.assertIn("Access denied", ex_restricted.execute("read_file", {"path": str(src)}))

            cfg_full = JarvisConfig(workspace_dir=str(ws), full_pc_access=True, confirm_file_writes=False)
            ex_full = ToolExecutor(
                get_workspace_dir=lambda: str(ws),
                capture_screen_cb=lambda _m: ("AA", "ok"),
                confirm_writes=lambda: False,
                get_config=lambda: cfg_full,
            )
            self.assertEqual(ex_full.execute("read_file", {"path": str(src)}), "hello world")
            move_res = ex_full.execute("move_file", {"src": str(src), "dst": str(dst)})
            self.assertIn("Moved", move_res)
            self.assertFalse(src.exists())
            self.assertTrue(dst.exists())

    def test_working_memory_journal_and_chat_persistence(self) -> None:
        from jarvis.memory import (
            build_context_block,
            clear_action_journal,
            clear_task_memory,
            load_chat_history,
            read_task_memory,
            record_action,
            save_chat_history,
            save_task_memory,
        )

        with tempfile.TemporaryDirectory() as tmp:
            wiki = Path(tmp) / "wiki"
            wiki.mkdir()
            cfg = JarvisConfig(brain_wiki_dir=str(wiki), memory_enabled=True)

            save_task_memory(
                cfg,
                goal="Open Google and type hi",
                completed_steps=["Opened Chrome"],
                next_step="Pick user profile then click search bar",
                notes="Chrome profile picker is currently open.",
            )
            record_action(cfg, "launch_app", "Launched chrome")
            ctx = build_context_block(cfg)
            self.assertIn("Open Google and type hi", ctx)
            self.assertIn("Pick user profile", ctx)
            self.assertIn("Launched chrome", ctx)

            clear_task_memory(cfg)
            clear_action_journal(cfg)
            self.assertEqual(read_task_memory(cfg), {})

            hist_file = Path(tmp) / "chat_history.json"
            sample = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "Hello Sir!"}]
            save_chat_history(sample, hist_file)
            self.assertEqual(load_chat_history(hist_file), sample)


class TestOllamaAutoStart(unittest.TestCase):
    def test_ensure_ollama_ready_starts_server_and_preloads_model(self) -> None:
        from jarvis.ollama_manager import _ollama_root_url, ensure_ollama_ready

        self.assertEqual(_ollama_root_url("http://localhost:11434/v1"), "http://localhost:11434")
        logs = []
        ok_resp = MagicMock()
        ok_resp.ok = True
        with patch("jarvis.ollama_manager.is_ollama_running", side_effect=[False, True]), patch(
            "jarvis.ollama_manager.find_ollama_executable", return_value="ollama"
        ), patch("jarvis.ollama_manager.subprocess.Popen") as mock_popen, patch(
            "jarvis.ollama_manager.requests.post", return_value=ok_resp
        ) as mock_post:
            ok, msg = ensure_ollama_ready(
                "http://localhost:11434/v1",
                "qwen2.5vl:7b",
                on_log=logs.append,
            )

        self.assertTrue(ok)
        mock_popen.assert_called_once()
        mock_post.assert_called_once()
        self.assertEqual(mock_post.call_args.kwargs["json"]["model"], "qwen2.5vl:7b")
        self.assertIn("ready", msg.lower())


class TestContextPruningAndSteps(unittest.TestCase):
    def test_defaults_9x_steps_and_light_prompt(self) -> None:
        cfg = JarvisConfig()
        self.assertGreaterEqual(cfg.max_tool_steps, 54)
        self.assertGreaterEqual(cfg.agent_max_steps, 90)
        client = JarvisAIClient(cfg)
        prompt = client._build_system_prompt()
        self.assertLess(len(prompt), 600)

    def test_prune_drops_old_screenshots_and_retries_on_http_400_context(self) -> None:
        cfg = JarvisConfig(provider="ollama", base_url="http://localhost:11434/v1", model="qwen2.5vl:7b")
        client = JarvisAIClient(cfg)
        msgs = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": [{"type": "text", "text": "s1"}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,AAA"}}]},
            {"role": "assistant", "content": "a1"},
            {"role": "user", "content": [{"type": "text", "text": "s2"}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,BBB"}}]},
        ]
        pruned = client._prune_openai_messages(msgs, max_chars=20_000)
        # First screenshot replaced with placeholder, latest screenshot kept!
        self.assertIsInstance(pruned[1]["content"], str)
        self.assertIn("omitted", pruned[1]["content"])
        self.assertIsInstance(pruned[3]["content"], list)

        # Simulate HTTP 400 context length error -> automatic retry succeeds
        err_resp = MagicMock()
        err_resp.ok = False
        err_resp.status_code = 400
        err_resp.text = '{"error":"the prompt is longer than the context length currently available to the model"}'
        ok_resp = MagicMock()
        ok_resp.ok = True
        ok_resp.json.return_value = {"choices": [{"message": {"role": "assistant", "content": "Recovered!"}}]}

        ex = ToolExecutor(get_workspace_dir=lambda: "", capture_screen_cb=lambda _m: ("AA", "ok"))
        long_hist = [{"role": "user", "content": "x" * 1500} for _ in range(10)]
        with patch("jarvis.ai_client.requests.post", side_effect=[err_resp, ok_resp]) as mock_post:
            reply = client.run_turn(history=long_hist, user_text="hi", image_b64_jpeg=None, executor=ex)
        self.assertEqual(reply, "Recovered!")
        self.assertEqual(mock_post.call_count, 2)


if __name__ == "__main__":
    unittest.main()
