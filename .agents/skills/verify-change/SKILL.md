---
name: verify-change
description: >-
  Standard verification loop after modifying backend Django/DRF/OMR or frontend
  Vue 3/Vuetify code. Runs agent guardrails, Ruff/ESLint, Django checks, targeted
  tests, and reviews test diffs to prevent fake success and weakened assertions.
---

# Verify Change SOP

Run this checklist **before** telling the user a task is complete:

1. **Inspect changed files & scope:**
   - Run `git status -s` and `git diff --stat`.
   - Confirm no locked core paths (`shared-project-v4/`, `OpenSoftCoreV41/`, `.env*`) or unrelated files were edited.
   - If any file under `tests/` changed, inspect that diff FIRST to verify no `assert` was weakened, deleted, or skipped.

2. **Run deterministic guardrails scanner:**
   - `python3 scripts/agent_guardrails.py --check-files <changed_files>` (or `--check-staged` before commit).
   - Must exit `0` (no silent `except: pass`, no native `alert()`, no unsanitized `v-html`, no leaked secrets, no growth past file-size ratchet).

3. **Backend checks (when `.py` files changed):**
   - `/home/mahdi/miniconda3/envs/bigmodels/bin/ruff check --config backend/pyproject.toml <changed_py_files>`
   - `/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py check`
   - If models changed: `/home/mahdi/miniconda3/envs/bigmodels/bin/python backend/manage.py makemigrations --check --dry-run`
   - Run targeted tests matching the edited module (e.g. `test_batch_architecture_security.py`, `test_parallel_accuracy_and_safety.py`, etc.).

4. **Frontend checks (when `.vue` / `.js` / `.ts` files changed):**
   - `./frontend/node_modules/.bin/eslint --config frontend/.eslintrc.js <changed_fe_files>`
   - For layout/UI/interactive changes, verify visually in the live app via `/browser` or confirm zero console errors and HMR clean update.
   - For structural/import/config changes, run `npm --prefix frontend run build`.

5. **Report honestly:**
   - State exact commands run and real pass/fail output.
   - If anything could not be run or failed, say so explicitly — never claim "all tests passed" without running them.
