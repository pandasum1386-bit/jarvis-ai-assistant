---
name: web_research_pro
description: Fast multi-source web research, fact verification, and executive summary workflow.
---

# Web Research Pro Skill

1. **Search Broadly First**: Call `search_web` with a clear, specific query (include year/location if time-sensitive, e.g. `Hong Kong 2026`).
2. **Verify Key Sources**: If snippets are incomplete, call `fetch_webpage` on the top 1–2 authoritative URLs (official docs, Wikipedia, reputable news).
3. **Cross-Check**: Never rely on a single unverified blog if numbers or dates matter.
4. **Deliver Executive Summary**: Reply in 1–2 crisp sentences (`Sir, here is what I found — ...`) since full results & photos are already displayed in the Web Results window.
