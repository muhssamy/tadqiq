"""E4: append to a OneLake Lakehouse Delta table from a Mac with delta-rs + SP token.

Appends one row, twice, to Tables/<schema>/tadqiq_spike_e4 and checks:
  1. two new commits in _delta_log (via DeltaTable.history())
  2. the table reads back with the expected row count
  3. (optional, if TADQIQ_SQL_SERVER is set) the SQL analytics endpoint sees the rows

Still check by hand: the table shows under Tables in the Lakehouse explorer.

Schema note: written_at is a timezone-aware UTC timestamp on purpose. The SQL
analytics endpoint does not support TIMESTAMP_NTZ (see docs/notes/E4).

Run:  set -a; source spikes/.env; set +a; python spikes/e4_delta_append_onelake.py
"""

import os
import sys
import time
import uuid
from datetime import datetime, timezone

import pyarrow as pa
from azure.identity import AzureCliCredential, ClientSecretCredential
from azure.keyvault.secrets import SecretClient
from deltalake import DeltaTable, write_deltalake

STORAGE_SCOPE = "https://storage.azure.com/.default"
SQL_SCOPE = "https://database.windows.net/.default"
TABLE = "tadqiq_spike_e4"


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"missing env var {name} (see spikes/.env.example)")
    return value


def sp_credential() -> ClientSecretCredential:
    vault = SecretClient(env("TADQIQ_KEY_VAULT_URL"), AzureCliCredential())
    secret = vault.get_secret(os.environ.get("TADQIQ_SP_SECRET_NAME", "tadqiq-sp-secret")).value
    return ClientSecretCredential(env("TADQIQ_TENANT_ID"), env("TADQIQ_CLIENT_ID"), secret)


def table_uri() -> str:
    schema = os.environ.get("TADQIQ_LAKEHOUSE_SCHEMA", "dbo").strip()
    path = f"{schema}/{TABLE}" if schema else TABLE
    return (
        f"abfss://{env('TADQIQ_WORKSPACE_ID')}@onelake.dfs.fabric.microsoft.com/"
        f"{env('TADQIQ_LAKEHOUSE_ID')}/Tables/{path}"
    )


def one_row(run_id: str, n: int) -> pa.Table:
    return pa.table(
        {
            "run_id": pa.array([run_id], pa.string()),
            "n": pa.array([n], pa.int64()),
            "written_at": pa.array([datetime.now(timezone.utc)], pa.timestamp("us", tz="UTC")),
        }
    )


def latest_version(uri: str, opts: dict) -> int:
    try:
        return DeltaTable(uri, storage_options=opts).version()
    except Exception:  # noqa: BLE001 - table does not exist yet
        return -1


def check_sql_endpoint(cred: ClientSecretCredential, run_id: str) -> None:
    server = os.environ.get("TADQIQ_SQL_SERVER", "").strip()
    if not server:
        print("skip: SQL endpoint check (TADQIQ_SQL_SERVER not set)")
        return
    import mssql_python

    schema = os.environ.get("TADQIQ_LAKEHOUSE_SCHEMA", "dbo").strip() or "dbo"
    conn = mssql_python.connect(
        f"Server={server};Database={env('TADQIQ_SQL_DATABASE')};Encrypt=yes;",
        token_provider=cred,
    )
    cur = conn.cursor()
    for attempt in range(6):  # docs: lag is normally under a minute
        cur.execute(f"SELECT COUNT(*) FROM [{schema}].[{TABLE}] WHERE run_id = ?", run_id)
        seen = cur.fetchone()[0]
        print(f"  SQL endpoint attempt {attempt + 1}: rows for this run = {seen}")
        if seen == 2:
            print("ok: SQL endpoint sees both rows")
            break
        time.sleep(10)
    else:
        print("WARN: SQL endpoint did not show both rows within ~60s (see metadata sync note)")
    try:
        cur.execute(
            "SELECT * FROM sys.dm_db_external_tables_log_status"  # new metadata sync only
        )
        cols = [c[0] for c in cur.description]
        for row in cur.fetchall():
            print("  log_status:", dict(zip(cols, row)))
    except Exception as exc:  # noqa: BLE001
        print(f"  (sys.dm_db_external_tables_log_status unavailable: {str(exc)[:200]})")
    conn.close()


def main() -> int:
    cred = sp_credential()
    opts = {"bearer_token": cred.get_token(STORAGE_SCOPE).token, "use_fabric_endpoint": "true"}
    uri = table_uri()
    print("table:", uri)

    before = latest_version(uri, opts)
    run_id = uuid.uuid4().hex[:12]
    for n in (1, 2):
        write_deltalake(uri, one_row(run_id, n), mode="append", storage_options=opts)
        print(f"ok: append {n} committed")

    dt = DeltaTable(uri, storage_options=opts)
    after = dt.version()
    new_commits = [h for h in dt.history() if h.get("version", -1) > before]
    print(f"versions: before={before} after={after} new commits={len(new_commits)}")
    for h in sorted(new_commits, key=lambda h: h["version"]):
        print(f"  v{h['version']}: {h.get('operation')} at {h.get('timestamp')}")
    print(f"protocol: {dt.protocol()}")

    rows = int((dt.to_pandas(columns=["run_id"])["run_id"] == run_id).sum())
    print(f"rows for run {run_id}: {rows}")

    ok = (after - before == 2) and len(new_commits) == 2 and rows == 2
    check_sql_endpoint(cred, run_id)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
