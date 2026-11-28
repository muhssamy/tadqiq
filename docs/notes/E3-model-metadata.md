# E3: Model metadata and freshness under SP + Build-only

**Status:** mostly answered by the docs. A short confirmation run is still useful.
**Scripts:** [`spikes/e3_metadata_rest.py`](../../spikes/e3_metadata_rest.py) (Mac),
[`spikes/e3_metadata_sempy_notebook.py`](../../spikes/e3_metadata_sempy_notebook.py) (Fabric notebook)

## Question

Do `INFO.MODEL()`, `INFO.TABLES()`, `INFO.PARTITIONS()` and `INFO.COLUMNS()` work
through REST and sempy under an SP with Build-only permission, and do they
return refresh and modified timestamps? Fallback: a schema hash plus the
refresh-history API.

## What the docs already answer

- **REST: no.** The executeQueries page says: "Only DAX queries are supported at
  this time. MDX, INFO functions and DMV queries are not supported." The REST
  half of the original question is answered; the script runs INFO.* once only to
  record the exact error text.
- **sempy/XMLA with Build-only: no.** The INFO functions page says they "require
  semantic model admin permissions. Some also require workspace admin
  permissions." Build gives read access over XMLA, not admin. Expect failure until
  the SP has write access (workspace Contributor or higher).
- **Timestamps: yes, when INFO.* works.** `INFO.PARTITIONS` has `ModifiedTime`
  and `RefreshedTime`. `INFO.TABLES` has `ModifiedTime` and `StructureModifiedTime`.
- **The fallback is documented too.** *Get Refresh History In Group* returns
  `refreshType`, `startTime`, `endTime` and `status` per refresh. One caveat from
  the docs: XMLA-triggered refreshes appear in that history only if they complete
  all stages and fetch new data.

## So the real decision is about permissions, not a test

| Option | Freshness signal | Schema signal | Cost |
|--------|------------------|---------------|------|
| A. Build-only SP (least privilege) | refresh history API | hash of `COLUMNSTATISTICS()` table+column names | no partition-level refresh times; hash misses data type changes |
| B. Contributor SP | `INFO.PARTITIONS().RefreshedTime` per partition | hash of `INFO.COLUMNS()` incl. types | the SP can edit and delete every item in the workspace |

**Recommendation:** A for v0.1. It's the simplest least-privilege setup, and
model-level refresh time is enough for a "stale model" check. Revisit B only if
partition-level freshness becomes a real check. That contradicts nothing recorded,
but the Checks Catalog should say which freshness checks need option B.

`COLUMNSTATISTICS()` is an ordinary DAX function (not INFO), so executeQueries
should accept it under Build. That's the one thing here the docs don't settle,
and it's what the REST script mainly tests.

Two caveats from the COLUMNSTATISTICS page: columns in an error state are left
out (so a broken column changes the hash, which is arguably what we want), and
it computes min, max and cardinality for every column. On a large model that
costs more than reading metadata. Time it on a real-sized model before making it
a daily check.

## What the run should record

1. The exact INFO.* error text via REST (expected failure).
2. Whether `COLUMNSTATISTICS()` works under Build-only, and its columns.
3. Whether refresh history returns 200 under Build-only (the docs don't state the
   required item permission).
4. sempy: INFO.* results for you, the SP with Build-only, and the SP as Contributor.

## Result

_To fill in after the run._

## References

- [Datasets - Execute Queries](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/execute-queries): "INFO functions and DMV queries are not supported"
- [INFO functions](https://learn.microsoft.com/en-us/dax/info-functions-dax): admin permission requirement
- [INFO.PARTITIONS](https://learn.microsoft.com/en-us/dax/info-partitions-function-dax) and [INFO.TABLES](https://learn.microsoft.com/en-us/dax/info-tables-function-dax): timestamp columns
- [COLUMNSTATISTICS](https://learn.microsoft.com/en-us/dax/columnstatistics-function-dax)
- [Semantic model connectivity with the XMLA endpoint](https://learn.microsoft.com/en-us/fabric/enterprise/powerbi/service-premium-connect-tools#security): Build needed for XMLA read
- [Data refresh in Power BI: refresh history](https://learn.microsoft.com/en-us/power-bi/connect-data/refresh-data#semantic-model-refresh-history) and [Datasets - Get Refresh History In Group](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/get-refresh-history-in-group)
- [sempy.fabric.evaluate_dax](https://learn.microsoft.com/en-us/python/api/semantic-link-sempy/sempy.fabric#sempy-fabric-evaluate-dax): `credential` parameter
