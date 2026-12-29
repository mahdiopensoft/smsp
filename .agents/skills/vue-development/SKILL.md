---
name: vue-development
description: Implement and maintain Vue applications using the conventions, version, and component patterns already present in the repository.
---

# Vue Development Standards

## Discover the project first
- Read `package.json` and configuration files to identify the actual Vue and Vuetify versions.
- Determine whether the repository uses Options API, Composition API, or both.
- Inspect folder conventions, routing, state management, and service layers.
- Do not impose a new pattern on existing files.

## Implementation rules
- Follow the repository's component definition, import, and naming conventions.
- Use props for parent-to-child data and events for child-to-parent communication according to project conventions.
- Do not mutate props directly.
- Handle `null`, `undefined`, and empty collections explicitly.
- Use computed values for derived state when appropriate.
- Use watchers only when a side effect is genuinely required.
- Organize requests and event handling according to the existing architecture.
- Do not add dependencies before checking whether the current stack already provides a suitable solution.

## Vuetify
- Verify the installed Vuetify version and supported components.
- Reuse approved custom components in the project.
- Do not replace a shared component with a raw Vuetify component without a reason.
- Follow existing theme, color, density, and sizing conventions.

## Verification
- Check available console, build, and lint results.
- Test forms, tables, dialogs, dependent lists, and other relevant interactions.
- Check unique keys in rendered lists and correct state updates.
- Do not claim the screen works without appropriate execution or verification.
