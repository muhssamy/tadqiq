"""E3 (REST half): can a Build-only SP read model metadata and freshness?

Runs, as the SP, through executeQueries:
  - INFO.MODEL / INFO.TABLES / INFO.PARTITIONS / INFO.COLUMNS
      Docs say executeQueries rejects INFO functions, so these are EXPECTED TO FAIL.
      We run them once only to confirm the error text.
  - COLUMNSTATISTICS()
      An ordinary DAX function (not INFO), so it should work with Build only.
      Candidate source for the fallback schema hash (table + column names).
And, outside DAX:
  - GET .../refreshes?$top=5 (refresh history), the fallback freshness signal.

Pass for the fallback: COLUMNSTATISTICS returns rows AND refresh history returns 200.

Run:  set -a; source spikes/.env; set +a; python spikes/e3_metadata_rest.py
"""

import hashlib
import os
import sys

import requests
from azure.identity import AzureCliCredential, ClientSecretCredential
from azure.keyvault.secrets import SecretClient

PBI_SCOPE = "https://analysis.windows.net/powerbi/api/.default"
PBI_API = "https://api.powerbi.com/v1.0/myorg"


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"missing env var {name} (see spikes/.env.example)")
    return value


def sp_credential() -> ClientSecretCredential:
    vault = SecretClient(env("TADQIQ_KEY_VAULT_URL"), AzureCliCredential())
    secret = vault.get_secret(os.environ.get("TADQIQ_SP_SECRET_NAME", "tadqiq-sp-secret")).value
    return ClientSecretCredential(env("TADQIQ_TENANT_ID"), env("TADQIQ_CLIENT_ID"), secret)


def run_dax(session: requests.Session, url: str, dax: str):
    resp = session.post(url, json={"queries": [{"query": dax}]}, timeout=120)
    if resp.status_code != 200:
        return None, f"HTTP {resp.status_code}: {resp.text[:400]}"
    result = resp.json()["results"][0]
    if "error" in result:
        return None, f"query error: {result['error']}"
    return result["tables"][0]["rows"], None


def main() -> int:
    workspace, dataset = env("TADQIQ_WORKSPACE_ID"), env("TADQIQ_DATASET_ID")
    session = requests.Session()
    session.headers["Authorization"] = f"Bearer {sp_credential().get_token(PBI_SCOPE).token}"
    dax_url = f"{PBI_API}/groups/{workspace}/datasets/{dataset}/executeQueries"

    print("== INFO functions via executeQueries (docs: not supported) ==")
    for fn in ("INFO.MODEL()", "INFO.TABLES()", "INFO.PARTITIONS()", "INFO.COLUMNS()"):
        rows, err = run_dax(session, dax_url, f"EVALUATE {fn}")
        if err:
            print(f"  {fn:<20} FAILED (expected)  {err}")
        else:
            cols = sorted(rows[0].keys()) if rows else []
            stamps = [c for c in cols if "Time" in c]
            print(f"  {fn:<20} UNEXPECTED OK  rows={len(rows)} timestamp cols={stamps}")

    print("== COLUMNSTATISTICS() as schema-hash source ==")
    rows, err = run_dax(session, dax_url, "EVALUATE COLUMNSTATISTICS()")
    stats_ok = err is None and bool(rows)
    if stats_ok:
        names = sorted(f"{r['[Table Name]']}|{r['[Column Name]']}" for r in rows)
        digest = hashlib.sha256("\n".join(names).encode()).hexdigest()[:16]
        print(f"  OK  columns={len(names)}  schema_hash={digest}")
        print(f"  result columns: {sorted(rows[0].keys())}")
    else:
        print(f"  FAILED  {err}")

    print("== Refresh history ==")
    resp = session.get(f"{PBI_API}/groups/{workspace}/datasets/{dataset}/refreshes?$top=5", timeout=60)
    history_ok = resp.status_code == 200
    if history_ok:
        for r in resp.json().get("value", []):
            print(f"  {r.get('refreshType'):<14} {r.get('status'):<10} start={r.get('startTime')} end={r.get('endTime')}")
        if not resp.json().get("value"):
            print("  OK but empty (refresh the model once in the portal, then re-run)")
    else:
        print(f"  HTTP {resp.status_code}: {resp.text[:400]}")

    ok = stats_ok and history_ok
    print("PASS (fallback viable)" if ok else "FAIL (fallback not viable under this identity)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
