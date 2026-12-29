---
name: ui-requirements-analysis
description: Analyze screen and UI requirements before implementation. Use when creating a screen, changing a workflow, or clarifying fields, actions, permissions, and data dependencies.
---

# UI Requirements Analysis

## Objective
Turn a brief request into clear, testable screen specifications before writing code.

## Analysis steps
1. Restate the screen's purpose and intended users.
2. Identify the entry point and the context from which the screen is opened.
3. List sections, fields, tables, buttons, and user actions.
4. For each field, identify its label, data type, source, required status, editability, validation, and relationships.
5. For each action, identify visibility conditions, enablement rules, submitted data, expected result, and success/error feedback.
6. Identify known permissions and restrictions. Do not invent permissions.
7. Define relevant UI states: initial, loading, populated, empty, validation error, API error, and disabled.
8. Identify responsive and RTL requirements where applicable.
9. List unresolved questions that block correct implementation.

## Analysis deliverables
When useful, provide a table with:
- Element
- Purpose
- Data type
- Data source
- Required?
- Editable?
- Validation rules
- Action or relationship

Then provide:
- A concise user-flow summary.
- Required APIs and what is known about them.
- Assumptions and missing information.
- Testable acceptance criteria.

## Rules
- Separate verified repository facts from assumptions.
- Never invent field names, endpoints, or business rules.
- Do not begin implementation when major ambiguity affects data or business operations.
- Do not expand the screen beyond the requested scope.
