# K.A.U.L. — AI & Open-Source Agent Architecture Synthesis (12+ References)

K.A.U.L. (**K**eeping **A**ll **U**sers **L**azy) incorporates proven engineering patterns from 12+ leading AI and open-source agent systems:

1. **Anthropic Claude Code & Computer Use** — Plan-before-act read-only exploration, medium reasoning effort for perceptual UI tasks (no overthinking), and harness-enforced deny rules instead of bloated prompts.
2. **OpenAI Operator / CUA & Agents SDK** — Visual screenshot → action loop with automatic context compaction, structured tool calling, and MCP interoperability.
3. **DeepSeek Harness (`dsh`)** — Composable "everything-is-a-plugin" architecture, explicit trust boundaries (`read_only` / `workspace_write` / `full_access`), and fail-closed sandboxing.
4. **Google Gemini / Antigravity** — Multimodal screen-aware reasoning with live step planning, self-verification, and concise progress reporting.
5. **OpenHands** — Autonomous execute → observe → fix loop with scoped task framing and direct file/screenshot context passing.
6. **Cline** — Human-in-the-loop permission gates for risky actions alongside smooth autonomous workspace execution.
7. **Aider** — Minimal, clean context budgets and fast targeted edits.
8. **mini-swe-agent** — Stripping redundant harness bloat (benchmarks show harness design alone shifts success rate by ~20 percentage points and token cost by up to 7×).
9. **LangGraph** — Explicit stateful workflow persistence across multi-step runs.
10. **CrewAI** — Role-based structured memory separation.
11. **AutoGen** — Lightweight message-list memory with fast pruning.
12. **Qwen-Agent** — Native structured tool calling paired with plain-text JSON fallback for smaller local models (e.g., Gemma E4B / 1B–4B).

## K.A.U.L. Wake Words (Cantonese & English)
`["kaul", "高爾", "call", "koul"]`
