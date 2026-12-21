---
trigger: model_decision
description: "Consult when creating or refactoring UI screens, tables, dialogs, Excel imports, notifications, DRF ViewSets, or models to reuse exact components from shared-project-v4 and OpenSoftCoreV41."
---

# Exact Core Component & Class Reuse Map

## Frontend Core (`/home/mahdi/Desktop/m/shared-project-v4`)
Registered globally in `frontend/src/main.js` via `import.meta.glob("./components/**/*.vue")` (file name → kebab-case tag):

| Purpose | Core Component / Utility | Exact Path in `shared-project-v4` |
| --- | --- | --- |
| Buttons & Cards | `<custom-btn>`, `<custom-card>` | `components/Contanment/CustomBtn.vue`, `CustomCard.vue` |
| Data Tables | `<custom-data-table>`, `<custom-data-table-with-save>`, `<custom-data-table-add-with-field>`, `<table-header>`, `<log-table>`, `<restore-table>` | `components/Display/DataTable/` |
| Modals & Confirm | `<custom-dialog>`, `<confirm-dialog>`, `<delete-dialog>`, `<alert-protected-records>`, `<alert>` | `components/dialog/` |
| Inputs & Forms | `<custom-text-field>`, `<custom-text-note>`, **`<custom-check-box>`** *(mandatory instead of raw `<v-switch>`/`<v-checkbox>` for boolean settings)*, `<custom-date>`, `<date-picker>`, `<custom-file>`, `<auto-list>`, `<field>`, `<fields>`, `<password>` | `components/FormInput/`, `components/other/Password/` |
| Navigation & Layout | `<custom-tab>`, `<drawer>`, `<back-to>` | `components/Navigation/`, `components/other/BackTo.vue` |
| Media & HTML Preview | `<custom-img>`, `<custom-image>`, `<preview-content-html>`, `<custom-quill-editor>` | `components/Images&Icon/`, `components/other/` |
| Excel Import | `<import-excel>`, `<allow-data-entery>` | `components/other/ImportExcel/` |
| Hierarchy & Feedback | `<add-to-level>`, `<add-to-level-no-check>`, `<checked>`, `<notes>`, `<not-found>`, `<error-in-server>`, `<idle-timer>` | `components/other/` |
| Core Alerts & Toast | `$alert(type, { title, message, sub_message })`, `$showAlert()`, `$showSnackBar()`, `<custom-snack-bar>` | `src/utils/Globals.js`, `components/FeedBack/CustomSnackBar.vue` |
| HTTP Client | `shared.api` (`this.$axios`) via `frontend/src/services/**` | `plugins/axios-plugin.js` |
| Error Handling | `HandelError` | `src/utils/HandelError.js` |
| Auth Store | `useAuthStore` | `src/UserManagement/stores/auth` |
| HTML Sanitization (local) | `sanitizeHtml` / `$sanitizeHtml` | `frontend/src/utils/sanitizeHtml.js` |

**Note:** Vite aliases `@/components/FormInput`, `@/components/Display`, `@/components/dialog`, and `external-components` point to `shared-project-v4`. Check there BEFORE writing any new wrapper.

## Backend Core (`OpenSoftCoreV41`)
Located at `<conda_env>/lib/python3.10/site-packages/OpenSoftCoreV41/`:

| Purpose | Class / Module | Import Path |
| --- | --- | --- |
| Soft-delete base model | `SoftDeleteModel` | `OpenSoftCoreV41.utils.abstract_models.soft_delete_model` |
| External ID model | `ex_id_model` | `OpenSoftCoreV41.utils.abstract_models.ex_id_model` |
| Standard CRUD ViewSet | `AllMVS` | `OpenSoftCoreV41.utils.model_view_set.__all__` |
| Branch-scoped queryset | `BranchMixinQuerset` | `OpenSoftCoreV41.utils.model_view_set.BranchMixinQuerset` |
| Bulk ops, filter, ordering & import | `bulk_add_update_instance`, `bulk_delete`, `import_data`, `FilterMVS`, `QuerySetForOrderingAndSearchMVS` | `OpenSoftCoreV41.utils.model_view_set.*` |
| Audit log mixin | `log_mixin` | `OpenSoftCoreV41.utils.model_view_set.log_mixin` |
| Unified errors, responses & pagination | `ResponseHandler`, `ValidationException`, `ResourceNotFoundException`, `CustomPageNumberPagination` | `OpenSoftCoreV41.utils.helpers.*`, `OpenSoftCoreV41.utils.services.*` |
| Core apps (do not duplicate) | `usermanager` (`SessionAwareJWTAuthentication`), `authentication` (Keycloak SSO), `screens`, `common` (Country/Governorate/Directorate/Region/Currency), `log`, `setting`, `platform_sync`, `advanced_chat`, `vault_core` | `OpenSoftCoreV41.<app>.*` |
| Serializer request context | `RequestContextSerializerMixin` | `backend/bank/apis/mixins.py` (project local) |

**Never edit files inside `shared-project-v4/` or `OpenSoftCoreV41/`.** Extend or compose them from inside `NewQuestionBank/`.
