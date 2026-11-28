# v0.0 spike scripts (E2–E5)

Throwaway, standalone scripts that answer the spike questions in the personal
tenant. Each one runs on its own, reads config from environment variables, and
holds no secrets. They are not part of the `tadqiq` package. Results go into
[`docs/notes`](../docs/notes).

| Script | Question | Where it runs |
|--------|----------|---------------|
| `e2_sp_execute_queries.py` | Can the SP query a model through `executeQueries` from a Mac? | Mac |
| `e3_metadata_rest.py` | With Build only: INFO.* via REST (docs say no), `COLUMNSTATISTICS()` schema hash, refresh history | Mac |
| `e3_metadata_sempy_notebook.py` | INFO.* via sempy/XMLA at each SP permission level | Fabric notebook (paste cells) |
| `e4_delta_append_onelake.py` | delta-rs appends to a Lakehouse table over `abfss://` with an SP token | Mac |
| `e5_grouping_sets_showplan.py` | GROUPING SETS and `SET SHOWPLAN_XML` on the SQL analytics endpoint | Mac |

Run order: E2, E3, E4, then E5 (E5 defaults to the table E4 creates).

## One-time setup in the tenant

Do these once the Fabric trial is on. Each note links the docs behind the step.

1. **Entra:** register an app (the SP), create a client secret, store it in Key
   Vault as `tadqiq-sp-secret`. Give **your own** account the *Key Vault Secrets
   User* role on the vault: on the Mac, your `az login` identity reads the
   secret, then the SP does the work.
2. **Entra security group** `tadqiq-sp` with the SP as member. Needed because
   tenant settings are scoped to groups, and because the Power BI API can't
   grant dataset permissions to an SP directly (only to a group).
3. **Fabric admin portal → Tenant settings**, scoped to `tadqiq-sp`:
   - Developer: *Service principals can call Fabric public APIs*
   - Integration: *Semantic Model Execute Queries REST API*
   - OneLake: *Users can access data stored in OneLake with apps external to Fabric* (E4)
4. **Workspace** on the trial capacity with a small import semantic model
   (any sample) and a Lakehouse. Refresh the model once so refresh history isn't empty.
5. **Permissions, Build-only run (E2, E3):** don't add the SP to the workspace.
   On the model, *Manage permissions* → add group `tadqiq-sp` with Read + Build.
6. **Permissions, write runs (E3 second pass, E4, E5):** add the SP (or the
   group) to the workspace as **Contributor**.

## Running on the Mac

```bash
python3 -m venv .venv-spikes && source .venv-spikes/bin/activate
pip install -r spikes/requirements.txt
brew install openssl          # mssql-python prerequisite on macOS (E4 SQL check, E5)
az login                      # your identity, used only to read the SP secret
cp spikes/.env.example spikes/.env   # fill in IDs; .env is gitignored
set -a; source spikes/.env; set +a
python spikes/e2_sp_execute_queries.py
```

Each script prints `PASS` or `FAIL` and exits 0 or 1. Paste the output into the
matching note under `docs/notes/`.
