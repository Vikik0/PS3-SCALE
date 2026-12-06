# PS3 SCALE performance benchmark workflow

## Purpose

The benchmark screen compares an Original-mode session with a PS3 SCALE profile session for the same selected PS3 title and application version. It imports frame-time telemetry from an optional external CSV sensor; PS3 SCALE does not inject, install, or bundle that sensor.

Optional sensor reference: https://github.com/sagemono/VshFpsCounter

The upstream project describes its measurements as RSX flip-time based and writes session CSV files under:

`/dev_hdd0/tmp/wm_res/VshFpsCounter/sessions/`

## Capture procedure

1. Install and configure the optional sensor separately. PS3 SCALE does not distribute its PRX or overlay.
2. Select the game in PS3 SCALE and open **FPS Control**.
3. Press **R1: Benchmark** and select **Baseline / Original**.
4. Launch the game with no PS3 SCALE profile armed. Play a repeatable scene for at least 30–60 seconds, then exit the game so the sensor can close its CSV.
5. Return to the benchmark screen and press **Cross: Import latest CSV**.
6. For the optimized run, arm the exact supported PS3 SCALE profile, launch the same game and repeat the same scene/settings/duration. Exit the game.
7. Return to the benchmark screen, select **Optimized / Profile**, and import the latest CSV.
8. Press **Triangle: Export report**. The report is saved under:
   `/dev_hdd0/game/PS3SCALE1/USRDIR/benchmarks/<TITLEID>_<APPVER>_report.txt`

The app selects the newest CSV whose filename begins with the selected Title ID. It also validates the metadata Title ID inside the CSV, rejects malformed or out-of-range samples, and requires at least 15 seconds of usable samples. VshFpsCounter's metadata contains the Title ID but not APP_VER; PS3 SCALE associates the imported CSV with the APP_VER of the currently selected library entry. Confirm both captures used that exact game build, and clear old sensor sessions when changing builds. The app rejects reuse of the same CSV for both Original and Optimized roles. Post-warm-up zero-FPS samples are retained in the average and minimum-FPS calculation so short stalls are not silently discarded. Zero 1% / 0.1% low readings are also valid sensor results: an optimized zero against a positive baseline is classified as a regression, while a zero baseline low makes the comparison inconclusive (with no division by zero) rather than allowing a false improvement. The on-console comparison and exported report show that low metric as N/A when its baseline is zero, rather than displaying a misleading 0.00% change. Benchmark file paths reject unsafe Title ID / APP_VER components (including traversal-like dot sequences) before any read or write. Each record is stored separately by Title ID and APP_VER; records from different game versions cannot be compared.

## Metrics and interpretation

- Average FPS is the mean of the sensor's logged rolling-window `fps_avg` values after the first three warm-up samples.
- 1% low and 0.1% low are read from the final session-wide sensor values.
- Minimum/maximum FPS are the extrema reported by the sensor's rolling windows.
- Average frame time is derived from average FPS; frame-time standard deviation, pacing and dropped-frame percentage are averaged over the usable samples.
- The sensor defines frame pacing as the percentage of frames within ±2 ms of the target frame time; higher is better. Dropped-frame percentage represents missed VSync opportunities; lower is better.
- Hitch count is the highest rolling-window count observed in the CSV. It is not presented as a session-wide total.
- CPU/GPU temperatures are included as environmental context, not as proof of a GPU/CPU performance change.

The comparison uses conservative labels:
- **IMPROVEMENT** requires at least +3% average FPS, no decline in either 1% or 0.1% low, no more than +1 percentage point of dropped frames, and no more than a 2-point decline in frame pacing.
- **REGRESSION** is reported for at least -3% average FPS, -5% in either 1% or 0.1% low, +2 percentage points of dropped frames, or a 5-point frame-pacing decline.
- A moderate frame-pacing decline (more than 2 but less than 5 points), or any result that fails the improvement conditions without crossing a regression threshold, is **INCONCLUSIVE**.
- The comparison deliberately treats frame pacing and the 0.1% low as guardrails: a higher average FPS alone cannot label a profile an improvement.

A result is measurement evidence only. It does not prove that a profile caused the change. For a meaningful comparison, use the same game build, route, scene, display mode, settings, sensor configuration, and similar console temperatures. Because APP_VER is not embedded in the sensor CSV, verify the active build yourself. Repeat sessions when results are close to the thresholds.

## Validation boundary

Host tests cover CSV parsing, Title ID validation, sample bounds, warm-up handling, zero-FPS stall aggregation, persisted-record range checks, safe session paths, version-safe persistence, comparison thresholds, report formatting, malformed input rejection and sample fixtures. Actual RSX sensor behavior, PS3 file access and repeatability still require testing on a physical console.
