# E2: Service principal from a Mac runs executeQueries

**Status:** script ready, not run yet (waiting for the Fabric trial).
**Script:** [`spikes/e2_sp_execute_queries.py`](../../spikes/e2_sp_execute_queries.py)

## Question

Can a service principal, with its secret fetched from Key Vault, get a token on
a Mac and run `EVALUATE ROW("n", COUNTROWS(<table>))` through `executeQueries`?
Pass = HTTP 200 and the right count.

## What the docs already answer

The requirements are documented, so this test only confirms the setup works end to end.

- Two tenant settings must include the SP (through a security group):
  *Service principals can call Fabric public APIs* (Developer) and
  *Semantic Model Execute Queries REST API* (Integration).
  The executeQueries page still uses the old names ("Allow service principals to
  use Power BI APIs", "Dataset Execute Queries REST API"); the tenant settings
  index has the current ones.
- The caller needs **Read and Build** on the model.
- Service principals are rejected on models with **RLS** or **SSO**, whatever the
  tenant settings say. tadqiq needs a documented "SP can't check RLS models" limit,
  or a user-identity path for them.
- SPs can't reach **My workspace**, so the script calls the in-group endpoint
  `/groups/{ws}/datasets/{ds}/executeQueries`.
- Limits per call: one query, one table, 100,000 rows or 1,000,000 values, 15 MB,
  120 queries per minute per user. That's fine, because aggregation happens in the engine.
- The token scope for client credentials is `https://analysis.windows.net/powerbi/api/.default`.

## Design challenges this raises

1. **The Key Vault step is a chicken-and-egg on a Mac.** Something has to
   authenticate to Key Vault before the SP secret exists. The script uses your
   `az login` identity (`AzureCliCredential`). That is fine locally, but it means
   "SP identity needs a Key Vault URL" really means "a human or managed identity
   reads the vault, then hands the SP credential over". In Fabric, `notebookutils`
   and sempy's `set_service_principal` do the same thing with the notebook user's
   identity. The Identity and Security note should say so explicitly.
2. **Granting Build to an SP directly isn't possible through the API.**
   *Post Dataset User In Group* says "Adding permissions to service principals
   (app principalType) isn't supported". Grant Build to a security group that
   contains the SP. One group (`tadqiq-sp`) then covers both the tenant settings and model access.
3. **A newer API exists: `executeDaxQueries`.** It returns Arrow, has no fixed
   row limit, and offers `queryTimeout`, `schemaOnly` and `executionMetrics`,
   but needs Premium/Fabric capacity plus the XMLA tenant setting. It's not needed
   for counts. Proposed for Open Questions (v0.2): does `executionMetrics` replace
   any need for a pre-flight cost check on the DAX side?

## Result

_To fill in after the run: HTTP status, count, any error text._

## References

- [Datasets - Execute Queries](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/execute-queries): permissions, SP/RLS limitation, limits
- [Integration tenant settings](https://learn.microsoft.com/en-us/fabric/admin/service-admin-portal-integration): *Semantic Model Execute Queries REST API*
- [Developer tenant settings](https://learn.microsoft.com/en-us/fabric/admin/service-admin-portal-developer#service-principals-can-call-fabric-public-apis): *Service principals can call Fabric public APIs*
- [Datasets - Post Dataset User In Group](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/post-dataset-user-in-group): no direct grants to SPs
- [Service principal support for semantic link](https://learn.microsoft.com/en-us/fabric/data-science/semantic-link-service-principal-support): My workspace blocked; Key Vault references
- [Execute DAX Queries API overview](https://learn.microsoft.com/en-us/power-bi/developer/execute-dax-queries-arrow/overview): the Arrow API's differences and limits
