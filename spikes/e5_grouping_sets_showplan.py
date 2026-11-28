"""E5: GROUPING SETS + SET SHOWPLAN_XML on the Fabric SQL analytics endpoint, as the SP.

Docs already say both are supported (see docs/notes/E5). What this checks:
  1. GROUPING SETS ((a), (b), ()) runs and returns the same rows as the UNION ALL form.
  2. SET SHOWPLAN_XML ON returns an estimated plan without running the query, and
     whether that plan carries usable StatementEstRows / StatementSubTreeCost numbers
     (the thing a pre-flight cost check would read).

Default target is the E4 table, so run E4 first, or point TADQIQ_SQL_TABLE at any
lakehouse table and TADQIQ_SQL_GROUP_COLS at two of its columns.

Run:  set -a; source spikes/.env; set +a; python spikes/e5_grouping_sets_showplan.py
"""

import os
import sys
import xml.etree.ElementTree as ET

import mssql_python
from azure.identity import AzureCliCredential, ClientSecretCredential
from azure.keyvault.secrets import SecretClient

SHOWPLAN_NS = {"p": "http://schemas.microsoft.com/sqlserver/2004/07/showplan"}


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, "").strip() or (default or "")
    if not value:
        sys.exit(f"missing env var {name} (see spikes/.env.example)")
    return value


def sp_credential() -> ClientSecretCredential:
    vault = SecretClient(env("TADQIQ_KEY_VAULT_URL"), AzureCliCredential())
    secret = vault.get_secret(os.environ.get("TADQIQ_SP_SECRET_NAME", "tadqiq-sp-secret")).value
    return ClientSecretCredential(env("TADQIQ_TENANT_ID"), env("TADQIQ_CLIENT_ID"), secret)


def quote(name: str) -> str:
    return ".".join(f"[{part.strip('[]')}]" for part in name.split("."))


def main() -> int:
    table = quote(env("TADQIQ_SQL_TABLE", "dbo.tadqiq_spike_e4"))
    a, b = (quote(c.strip()) for c in env("TADQIQ_SQL_GROUP_COLS", "run_id,n").split(",")[:2])

    conn = mssql_python.connect(
        f"Server={env('TADQIQ_SQL_SERVER')};Database={env('TADQIQ_SQL_DATABASE')};Encrypt=yes;",
        token_provider=sp_credential(),
    )
    cur = conn.cursor()
    print("ok: connected as SP")

    grouping_sets = f"""
SELECT {a} AS a, {b} AS b, COUNT_BIG(*) AS n, GROUPING_ID({a}, {b}) AS gid
FROM {table}
GROUP BY GROUPING SETS (({a}), ({b}), ())"""
    # MIN(CASE WHEN 1=0 ...) yields a NULL typed like the real column, so the
    # UNION ALL branches agree on types without CAST (no sql_variant in Fabric).
    union_all = f"""
SELECT {a} AS a, MIN(CASE WHEN 1=0 THEN {b} END) AS b, COUNT_BIG(*) AS n, 1 AS gid FROM {table} GROUP BY {a}
UNION ALL
SELECT MIN(CASE WHEN 1=0 THEN {a} END), {b}, COUNT_BIG(*), 2 FROM {table} GROUP BY {b}
UNION ALL
SELECT MIN(CASE WHEN 1=0 THEN {a} END), MIN(CASE WHEN 1=0 THEN {b} END), COUNT_BIG(*), 3 FROM {table}"""

    cur.execute(grouping_sets)
    gs_rows = cur.fetchall()
    print(f"ok: GROUPING SETS returned {len(gs_rows)} rows")
    cur.execute(union_all)
    ua_rows = cur.fetchall()
    print(f"ok: UNION ALL returned {len(ua_rows)} rows")

    def norm(rows):
        return sorted((str(r[0]), str(r[1]), int(r[2]), int(r[3])) for r in rows)

    same = norm(gs_rows) == norm(ua_rows)
    print("results match" if same else "MISMATCH between GROUPING SETS and UNION ALL")

    plan_ok = False
    try:
        cur.execute("SET SHOWPLAN_XML ON")
        cur.execute(grouping_sets)
        plan_xml = cur.fetchone()[0]
        cur.execute("SET SHOWPLAN_XML OFF")
        root = ET.fromstring(plan_xml)
        stmt = root.find(".//p:StmtSimple", SHOWPLAN_NS)
        est_rows = stmt.get("StatementEstRows") if stmt is not None else None
        cost = stmt.get("StatementSubTreeCost") if stmt is not None else None
        print(f"ok: SHOWPLAN_XML returned {len(plan_xml)} chars; StatementEstRows={est_rows} StatementSubTreeCost={cost}")
        with open("e5_plan.xml", "w", encoding="utf-8") as fh:
            fh.write(plan_xml)
        print("    full plan saved to ./e5_plan.xml")
        plan_ok = est_rows is not None and cost is not None
    except Exception as exc:  # noqa: BLE001 - spike: we want the raw error text
        print(f"SHOWPLAN_XML failed: {type(exc).__name__}: {str(exc)[:400]}")

    conn.close()
    print(f"GROUPING SETS: {'PASS' if same else 'FAIL'}   SHOWPLAN cost fields: {'PASS' if plan_ok else 'FAIL'}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
