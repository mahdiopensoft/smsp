---
name: api-integration
description: Connect frontend screens to backend APIs, inspect request and response contracts, and handle loading, validation, and errors.
---

# API Integration

## Inspect the contract
Before implementing integration, inspect available sources:
- API service or client files.
- Endpoint documentation or schemas.
- Real response examples or available network payloads.
- Models and types used by the project.

Identify:
- URL and HTTP method.
- Query parameters.
- Request body.
- Response structure.
- Required and optional fields.
- Data types and relationships.
- Backend error format.

## Implementation
- Use the existing API layer instead of duplicating connection configuration.
- Preserve field names defined by the contract.
- Do not convert data types arbitrarily.
- Do not assume a response is always an array or object; verify its structure.
- Handle success, failure, loading, and empty-data states.
- Prevent duplicate submissions when appropriate.
- Show understandable error messages without exposing sensitive internal details.
- Refresh or update the UI after create, update, and delete operations according to project conventions.

## Validation
- Implement agreed frontend validation rules.
- Do not treat frontend validation as a replacement for backend validation.
- Do not invent undocumented business rules.
- Distinguish required fields from fields that allow empty values.

## When information is missing
Do not invent an endpoint or field. State what is known and what is missing, then request the API contract or a real response example before integration.
