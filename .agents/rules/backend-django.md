---
trigger: glob
globs: "backend/**/*.py"
description: "Django/DRF/PostgreSQL production safety, SoftDeleteModel invariants, and file-size ratchet."
---

# Backend Django / DRF / OMR Rules

1. **Database integrity & concurrency:**
   - Wrap multi-step writes in `transaction.atomic()`.
   - Use `select_for_update()` for Control Lock / duplicate-seat / state-transition checks.
   - For models inheriting `SoftDeleteModel` that have DB `UNIQUE` constraints (e.g., `Submission.registration_id`), query via `Model._base_manager` when checking for conflicts so soft-deleted rows never cause unhandled `IntegrityError`.
   - Never silently fall back to a different template or exam when an explicit ID is passed.
   - Never silently continue if archiving immutable raw scans (`original_image`) fails — roll back with `STORAGE_FAILED`.
2. **Core reuse & modularity:**
   - Inherit `AllMVS` (`OpenSoftCoreV41.utils.model_view_set.__all__`) and `SoftDeleteModel` where appropriate. `AllMVS` defines `permission_classes = []` in Core, which [security_hardening.py](backend/config/security_hardening.py) patches at startup to `[IsAuthenticated]` (not `CorePermission`); explicitly set `permission_classes` (e.g., `[CorePermission]` or `[IsAuthenticated, IsControlOfficer]`) for role/screen-level access control.
   - Put business logic in `<app>/services/`; keep API views/ViewSets thin.
   - Avoid adding new code to `backend/omr/api.py` when a new module under `backend/omr/apis/` or `backend/omr/services/` fits better.
3. **Input & data validation:**
   - Validate request payloads with DRF `Serializer` and `serializer.is_valid(raise_exception=True)`; never persist raw unvalidated `request.data`.
   - Strictly validate IDs, counts, and enums from query params/body; reject invalid values with `400` rather than silently defaulting on critical flows.
4. **Unified API error format:**
   - `REST_FRAMEWORK['EXCEPTION_HANDLER']` uses `OpenSoftCoreV41.utils.helpers.custom_exception_handler.custom_exception_handler`, returning:
     `{"success": false, "message": "<Arabic>", "code": "<ERROR_CODE>", "details": ..., "hint": ...}`
   - Prefer raising Core `ServiceException` subclasses (`ValidationException`, `PermissionDeniedException`, etc.) or DRF exceptions so errors are formatted automatically.
   - When returning a manual error `Response` in `@api_view` endpoints, match the same keys (`success: False`, Arabic `message`, structured `code`) and accurate HTTP status (`400`/`401`/`403`/`404`/`409`/`422`/`500`). For standardized non-paginated success responses, prefer `ResponseHandler.success` / `created`.
5. **Pagination:**
   - Use `CustomPageNumberPagination` (`OpenSoftCoreV41.utils.classes.pagination`, set in `REST_FRAMEWORK` and `AllMVS`): query params `page` and `page_size` (`max_page_size = 100`; class default `page_size = 10`, overriding `REST_FRAMEWORK['PAGE_SIZE'] = 20`).
   - Standard paginated response shape: `{"results": [...], "pagination": {"count", "current_page", "num_pages", "page_size", "links": {"next", "previous"}}}`.
   - Always apply deterministic ordering (`.order_by(...)` or `Meta.ordering`) before paginating to prevent `UnorderedObjectListWarning`, and never return unbounded `.all()` lists on growing tables.
6. **Filtering, search & ordering:**
   - Global backends: `DjangoFilterBackend`, `SearchFilter`, `OrderingFilter` (`backend/config/settings/rest_framework_settings.py`).
   - On `AllMVS`, reuse Core's `FilterMVS` (`POST /filter/`, `POST /filter-paginate/` with `filters` + `operator`) and `QuerySetForOrderingAndSearchMVS` (`?sort_by=` validated against model `_meta`, and `?search=` controlled by `fields_4_search`).
   - Define explicit `filterset_fields` and `fields_4_search` (avoid `'__all__'` on sensitive models) and use parameterized ORM queries only — never interpolate user input into raw SQL.
7. **Schema & migrations:**
   - Whenever modifying models, run `makemigrations` and verify `makemigrations --check --dry-run`.
8. **Error handling & logging:**
   - Log exceptions with context (`logger.error` / `logger.exception`) and preserve error taxonomy (`needs_review` ≠ `processing_failed`).
   - Do not use `except Exception: pass` or bare `except:`.
9. **File size ratchet:**
   - Keep new `.py` files `<= 400` lines; do not expand files tracked in `scripts/file_size_baseline.json`.
10. **Avoid `N+1` queries:**
   - Use `select_related` / `prefetch_related` and `bulk_create` / `bulk_update` in list endpoints and batch grading loops.
