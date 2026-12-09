# Performance toolkit

The independent `android_lab` package uses only Python's standard library at runtime. `AdbClient` owns all bounded subprocess calls; device commands always include `-s SERIAL`. The flow is discovery/inspection → repeated bounded samples → immutable raw command output plus parsed metrics → Markdown and CSV report. Sessions live in the selected output directory and `control.json` is atomically replaced by `profile stop`.

`manifest.json` and `metrics.json` use schema version 1. Every headline metric has a stable record with value, unit, status, confidence, limitations, source, and timestamp. `timeline.csv` maps each sample to its phase. Named phases are baseline, startup, interaction, scrolling, idle, background, teardown. The profile window is followed by the configured post-workflow idle observation; set `--idle-observation 0` to omit it.

Each interval samples CPU, memory, battery, and thermal status. `gfxinfo framestats` is captured at baseline, phase boundaries explicitly created for the during-workflow/idle transition, and finish; it is intentionally not dumped on every interval because the dump is comparatively heavy and may perturb rendering. Raw checkpoint files are separate under `raw/gfxinfo/`.

Default investigation budgets are janky frames > 5%, Total PSS growth > 50 MB from baseline, thermal status >= 3, and sampled process CPU > 80%. These classify observations as healthy, warning, or regression; a crash/ANR or jank above twice the configured warning threshold is a regression. Threshold breaches are investigation triggers, not certification. `budgets.json` can override the documented defaults. gfxinfo measures rendering timing rather than presentation; CPU readings are snapshots and PSS varies by Android/OEM.

Perfetto uses a text config pushed to a temporary on-device file, requests `--txt`, and caps capture at 120 seconds. A rejected executable/config/source is reported as unsupported with its reason; source compatibility still requires device validation.
