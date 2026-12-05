AI suggested pip freeze > requirements.lock in PowerShell, which writes UTF-16 and breaks pip/Docker/Git diffs. Noticed from “5 insertions” in the commit summary. Fixed by writing with Set-Content -Encoding ascii.

## AI tools used
- Claude (Anthropic) for design, code generation and debugging guidance.

## Issues found in AI output

### 1. Lockfile encoding (Phase 1)
- **What the AI suggested:** `pip freeze > requirements.lock` in PowerShell.
- **What went wrong:** PowerShell's `>` writes UTF-16 on some setups, which Git treats as binary and which can break `pip install -r` inside Docker.
- **How I diagnosed it:** the commit summary showed only 5 insertions for 8 files, so the lockfile wasn't counted as text.
- **Fix:** `pip freeze | Set-Content -Encoding ascii requirements.lock`.