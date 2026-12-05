AI suggested pip freeze > requirements.lock in PowerShell, which writes UTF-16 and breaks pip/Docker/Git diffs. Noticed from “5 insertions” in the commit summary. Fixed by writing with Set-Content -Encoding ascii.

## AI tools used
- Claude (Anthropic) for design, code generation and debugging guidance.

## Issues found in AI output

### 1. Lockfile encoding (Phase 1)
- **What the AI suggested:** `pip freeze > requirements.lock` in PowerShell.
- **What went wrong:** PowerShell's `>` writes UTF-16 on some setups, which Git treats as binary and which can break `pip install -r` inside Docker.
- **How I diagnosed it:** the commit summary showed only 5 insertions for 8 files, so the lockfile wasn't counted as text.
- **Fix:** `pip freeze | Set-Content -Encoding ascii requirements.lock`.

### 2. Generator produced double violations (Phase 5)
- **What the AI produced:** the H4 (third-party) test calls were built by deleting the verification steps.
- **What went wrong:** those calls also violated H1, so the rule engine flagged H1 on 100% of H4 calls, which looked like false positives.
- **Diagnosis:** a planted-vs-detected table per rule showed ('H1','H4') firing together.
- **Fix:** H4 calls now keep verification (a spouse passes it), so exactly one rule fires per planted violation.