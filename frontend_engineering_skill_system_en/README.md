# Frontend Engineering Skill System

A reusable, framework-agnostic set of instructions, skills, and prompts for building production-quality frontend applications with AI coding tools such as Antigravity and Cursor.

## Package contents

- `.agent/rules/frontend-engineering.md` — baseline project rules.
- `.agent/skills/` — seven focused skills, each with a `SKILL.md`.
- `prompts/` — reusable prompts for common frontend tasks.
- `WORKFLOW.md` — recommended end-to-end development workflow.
- `PROJECT_PROFILE_TEMPLATE.md` — template for documenting each project's stack and conventions.

## Installation in Antigravity

1. Extract this archive.
2. Copy the `.agent` directory into the root of your project, alongside folders such as `src` and files such as `package.json`.
3. Open the project in Antigravity.
4. Review and customize the project rules to match the actual repository.
5. Ask the agent to read the relevant skill before starting a task.

Suggested first instruction:

> Read the project rules and identify the skill relevant to my task. Inspect the repository structure, existing components, conventions, and related files before proposing changes. Show me the implementation plan and affected files. Do not modify files until I approve the plan.

## Using with Cursor

The Markdown files can also be used with Cursor:
- Add the relevant content from `.agent/rules/frontend-engineering.md` to your project's Cursor rules.
- Include the relevant skill file in the conversation context, or adapt it to the project rules supported by your Cursor version.
- Reuse the prompts in `prompts/` for recurring tasks.

Automatic skill discovery and rule-file locations can vary by tool version and configuration. If the tool does not discover a skill automatically, explicitly ask it to read the relevant `SKILL.md`.

## Important

These are general baseline standards, not a replacement for project documentation. Do not assume every project uses Vue, Vuetify, React, TypeScript, Options API, or any particular architecture. Inspect the repository and follow its existing conventions unless a change is explicitly requested.

Never claim that a test, build, or validation passed unless it was actually run.
