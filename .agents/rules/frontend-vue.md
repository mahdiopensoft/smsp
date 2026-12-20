---
trigger: glob
globs: "frontend/src/**/*.vue, frontend/src/**/*.js, frontend/src/**/*.ts"
description: "Vue 3/Vuetify core component reuse, XSS safety, and notification rules."
---

# Frontend Vue 3 / Vuetify Rules

1. **Mandatory `shared-project-v4` core reuse:**
   - Do **not** build custom duplicates of core components already auto-registered by `frontend/src/main.js`.
   - Buttons/cards/tabs: `<custom-btn>`, `<custom-card>`, `<custom-tab>`.
   - Tables: `<custom-data-table>`, `<log-table>`, `<restore-table>`, `<table-header>`.
   - Dialogs: `<custom-dialog>`, `<confirm-dialog>`, `<delete-dialog>`, `<alert-protected-records>`.
   - Forms: `<custom-text-field>`, `<custom-text-note>`, `<custom-check-box>`, `<custom-date>`, `<date-picker>`, `<custom-file>`, `<auto-list>`, `<field>`, `<fields>`.
   - Notifications: Use Core **`$alert(type, { title, message, sub_message })`** (or `showAlert` / `showSnackBar` from `shared.Globals`).
2. **Forbidden patterns in new/modified code:**
   - No native browser `alert()`, `confirm()`, or `prompt()`.
   - No unsanitized `v-html` — always wrap with `sanitizeHtml(...)` / `$sanitizeHtml(...)` (`@/utils/sanitizeHtml`).
   - No direct `axios` calls inside `.vue` pages — route API calls through `frontend/src/services/**`.
   - No new ad-hoc `<v-snackbar>` notifications inside feature pages (use `$alert`).
   - No empty `catch {}` blocks that hide API errors from the user.
3. **File size ratchet & simplicity:**
   - New `.vue` / `.js` / `.ts` files must stay `<= 400` lines; extract dialogs, tables, and composables cleanly into sibling `components/` or `composables/`.
   - Do not grow legacy oversized `.vue` files recorded in `scripts/file_size_baseline.json`.
4. **Failure handling in UI:**
   - Always check `resp.data?.success === false`, `batch_status === 'failed'`, and `failed_count > 0` — never assume `HTTP 200` means business success.
