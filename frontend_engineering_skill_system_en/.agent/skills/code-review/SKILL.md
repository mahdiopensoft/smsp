---
name: code-review
description: Review frontend changes for correctness, maintainability, regressions, accessibility, and performance before merging.
---

# Code Review & Safe Modification

## Review context first
- Read the task and its acceptance criteria.
- Inspect the code diff rather than reviewing changed files in isolation.
- Read relevant surrounding code, call sites, and consumers.
- Separate confirmed defects from optional improvements.

## Review checklist

### Correctness
- Does the implementation satisfy the requested behavior?
- Are null values and unexpected responses handled?
- Are there race conditions or duplicate submissions?

### Compatibility
- Has a shared component's public API changed?
- Do other screens depend on the changed behavior?
- Are field names and API contracts preserved?

### Maintainability
- Is the code understandable?
- Is there unnecessary duplication or complexity?
- Is the separation of presentation and logic appropriate?

### UI and accessibility
- Is the interface responsive?
- Are focus, error, and loading states clear?
- Are labels and keyboard navigation appropriate?

### Performance
- Have unnecessary operations or dependencies been introduced?
- Does the screen handle large data sets appropriately?

## Review report format
Classify findings as:
1. Critical — blocks merging.
2. Important — should be fixed before merging.
3. Minor — non-blocking improvement.
4. Optional — future suggestion.

For each finding, include the file/location, reason, impact, and recommended fix.

Do not modify code during review unless explicitly asked to fix it. Never report checks that were not actually run.
