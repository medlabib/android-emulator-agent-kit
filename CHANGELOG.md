# Changelog

## 0.2.0

- Added macOS/Linux and Windows PowerShell Google Play AVD bootstrap scripts.
- Added an agent-friendly Python CLI for device verification, APK install/launch, screenshots, UI hierarchy, and log collection.
- Added optional Appium 2 + UiAutomator2 setup and example.
- Added structured agent testing strategy and camera test checklist.
- Added CI static checks.
- Clarified Google Play AVD versus certified physical-device limitations.

## Unreleased / 0.2.0

- Added the stdlib-only `android_lab` performance observability package and `android-lab` CLI.
- Added explicit serial targeting, device inspection, frame/CPU/memory/battery/thermal/health parsers, bounded sampling, raw evidence, reports, and session comparisons.
- Added performance toolkit documentation and fixture-driven parser tests. Existing legacy CLI and evidence packager remain intact.
- Hardened profile sessions with post-workflow idle sampling, checkpointed gfxinfo capture, complete headline metric records, diagnostic capability probes, structured reports, representative fixtures, and expanded fake-device coverage.
