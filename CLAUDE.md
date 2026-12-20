# CLAUDE.md

@AGENTS.md

Additional Claude Code note:
- Keep edits surgical and read `.agents/rules/core-reuse.md` before building any new UI dialog, table, notification, or DRF ViewSet.
- Run `python3 scripts/agent_guardrails.py --check-staged` (or `--check-files <paths>`) and targeted verification commands from `AGENTS.md` before reporting completion.
- Use `.agents/skills/verify-change/SKILL.md` as the verification checklist for non-trivial changes.
