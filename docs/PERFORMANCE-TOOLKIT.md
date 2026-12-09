# Performance toolkit

The independent `android_lab` package uses only Python's standard library at runtime. `AdbClient` owns all bounded subprocess calls; device commands always include `-s SERIAL`. The flow is discovery/inspection → repeated bounded samples → immutable raw command output plus parsed metrics → Markdown and CSV report. Sessions live in the selected output directory and `control.json` is atomically replaced by `profile stop`.

`manifest.json` and `metrics.json` use schema version 1. Each metric reports value, unit, status (`measured`, `estimated`, `unavailable`, `unsupported`), confidence (`high`, `medium`, `low`), limitations, source, and timestamp. `timeline.csv` maps each sample to its phase. Named phases are baseline, startup, interaction, scrolling, idle, background, teardown. `budgets.json` overrides documented defaults: 5% jank, 50 MB memory growth, thermal status 3. These are investigation triggers, not pass/fail certification.
