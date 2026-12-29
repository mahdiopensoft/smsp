# Prompt: Integrate a Screen with an API

Task: Connect [screen name] to [endpoint, if known].

Read the `api-integration` skill and the skill for the actual framework.

First inspect the real API contract:
- Endpoint and method.
- Query parameters.
- Request body.
- Response structure.
- Field names and data types.
- Relationships.
- Error format.

If the contract or a reliable response example is unavailable, stop and identify the missing information. Do not invent it.

After verification:
- Use the existing API layer.
- Map fields accurately.
- Add loading, empty, error, and success states.
- Apply documented validation.
- Prevent duplicate submissions when appropriate.
- Test success and failure scenarios.

Do not modify the backend or API contract unless explicitly requested.
