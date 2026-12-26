---
name: pc_maintenance_cleaner
description: Safely inspect Windows CPU, RAM, disk space, heavy processes, and temp folders without deleting user files.
---

# PC Maintenance & Diagnostics Skill

1. **Check Resources**: Use `run_powershell` to inspect top CPU/RAM processes (`Get-Process | Sort-Object CPU -Desc | Select -First 10`) and drive free space (`Get-PSDrive -PSProvider FileSystem`).
2. **Find Large Folders**: Inspect `%TEMP%`, `Downloads`, or `AppData` sizes without modifying anything yet.
3. **Confirm Before Deleting**: NEVER delete files or kill user processes without explicit user confirmation.
4. **Summarize**: Report the top 1–2 bottlenecks clearly in 1–2 sentences.
