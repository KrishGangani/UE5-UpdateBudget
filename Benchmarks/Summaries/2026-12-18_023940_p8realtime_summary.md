# Benchmark batch 2026-12-18_023940_p8realtime

## Environment

```json
{
  "date": "2026-12-18T02:39:40",
  "engine": "5.8.4 (CL 58902052)",
  "build_config": "Development (packaged)",
  "compiler": "MSVC 14.44.35229, Windows SDK 10.0.22621.0",
  "cpu": "Intel(R) Core(TM) i7-14650HX",
  "gpus": "Intel(R) UHD Graphics (driver 32.0.101.7088); NVIDIA GeForce RTX 5070 Laptop GPU (driver 32.0.16.2147)",
  "ram_gb": "31.6",
  "os": "Microsoft Windows 11 Home Single Language build 26300",
  "power_plan": "Power Scheme GUID: 6fecc5ae-f350-48a5-b669-b472cb895ccf  (Turbo)",
  "on_ac_power": true,
  "resolution": "1280x720 windowed, default scalability",
  "common_args": "-windowed -ResX=1280 -ResY=720 -nosound -unattended -traceautostart=0 -deterministic -FPS=60 -novsync -UBExit -csvStartOnEvent=BenchStart -csvStopOnEvent=BenchEnd",
  "cpu_affinity": "0xFFFF (performance cores only; hybrid CPU)"
}
```

## Results over the whole capture

Each cell: median across runs of each run's statistic, then [min-max across runs].

| Config | Work | N | Runs | GameThreadTime median / p95 / p99 (ms) | FrameTime median / p95 / p99 (ms) | UpdatesRun median | PSO events | Log errors |
|---|---|---|---|---|---|---|---|---|
| B2 | default | 4000 | 5 | 2.685 [2.485-2.709] / 3.480 [3.419-3.536] / 6.517 [6.046-7.055] | 4.989 [4.857-5.207] / 5.991 [5.845-6.190] / 8.601 [8.341-8.629] | 90.0 | 25 | 0 |
| B3 | default | 4000 | 5 | 2.681 [2.652-2.761] / 3.523 [3.494-3.628] / 6.944 [6.864-7.038] | 5.064 [4.956-5.095] / 6.068 [5.941-6.112] / 8.490 [8.419-8.776] | 91.0 | 25 | 0 |
| UB | default | 4000 | 5 | 3.946 [3.937-3.955] / 4.575 [4.519-4.591] / 4.835 [4.818-4.868] | 5.030 [4.964-5.072] / 5.988 [5.917-6.003] / 6.421 [6.377-6.447] | 486.0 | 25 | 0 |
| UB-0ms | default | 4000 | 5 | 2.175 [2.040-2.199] / 2.963 [2.843-3.022] / 5.464 [4.731-5.736] | 4.941 [4.858-5.000] / 5.903 [5.789-5.947] / 7.614 [7.062-7.766] | 31.0 | 25 | 0 |
| UB-1ms | default | 4000 | 5 | 2.978 [2.881-3.006] / 3.516 [3.408-3.532] / 3.770 [3.662-3.808] | 5.050 [4.979-5.119] / 5.954 [5.854-6.027] / 6.384 [6.275-6.485] | 240.0 | 25 | 0 |

Raw files: `Benchmarks/Raw/2026-12-18_023940_p8realtime_*` (CSV, agent report and log per run) and `2026-12-18_023940_p8realtime_manifest.json`.
