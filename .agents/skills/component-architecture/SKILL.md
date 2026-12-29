---
name: component-architecture
description: Create, refactor, or review reusable frontend components and shared design-system components.
---

# Component Architecture

## Objective
Build focused, reusable components without breaking existing screens.

## Before creating or changing a component
1. Search for an existing component that already serves the purpose.
2. Inspect important current usages of the component.
3. Understand its existing props, events, slots, and conventions.
4. Decide whether the requirement needs a shared component or a screen-specific component.
5. Identify the impact on current consumers.

## Design rules
- Give each component a clear responsibility.
- Separate content from structure where appropriate.
- Keep customization options limited and understandable.
- Use a stable public API consistent with the repository.
- Avoid hardcoded internal data when data should be supplied by the consumer.
- Avoid passing many interdependent properties; reconsider the component boundary when necessary.
- Do not create abstractions prematurely just because reuse might happen later.

## Shared components
- Preserve existing behavior unless a change is requested.
- Do not remove a prop, event, or slot that may be in use without a compatibility plan.
- Document impactful changes.
- Test more than one real usage when possible.
- Do not create a second component under a different name before confirming that no approved component already exists.

## Acceptance criteria
- The component API is understandable.
- Existing usages continue to work.
- Relevant normal and exceptional states are covered.
- Unnecessary duplication is avoided.
- The component follows the design system.
