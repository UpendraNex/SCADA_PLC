"""One-time repair of the role-access matrix (safe to re-run).

The matrix is admin-editable, but two rows had drifted into a broken state:
  - admin   : lost 'plcmap' (admin must see every screen)
  - developer: got everything (the developer role exists to see ONLY the
    PLC Address Mapping screen)
Also removes the stale 'counter' screen key (the Counter Setting screen
was removed; its panel now lives in General Settings).

Engineer / operator / viewer rows are left untouched (admin-customizable).
"""
import os
import sys
import sqlite3

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auth.db")

ADMIN_ALL = {"testing", "manual", "report", "print",
             "general", "change", "users", "plcmap"}
DEV_ONLY = {"plcmap"}

conn = sqlite3.connect(DB)
cur = conn.cursor()
cur.execute("DELETE FROM role_access WHERE screen='counter'")
for s in ADMIN_ALL:
    cur.execute(
        "INSERT OR REPLACE INTO role_access (role, screen, allowed) "
        "VALUES ('admin', ?, 1)", (s,))
existing = {r[0] for r in conn.execute(
    "SELECT screen FROM role_access WHERE role='developer'")}
for s in ADMIN_ALL:
    if s not in existing:
        cur.execute(
            "INSERT OR REPLACE INTO role_access (role, screen, allowed) "
            "VALUES ('developer', ?, 0)", (s,))
    cur.execute("UPDATE role_access SET allowed=? WHERE role='developer' "
                "AND screen=?", (1 if s in DEV_ONLY else 0, s))
conn.commit()

for role in ("admin", "developer"):
    rows = dict(conn.execute(
        "SELECT screen, allowed FROM role_access WHERE role=? ORDER BY screen",
        (role,)))
    print(f"{role:10}: " + "  ".join(f"{k}={v}" for k, v in rows.items()))
conn.close()
print("role access repaired")
