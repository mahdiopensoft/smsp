---
name: frontend-performance
description: Identify and improve frontend performance without sacrificing correctness, maintainability, or accessibility.
---

# Frontend Performance & Quality

## Principle
Measure or identify the cause before optimizing. Do not add complexity based only on an assumption that code is slow.

## Areas to inspect
- Data volume and DOM element count.
- Repeated requests or computations.
- Unnecessary re-renders.
- Expensive operations inside render functions or loops.
- Image and asset sizes.
- Unnecessary dependency loading.
- Large table and list performance.
- Leaked event listeners or timers, where applicable.

## Tables and lists
- Inspect existing pagination and virtualization capabilities.
- Avoid rendering thousands of items at once when the framework or design supports a better approach.
- Preserve sorting, filtering, selection, and data refresh behavior after optimization.
- Do not introduce virtualization if it breaks required features without a clear solution.

## Optimization rules
- Avoid premature optimization without evidence or a clear reason.
- Do not add a library before checking existing alternatives.
- Do not sacrifice accessibility or code clarity for an uncertain performance gain.
- Explain the reason and expected impact of each optimization.
- Verify that functional behavior has not changed.

## Report
Describe the issue, evidence or cause, proposed change, risks, and how the result will be verified.
