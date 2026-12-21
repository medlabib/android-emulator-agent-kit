# Metrics

| Metric | Unit/source/formula | Confidence and limitations |
|---|---|---|
| Frames, jank, p50/p90/p95/p99, max, >16.67/>33.33ms, refresh-budget overrun | ms; `dumpsys gfxinfo PKG framestats`; FrameCompleted − IntendedVsync | High when valid rows; 60Hz assumed at medium confidence when unknown. Rendering completion is not display presentation. |
| Process CPU | percent; `dumpsys cpuinfo` sampled per interval | Medium; snapshots are not sustained usage. |
| CPU ticks | ticks; `/proc/PID/stat` utime+stime deltas | Unavailable without readable PID/proc data. |
| Threads/load | count and load average; `/proc` | Device-wide load is not app CPU. |
| Memory | MB; `dumpsys meminfo`; KB / 1024 | Accounting varies by Android/OEM. Delta is last minus first sample, never a leak diagnosis. |
| Battery | percent, °C, mV; `dumpsys battery` | Instantaneous device state. App power attribution is unsupported. |
| Batterystats | wake lock/UID CPU fields when present | Format/OEM dependent; absent fields unavailable. |
| Thermal | status 0–6 and reported temperatures; `dumpsys thermalservice` | Device-reported. Battery temperature does not imply CPU/GPU throttling. |
| Crashes/ANRs/restarts | bounded logcat crash buffer and 500 main lines | Events outside retained buffer may be missed. |
