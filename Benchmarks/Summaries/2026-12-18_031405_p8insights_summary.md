# Benchmark batch 2026-12-18_031405_p8insights

## Environment

```json
{
  "date": "2026-12-18T03:14:05",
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
| B2 | default | 4000 | 2 | 3.609 [3.477-3.740] / 4.594 [4.348-4.840] / 10.416 [10.105-10.728] | 4.801 [4.523-5.080] / 6.844 [6.425-7.262] / 10.778 [10.418-11.138] | 222.0 | 8 | 0 |
| UB-1ms | default | 4000 | 2 | 2.923 [2.845-3.001] / 3.432 [3.304-3.560] / 3.798 [3.657-3.940] | 4.609 [4.605-4.613] / 5.593 [5.545-5.640] / 6.094 [5.954-6.233] | 225.0 | 8 | 0 |

Raw files: `Benchmarks/Raw/2026-12-18_031405_p8insights_*` (CSV, agent report and log per run) and `2026-12-18_031405_p8insights_manifest.json`.
