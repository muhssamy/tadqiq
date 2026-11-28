# Spike notes (v0.0)

One file per spike experiment, recording the question, what was run in the
personal tenant, the result, and the Microsoft docs that back it.

| ID | Question | Status |
|----|----------|--------|
| E0 | Reserve `tadqiq` on PyPI and GitHub via trusted publishing | done (0.0.1 on PyPI, 2026-11-28) |
| E2 | SP from a Mac: Key Vault → token → `executeQueries` COUNTROWS | script ready; requirements documented ([note](E2-sp-execute-queries.md)) |
| E3 | INFO.* via REST and sempy under SP + Build-only; timestamps? | docs answer: REST never, sempy needs admin; test `COLUMNSTATISTICS` + refresh history ([note](E3-model-metadata.md)) |
| E4 | delta-rs append to a Lakehouse table over abfss with an SP token | script ready; pattern documented ([note](E4-delta-rs-onelake-append.md)) |
| E5 | GROUPING SETS + SHOWPLAN_XML on the SQL analytics endpoint | docs answer: both supported; run optional ([note](E5-grouping-sets-showplan.md)) |
