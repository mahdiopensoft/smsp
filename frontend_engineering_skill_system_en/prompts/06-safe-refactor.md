# Prompt: Perform a Safe Refactor

I want to refactor [file/component] for this reason: [goal].

Before implementation:
1. Understand the current behavior.
2. Find all relevant usages and dependencies.
3. Identify behavior that must remain unchanged.
4. Propose small, reviewable steps.
5. Identify required tests and a rollback approach.

Do not:
- Change the public API without approval.
- Remove existing features or used properties.
- Refactor unrelated files.
- Add dependencies without justification and approval.

Implement in small stages. Review the diff and run relevant checks after each stage.
