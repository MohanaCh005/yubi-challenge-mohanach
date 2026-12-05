AI suggested pip freeze > requirements.lock in PowerShell, which writes UTF-16 and breaks pip/Docker/Git diffs. Noticed from “5 insertions” in the commit summary. Fixed by writing with Set-Content -Encoding ascii.

