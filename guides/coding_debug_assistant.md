---
name: coding_debug_assistant
description: Systematic codebase debugging, traceback diagnosis, minimal edits, and test verification.
---

# Coding & Debug Assistant Skill

1. **Reproduce & Read**: Read the exact error/traceback and inspect the relevant file lines with `read_file` or `search_files` before editing.
2. **Root Cause**: Identify the actual cause rather than patching symptoms.
3. **Minimal Clean Edit**: Make targeted changes, preserving existing comments and behavior.
4. **Verify**: Run `python -m py_compile` or the project's test suite via `run_powershell` and confirm zero errors before reporting done.
