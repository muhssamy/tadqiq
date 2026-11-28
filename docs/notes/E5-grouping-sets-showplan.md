# E5: GROUPING SETS and SHOWPLAN_XML on the SQL analytics endpoint

**Status:** answered by the docs. Run only if you want the plan's cost fields confirmed.
**Script:** [`spikes/e5_grouping_sets_showplan.py`](../../spikes/e5_grouping_sets_showplan.py)

## Question

Does the Fabric SQL analytics endpoint run `GROUP BY GROUPING SETS`, and does
`SET SHOWPLAN_XML ON` return an estimated plan for a pre-flight cost check?
Fallback: UNION ALL, with no pre-flight check.

## What the docs already answer

- **GROUPING SETS: supported.** The `GROUP BY` reference has a dedicated
  "Syntax for Fabric Data Warehouse and SQL analytics endpoint" block that
  includes `ROLLUP`, `CUBE`, `GROUPING SETS` and `()`. `GROUPING` and
  `GROUPING_ID` are listed for Fabric. The UNION ALL fallback isn't needed.
- **SHOWPLAN_XML: supported.** *Performance guidelines in Fabric Data Warehouse*
  says: "Users can use SHOWPLAN_XML in SQL Server Management Studio to view the
  plan without executing the query." Neither it nor `GROUPING SETS` appears in the
  T-SQL surface area's "not supported" list.
- **The SQL endpoint is read-only** for lakehouse tables (no `CREATE TABLE` or
  `INSERT`), so the test needs an existing table. The script defaults to the E4 table.
- **Connecting from a Mac:** `mssql-python` needs only pip plus `brew install
  openssl` (no ODBC driver install) and takes an `azure-identity` credential
  through `token_provider`.

## Design challenge: drop the pre-flight cost check

The plan is available, but I'd challenge whether tadqiq should use it:

1. `StatementSubTreeCost` is an optimizer cost unit, not capacity units (CU) or
   seconds. No Microsoft doc maps it to Fabric capacity consumption, so any
   threshold would be arbitrary.
2. Fabric's engine is distributed, with automatic statistics. Estimates on
   freshly synced lakehouse tables may be rough, so we'd be gating on a guess.
3. The simple guard already exists: a query timeout on the connection, plus
   tadqiq generating bounded aggregate queries by design.

**Recommendation:** use GROUPING SETS. Drop the pre-flight cost check from v0.1
and rely on a query timeout. If cost control is wanted later, the Query Insights
views (`queryinsights.exec_requests_history`) give actual CPU and duration after
the fact. Proposed for Open Questions (v0.2). This changes the "pre-flight cost
check" idea in SQL Generation and Query Planning, if it's recorded there.

## What the run should record (optional)

- GROUPING SETS and UNION ALL row counts and whether they match.
- Whether SHOWPLAN_XML works over TDS for the SP (not just in SSMS), and the
  `StatementEstRows` / `StatementSubTreeCost` values compared with the true row count.

## Result

_To fill in after the run, or mark "skipped, docs sufficient"._

## References

- [SELECT - GROUP BY clause (Fabric view)](https://learn.microsoft.com/en-us/sql/t-sql/queries/select-group-by-transact-sql?view=fabric): GROUPING SETS syntax for the SQL analytics endpoint
- [Analytical and aggregate functions in Fabric Data Warehouse](https://learn.microsoft.com/en-us/fabric/data-warehouse/analytical-functions): GROUPING / GROUPING_ID
- [Performance guidelines in Fabric Data Warehouse](https://learn.microsoft.com/en-us/fabric/data-warehouse/guidelines-warehouse-performance#query-plans-and-query-hints): SHOWPLAN_XML
- [T-SQL surface area in Fabric Data Warehouse](https://learn.microsoft.com/en-us/fabric/data-warehouse/tsql-surface-area): unsupported list; endpoint is read-only
- [SET SHOWPLAN_XML](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-showplan-xml-transact-sql): SHOWPLAN permission
- [Microsoft Entra authentication with mssql-python](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/entra-authentication): `token_provider`
- [Query Insights](https://learn.microsoft.com/en-us/fabric/data-warehouse/query-insights)
