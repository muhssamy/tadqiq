# E3 (sempy half): INFO.* through semantic link (XMLA) in a Fabric notebook.
#
# Paste each "# %%" cell into a Fabric notebook cell (any workspace on the
# trial capacity; no lakehouse needed). Not runnable on a Mac: sempy needs the
# Fabric runtime.
#
# Docs say INFO functions need semantic model ADMIN (write) permission, so:
#   - as you (workspace Admin)         -> expect OK, shows which timestamp columns exist
#   - as the SP with Build only        -> expect FAIL
#   - as the SP with Contributor role  -> expect OK
# Run cell 3 once per SP permission level and note the results in docs/notes/E3.

# %% 0. run first, in its own cell (SP support needs semantic-link >= 0.12):
# %pip install -q -U "semantic-link>=0.12"

# %% 1. config (IDs only; the secret comes from Key Vault at run time)
TENANT_ID = "<tenant id>"
CLIENT_ID = "<sp app id>"
KEY_VAULT_URL = "https://<vault>.vault.azure.net/"
SECRET_NAME = "tadqiq-sp-secret"
WORKSPACE = "<workspace name or id>"
DATASET = "<semantic model name or id>"

QUERIES = {
    "INFO.MODEL": "EVALUATE INFO.MODEL()",
    "INFO.TABLES": "EVALUATE INFO.TABLES()",
    "INFO.PARTITIONS": "EVALUATE INFO.PARTITIONS()",
    "INFO.COLUMNS": "EVALUATE INFO.COLUMNS()",
    "COLUMNSTATISTICS": "EVALUATE COLUMNSTATISTICS()",
}

import sempy
import sempy.fabric as fabric

print("semantic-link", sempy.__version__)


def probe(label, credential=None):
    print(f"--- {label} ---")
    for name, dax in QUERIES.items():
        try:
            df = fabric.evaluate_dax(DATASET, dax, workspace=WORKSPACE, credential=credential)
            stamps = [c for c in df.columns if "Time" in c]
            print(f"  {name:<17} OK    rows={len(df):<5} timestamp cols={stamps}")
            if name == "INFO.PARTITIONS" and len(df):
                cols = [c for c in df.columns if c.endswith(("[Name]", "[RefreshedTime]", "[ModifiedTime]"))]
                display(df[cols].head(10))
        except Exception as exc:  # noqa: BLE001 - spike: we want the raw error text
            print(f"  {name:<17} FAIL  {type(exc).__name__}: {str(exc)[:300]}")


# %% 2. as the notebook user (you)
probe("notebook user")

# %% 3. as the SP (re-run after changing the SP's permission level)
from azure.identity import ClientSecretCredential

secret = notebookutils.credentials.getSecret(KEY_VAULT_URL, SECRET_NAME)  # runs as you
sp = ClientSecretCredential(TENANT_ID, CLIENT_ID, secret)
probe("service principal", credential=sp)
