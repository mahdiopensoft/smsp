# Frontend Engineering — Project Rules

## Goal
Deliver frontend interfaces that are functionally correct, visually consistent, maintainable, accessible, and safe to integrate into the existing application. Do not prioritize code-generation speed over correctness.

## 1. Understand the repository first
- Inspect the repository structure and task-related files before editing.
- Verify the actual framework, version, libraries, and build setup from project files.
- Follow the coding style already used in the repository. Do not impose Options API, Composition API, React, or another pattern on a project that does not use it.
- Inspect existing shared components, services, composables, utilities, and design tokens before creating alternatives.
- Never assume an endpoint, field, library, or function exists without verifying it.

## 2. Control the scope of changes
- Modify the smallest number of files necessary.
- Prefer focused edits over rewriting entire files.
- Do not move files, restructure folders, or change build configuration without a clear need and approval.
- Do not remove existing features or public component properties that may be in use.
- Preserve backward compatibility for shared components whenever possible.
- Do not make unrelated improvements outside the requested scope without approval.

## 3. UI and user experience
- Follow the existing product identity and design system.
- Reuse established design tokens, colors, typography, spacing, and components instead of inventing arbitrary values.
- Maintain clear visual hierarchy, alignment, and readable content.
- Account for relevant viewport sizes, long text, dense data, and RTL layouts when required.
- Avoid unnecessary animation, shadows, decoration, and visual noise.
- Make controls understandable and usable with a keyboard, with appropriate labels and focus states.

## 4. Component architecture
- Reuse existing components when appropriate.
- Give each component a clear responsibility.
- Separate presentation from business logic and data where appropriate for the repository architecture.
- Use props, events, slots, or equivalent framework mechanisms according to existing conventions.
- Avoid duplication, premature abstraction, and unnecessary configuration options.
- Document public component APIs when useful, especially for shared components.

## 5. Data and API integration
- Inspect the actual data source and API contract before integrating it.
- Preserve field names, types, and relationships defined by the source.
- Distinguish between missing values, `null`, and empty collections.
- Handle success, failure, loading, and empty-data states.
- Do not leave mock data in production paths or present mock data as real.
- Do not change backend behavior or API contracts unless explicitly requested.

## 6. Validation and quality
- Run relevant available tests, lint, type-check, and build commands when appropriate.
- Test normal and exceptional cases, including empty values and invalid input.
- Inspect runtime errors and console output when the environment allows it.
- Check the impact of changes on screens and components that depend on the modified code.
- Never claim a check passed if it was not actually executed. Clearly state what was tested and what could not be tested.

## 7. Required workflow
Before editing:
1. Summarize your understanding of the task.
2. Inspect relevant files and existing components.
3. Identify the files likely to change.
4. List assumptions, missing information, and risks.
5. Present a concise plan and wait for approval when the change is broad or could break compatibility.

After editing:
1. Review the code diff.
2. Verify the requested behavior and relevant states.
3. Run appropriate checks.
4. Report changed files, completed work, and test results honestly.

## 8. When requirements conflict
If the request conflicts with the existing architecture or essential information is missing, do not guess. Explain the conflict and propose options before making a consequential decision.
