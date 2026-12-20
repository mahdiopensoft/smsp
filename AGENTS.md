---
description: "Project-wide architecture boundaries, core reuse map (shared-project-v4 & OpenSoftCoreV41), locked paths, and real verification commands for NewQuestionBank."
---

# NewQuestionBank — Agent Engineering Rules

## 1. Architecture & Locked Boundaries
- **Backend** (`backend/`): Django 5.2 + DRF + PostgreSQL + Celery + PyTorch/OpenCV OMR.
  - Core package (READ-ONLY, never edit): `OpenSoftCoreV41` (installed in conda env `bigmodels`).
  - Keep business logic inside `<app>/services/`, NOT inside giant views/API files.
- **Frontend** (`frontend/`): Vue 3 + Vuetify 3 + Pinia + Vite 7.
  - Shared core (READ-ONLY, never edit): `/home/mahdi/Desktop/m/shared-project-v4` (aliased as `external-components`, `@/components/FormInput`, `@/components/Display`, `@/components/dialog`).
- **Locked / Human-Approval-Only Paths:**
  - `shared-project-v4/`, `OpenSoftCoreV41/`, `.git/`, `.env*`, existing test assertions in `**/tests/**` (never delete/weaken tests to pass), `backend/migrations/**` (edit only via `makemigrations`), and dependency manifests (`package.json`, `requirements*.txt`).

## 2. Mandatory Core Reuse (Never Re-invent)
Before creating any UI component, alert, table, dialog, API helper, or base model/viewset, reuse the core:
- **Frontend global components** (auto-registered in `frontend/src/main.js` from `shared-project-v4/components/**`):
  - Actions/layout: `<custom-btn>`, `<custom-card>`, `<custom-tab>`, `<drawer>`
  - Data tables: `<custom-data-table>`, `<log-table>`, `<restore-table>`, `<table-header>`
  - Dialogs: `<custom-dialog>`, `<confirm-dialog>`, `<delete-dialog>`, `<alert-protected-records>`
  - Forms/inputs: `<custom-text-field>`, `<custom-text-note>`, `<custom-check-box>`, `<custom-date>`, `<date-picker>`, `<custom-file>`, `<auto-list>`, `<field>`, `<fields>`
  - Import/preview/media: `<import-excel>`, `<allow-data-entery>`, `<preview-content-html>`, `<custom-img>`, `<custom-image>`, `<custom-quill-editor>`
  - Notifications: **`$alert(type, { title, message, sub_message })`** / `$showAlert()` / `$showSnackBar()` (`shared.Globals`). **Do NOT** use native `alert()`, `confirm()`, `prompt()`, or ad-hoc per-page `<v-snackbar>` in new code.
  - HTTP & sanitization: Use `src/services/**` (which wraps `shared.api` / `$axios`) and `$sanitizeHtml` / `sanitizeHtml` (`frontend/src/utils/sanitizeHtml.js`) before any `v-html`.
- **Backend core** (`OpenSoftCoreV41.utils`):
  - Models: `SoftDeleteModel` (remember `_base_manager` when checking DB `UNIQUE` constraints!).
  - ViewSets: `AllMVS` (`OpenSoftCoreV41.utils.model_view_set.__all__`), plus `RequestContextSerializerMixin` in `backend/bank/apis/mixins.py`.
- Detailed map: see `.agents/rules/core-reuse.md`.

## 3. Anti-Slop & Anti-Fake Verification Rules
- **No silent failures:** Never write `except Exception: pass`, bare `except:`, or empty `catch {}`. Never return `HTTP 200` with a success message when processing failed.
- **No fake UI / stubs:** Never add fake timers/progress bars, hardcoded mock data, or `Math.random()` reference codes in production paths.
- **Minimal scope & simplicity:** Edit only files needed for the task. Do not add speculative abstraction layers or reformat untouched code.
- **File size ratchet:** New source files must stay `<= 400` lines. Legacy oversized files recorded in `scripts/file_size_baseline.json` must NOT grow.
- **Evidence before claiming done:** You are responsible for proving the change works with real command output (or `/browser` screenshot for UI changes) before finishing.

## 4. Real Verification Commands
- **Python env:** `/home/mahdi/miniconda3/envs/bigmodels/bin/python`
- **Backend check & migrations:**
  - `/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py check`
  - `/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py makemigrations --check --dry-run`
- **Backend lint (added/changed files):**
  - `/home/mahdi/miniconda3/envs/bigmodels/bin/ruff check --config backend/pyproject.toml <changed_files.py>`
- **OMR safety/security tests (targeted):**
  - `PYTHONPATH=backend /home/mahdi/miniconda3/envs/bigmodels/bin/python backend/omr/tests/test_batch_architecture_security.py`
  - `PYTHONPATH=backend /home/mahdi/miniconda3/envs/bigmodels/bin/python backend/omr/tests/test_batch_service_unification.py`
  - `PYTHONPATH=backend /home/mahdi/miniconda3/envs/bigmodels/bin/python backend/omr/tests/test_parallel_accuracy_and_safety.py`
- **Guardrails scanner:**
  - `python3 scripts/agent_guardrails.py --check-staged` (or `--check-files <paths...>`)
- **Frontend lint & build:**
  - `./frontend/node_modules/.bin/eslint --config frontend/.eslintrc.js <changed_files>`
  - `npm --prefix frontend run build`
