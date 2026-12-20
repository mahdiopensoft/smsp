---
trigger: always_on
description: "Prevent silent fallbacks, fake success responses, weakened tests, and unverified claims."
---

# Anti-Fake Verification & Honest Failure Policy

1. **Fail loudly and explicitly:**
   - Never catch broad exceptions and swallow them (`except Exception: pass`, `except: pass`, `catch {}`).
   - Return structured error codes and clear Arabic/user-facing messages when processing, AI models, storage, or DB operations fail.
   - Never return `HTTP 200` with a success message (e.g., `"اكتملت المعالجة"`) when `failed_count > 0` or `batch_status == "failed"`.
2. **Never fabricate progress, data, or IDs:**
   - Progress bars must reflect real server events (e.g., `/api/omr/batch-progress/<token>/`), never `setInterval` fakes.
   - Official record/reference codes (e.g., `DIS-YYYYMMDD-XXXX`) must be generated and persisted on the server inside PostgreSQL, never `Math.random()` / `Date.now()` in the browser.
3. **Keep tests honest:**
   - Never delete, comment out, skip, or loosen existing assertions to force a green test run.
   - If a test fails, fix the root cause in production code (or stop and report if the test contract itself must change).
4. **Always inspect real evidence:**
   - Run targeted checks before claiming done, report exact exit status/output, and use `/browser` to verify UI changes visually when applicable.
   - Ground API/library usage in actual installed files (`package.json`, `shared-project-v4/`, `OpenSoftCoreV41/`) instead of guessing signatures.
