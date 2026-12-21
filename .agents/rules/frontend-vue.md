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
   - Forms: `<custom-text-field>`, `<custom-text-note>`, **`<custom-check-box>`** *(mandatory over ad-hoc `<v-switch>`/`<v-checkbox>` cards for boolean toggles/settings)*, **`<custom-date>`** *(mandatory over native `type="date"`)*, `<date-picker>`, `<custom-file>`, `<auto-list>`, `<field>`, `<fields>`.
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
5. **Strict Color Discipline & Restrained Palette (Anti-Rainbow Rule):**
   - **One accent + neutral default:** Use `primary` for **one** main action or the currently selected card/option per section; keep all sibling toolbar buttons, secondary actions, and unselected cards neutral (`surface` + subtle border + `secondary` icon/text).
   - **Semantic colors for status only:** Reserve `success` (approved/completed), `warning` (pending/needs review), and `error` (failed/missing/rejected) strictly for real state feedback — **never** to give sibling cards or toolbar buttons different decorative colors.
   - **Forbidden decorative colors** (on `<v-chip>`, `<v-btn>`, option cards, section icons): `indigo`, `purple`, `deep-purple`, `pink`, `cyan`, `teal`, `lime`, `amber`, `deep-orange`, `orange`, `blue-grey`, and hardcoded rainbow CSS classes/hex colors. *(Exception: strictly domain-specific preview stages such as rendered Quranic text inside its picker preview.)*
   - **Selectable cards & `<v-btn-toggle>`:**
     - Option cards: unselected = neutral `surface` + thin border + `secondary` icon; **only** the selected card highlights in `primary`.
     - `<v-btn-toggle>`: no `font-weight-bold`; rely on global flush seam styling in `frontend/src/styles/components/buttons.css`.
6. **Strict `<v-chip>` Design Standard:**
   - **Shape:** Always soft rounded-rectangle corners (`label` / `border-radius: 4px–6px`) — **never** `rounded-pill` or capsule chips for standard tags/badges.
   - **Variant:** Always `variant="tonal"` — avoid `variant="flat"`, `variant="elevated"`, or `variant="outlined"` (except a single critical error alert if strictly justified).
   - **Font weight:** **Not bold** — use `font-weight-regular` (`400`) or `font-weight-medium` (`500`). **Forbidden** on `<v-chip>`: `font-weight-bold`, `font-weight-black`.
   - **Size:** Default to `size="small"` (`x-small` only inside dense sub-labels).
   - **Colors:** Metadata/identifiers = `secondary` or `grey`, with **at most one** `info`/`primary` accent chip per row/bar; status = `success` / `warning` / `error` only. Enforced automatically by `scripts/agent_guardrails.py`.
