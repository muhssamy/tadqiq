"""E2: service principal from a Mac -> Key Vault -> token -> executeQueries.

Pass: HTTP 200 and the COUNTROWS result (matches TADQIQ_EXPECTED_COUNT if set).

Auth chain:
  1. Your own `az login` identity reads the SP secret from Key Vault
     (you need the "Key Vault Secrets User" role on the vault).
  2. The SP secret gets a Power BI token (client-credentials flow).
  3. The SP calls executeQueries on a workspace semantic model.

Run:  set -a; source spikes/.env; set +a; python spikes/e2_sp_execute_queries.py
"""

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


def main() -> int:
    workspace, dataset, table = env("TADQIQ_WORKSPACE_ID"), env("TADQIQ_DATASET_ID"), env("TADQIQ_TABLE")
    token = sp_credential().get_token(PBI_SCOPE).token
    print("ok: SP token acquired")

    quoted = "'" + table.replace("'", "''") + "'"
    dax = f'EVALUATE ROW("n", COUNTROWS({quoted}))'
    url = f"{PBI_API}/groups/{workspace}/datasets/{dataset}/executeQueries"
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        json={"queries": [{"query": dax}], "serializerSettings": {"includeNulls": True}},
        timeout=60,
    )
    print(f"HTTP {resp.status_code}")
    if resp.status_code != 200:
        print(resp.text[:2000])
        if resp.status_code in (401, 403):
            print(
                "hints: tenant settings 'Service principals can call Fabric public APIs' (Developer) and\n"
                "       'Semantic Model Execute Queries REST API' (Integration) must include the SP's group;\n"
                "       the SP needs Read + Build on the model; RLS or SSO models reject SPs."
            )
        return 1

    body = resp.json()
    result = body["results"][0]
    if "error" in result:
        print("query error:", result["error"])
        return 1
    n = result["tables"][0]["rows"][0]["[n]"]
    print(f"COUNTROWS({quoted}) = {n}")

    expected = os.environ.get("TADQIQ_EXPECTED_COUNT", "").strip()
    if expected and int(expected) != int(n):
        print(f"FAIL: expected {expected}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
