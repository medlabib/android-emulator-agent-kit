# Limitations

- gfxinfo measures rendering pipeline timing, not the frame actually presented to the display. Perfetto FrameTimeline is the advanced source and requires device trace support.
- Refresh rate may not be readable; the parser then uses a 60 Hz estimated budget at medium confidence.
- No root is required or assumed. `/proc` and dumpsys access varies by Android release and OEM.
- Battery temperature is not CPU/GPU temperature and is not proof of throttling. Instantaneous per-app power attribution is unsupported.
- Android/OEM differences change dumpsys output, metric availability, units, and accounting. Missing values remain unavailable.
- Sessions capture bounded logs, so older or rotated crash events can be missed.
- Emulator performance is not physical-device performance. Use representative physical hardware for decisions.
