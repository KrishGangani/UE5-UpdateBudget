# Benchmark batch 2026-12-18_065932_stagec_smoke

## Environment

```json
{
  "date": "2026-12-18T06:59:32",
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
| B0 | default | 1000 | 2 | 4.848 [4.830-4.866] / 5.630 [5.592-5.669] / 6.621 [6.068-7.174] | 4.867 [4.840-4.894] / 5.601 [5.598-5.604] / 6.627 [5.943-7.311] | 1000.0 | 10 | 0 |
| UB | default | 1000 | 2 | 3.359 [3.343-3.375] / 4.135 [4.123-4.147] / 5.602 [5.439-5.765] | 3.755 [3.752-3.758] / 5.255 [5.222-5.289] / 5.838 [5.657-6.020] | 587.0 | 10 | 0 |

Raw files: `Benchmarks/Raw/2026-12-18_065932_stagec_smoke_*` (CSV, agent report and log per run) and `2026-12-18_065932_stagec_smoke_manifest.json`.
