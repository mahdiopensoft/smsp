# Standard Frontend Development Workflow

Use this workflow for every medium or large screen or feature.

## 1. Requirements analysis
Establish:
- What is the screen's purpose?
- Who uses it?
- What data is required?
- What operations are available?
- What states and permissions apply?
- What are the acceptance criteria?

## 2. Repository discovery
- Find similar screens.
- Inspect shared components.
- Inspect APIs, services, and types.
- Identify files likely to be affected.

## 3. Planning
Ask the AI tool to present an implementation plan, affected files, and risks. Do not allow broad changes before approval.

## 4. Build the UI
Start with structure and layout, then apply the design system. Use clearly identified temporary mock data only when needed for visual development. Never mix mock data into production paths.

## 5. Add behavior and integration
Implement interactions, validation, and API integration after verifying the API contract.

## 6. Cover UI states
Check relevant states:
- Initial
- Loading
- Populated
- Empty
- Validation Error
- API Error
- Disabled
- Success / Confirmation, when applicable

## 7. Test and review
- Run available tests and checks.
- Verify responsive behavior and RTL when applicable.
- Review the diff and affected consumers.
- Confirm that existing behavior has not been removed.

## 8. Handoff
Request a report containing:
- What was implemented.
- Files changed.
- Components reused.
- Tests run and their results.
- What could not be tested.
- Remaining questions or known limitations.

## Important rule
Small tasks may use a shorter process, but do not skip repository inspection or impact review when shared components, API contracts, or business logic are involved.
