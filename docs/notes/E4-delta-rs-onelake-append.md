# E4: delta-rs appends to a OneLake Lakehouse table from a Mac

**Status:** script ready, not run yet. The docs show the exact pattern working, so this run confirms it in our tenant.
**Script:** [`spikes/e4_delta_append_onelake.py`](../../spikes/e4_delta_append_onelake.py)

## Question

Can `deltalake` (delta-rs) on a Mac append a row twice to a Lakehouse table over
`abfss://` with an SP token, producing two commits in `_delta_log`, with the
table visible in the Lakehouse and the SQL analytics endpoint?
Fallback: stage files that a notebook ingests.

## What the docs already answer

- **The pattern is documented.** *Integrate OneLake with Azure Databricks*
  (serverless section) uses MSAL plus the Python `deltalake` library with
  `storage_options={"bearer_token": ..., "use_fabric_endpoint": "true"}` to read
  and `write_deltalake` to `abfss://<ws>@onelake.dfs.fabric.microsoft.com/<lakehouse>/Tables/<table>`.
  The script uses exactly that, with a `https://storage.azure.com/.default` token.
- **Access requirements:** the tenant setting *Users can access data stored in
  OneLake with apps external to Fabric* must be on, SPs must be allowed by the
  Developer setting, and the documented prerequisite for the SP is at least the
  **Contributor** workspace role.
- **SQL endpoint visibility:** metadata sync picks up new Delta tables
  automatically; lag is "normally less than one minute". The *new metadata
  sync* adds `sys.dm_db_external_tables_log_status` (last Delta log version
  synced per table), which the script queries. Manual refresh exists through the
  REST API or `sys.sp_dw_refresh_ext_table`.
- **Writer protocol is compatible:** locally, delta-rs 1.7 writes reader v1 /
  writer v2 with no table features. The SQL analytics endpoint and Direct Lake
  read such tables.

## Findings that affect the Results Store design

1. **Don't use naive timestamps.** The Delta interoperability matrix says the SQL
   analytics endpoint and Direct Lake do **not** support `TIMESTAMP_NTZ`.
   Every timestamp in the results schema must be timezone-aware UTC
   (`pa.timestamp("us", tz="UTC")`), or the UI's SQL path can't read it. This
   should go into the Results Store note as a schema rule.
2. **Schema-enabled lakehouses add a path segment** (`Tables/dbo/<table>`). The
   script reads `TADQIQ_LAKEHOUSE_SCHEMA` (default `dbo`); set it empty for a lakehouse without schemas.
3. **One writer per table path.** The Databricks page advises one writer pattern
   per table path, because mixed engines writing the same path can conflict. If the
   notebook (Spark) and the Mac (delta-rs) both append to the same results table,
   that's two writers. Simplest defensible option: results are written only by
   delta-rs (also inside the Fabric notebook, where `deltalake` works too), never by
   Spark. Proposed for Open Questions (v0.1).
4. **Contributor is a lot of access for a writer.** It covers the whole workspace.
   Proposed for Open Questions (v0.2): OneLake security roles or a dedicated
   results workspace to narrow it.

## What the run should record

- Versions before and after, and the two `WRITE` commits from `history()`.
- Row count read back.
- How many seconds until the SQL endpoint saw both rows, and the `log_status` row.
- Manual check: the table appears under **Tables** in the Lakehouse explorer (not under "Unidentified").

## Result

_To fill in after the run._

## References

- [Integrate OneLake with Azure Databricks](https://learn.microsoft.com/en-us/fabric/onelake/onelake-azure-databricks): `deltalake` + bearer token pattern, Contributor prerequisite, one-writer advice
- [OneLake tenant settings](https://learn.microsoft.com/en-us/fabric/admin/service-admin-portal-onelake) and [Data security in OneLake](https://learn.microsoft.com/en-us/fabric/onelake/security/get-started-security#allow-apps-running-outside-of-fabric-to-access-data): external-apps setting
- [Delta Lake table format interoperability](https://learn.microsoft.com/en-us/fabric/fundamentals/delta-lake-interoperability): no TIMESTAMP_NTZ in the SQL endpoint or Direct Lake
- [SQL analytics endpoint metadata sync](https://learn.microsoft.com/en-us/fabric/data-engineering/sql-analytics-endpoint-metadata-sync) and [performance considerations](https://learn.microsoft.com/en-us/fabric/data-engineering/sql-analytics-endpoint-performance): sync lag, manual refresh, log_status DMV
