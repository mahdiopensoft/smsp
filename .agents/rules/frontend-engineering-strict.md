---
trigger: glob
globs: "frontend/src/**/*.vue, frontend/src/**/*.js, frontend/src/**/*.ts"
description: "Strict Frontend Engineering, Design-System Reuse, Component Architecture, and UI Quality Rules (imported from frontend_engineering_skill_system_en + shared-project-v4)."
---

# Strict Frontend Engineering & Unified Design Rules

These rules are **mandatory** whenever designing, building, or modifying any screen or component in `frontend/src/`.

## 1. Repository & Core Component Discovery First (Never Reinvent)
Before writing any markup or code:
- Inspect neighboring screens, shared components in `shared-project-v4`, services in `frontend/src/services/**`, and actual backend API contracts.
- **Zero raw Vuetify replacements** when an approved `shared-project-v4` core component exists:
  - **Tables & Pagination:** ALWAYS use `<custom-data-table>` (never hand-build `<div>` lists, custom `<table>`, raw `<v-pagination>`, or custom search bars when listing/paginating records).
  - **Dropdowns & Selects:** ALWAYS use `<auto-list>` (never raw `<v-select>` or `<v-autocomplete>`).
  - **Text Inputs & Notes:** ALWAYS use `<custom-text-field>` / `<custom-text-note>` / `<password>` (never raw `<v-text-field>` or `<v-textarea>`).
  - **Boolean Toggles / Checkboxes:** ALWAYS use `<custom-check-box>` (never raw `<v-switch>` or `<v-checkbox>`).
  - **Dates:** ALWAYS use `<custom-date>` / `<date-picker>` (never native `type="date"`).
  - **Buttons:** ALWAYS use `<custom-btn>` with standard types (`add`, `save`, `update`, `cancel`, `del`, `show`, `refresh`, `prev`, `next`, `cancel_filter`) — never raw `<v-btn>` for standard screen/dialog/row actions.
  - **Dialogs & Confirmations:** ALWAYS use `<CustomDialog>` / `<confirm-dialog>` / `<delete-dialog>` (never raw `<v-dialog>`).
  - **Filter Containers & Tabs & Cards:** ALWAYS use `<filter-fields>`, `<custom-tab>`, `<custom-card>`, `<back-to>`.
  - **Notifications:** ALWAYS use `$alert(type, { title, message, sub_message })` (never native `alert()`/`confirm()`, never ad-hoc `<v-snackbar>`, never silent `console.error`-only failure paths).

## 2. Visual Hierarchy, Color Discipline & RTL Quality
- **Restrained palette:** Use `primary` for **one** primary action or active selection per section. Keep sibling buttons and unselected surfaces neutral (`surface` + thin subtle border + `secondary` icon/text).
- **Status semantics only:** Use `success`, `warning`, `error`, `info` strictly for real state meaning — never decorative variety or rainbow colors.
- **Strict `<v-chip>` standard:** ALWAYS `label` (rounded rectangle, never pill), ALWAYS `variant="tonal"` (never `flat`/`elevated`/`outlined`), ALWAYS `font-weight-regular` or `font-weight-medium` (never `bold`/`black`), default `size="small"` (`x-small` only for dense sub-labels).
- **Avoid visual noise:** No excessive nested cards, heavy drop shadows, decorative gradients, or redundant alerts.
- **RTL & density:** Handle Arabic RTL alignment (`<bdi dir="ltr">` for numeric ranges/codes), long text truncation, responsive breakpoints, and keyboard accessibility cleanly.

## 3. Mandatory UI States & Honest API Integration
Every screen and dialog MUST explicitly handle:
- **Initial / Loading** (no flashing wrong tab or broken empty state before initial fetch resolves)
- **Populated** (paginated server-side with `10` rows/page default matching `CustomDataTable`)
- **Empty** (clear Arabic empty state)
- **Validation** (form-level `required` rules tied to fields, not manual alert popups for missing inputs)
- **API Error / Retry** (explicit Arabic `$alert('errorData', ...)` — never swallow errors silently)
- **Disabled / In-Flight** (prevent duplicate submissions with `:loading` / `:disabled`)

## 4. Component Architecture & Strict Scope
- Keep each `.vue` / `.js` file focused and `<= 400` lines (never grow legacy files past `scripts/file_size_baseline.json`).
- Follow existing Vue/Vuetify conventions of the file being edited; never mutate props directly; keep business/API calls in `frontend/src/services/**` and pure helpers in `frontend/src/utils/**`.
- Always verify changes with `scripts/agent_guardrails.py --check-files`, `eslint`, and live HMR / `vite build` before reporting completion.
