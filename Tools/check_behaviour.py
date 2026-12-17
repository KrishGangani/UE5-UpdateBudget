"""P01 UpdateBudget - SC6 "behaviour stays correct": every run of a batch against the every-frame reference (B0).

Usage: python -I check_behaviour.py <batch>        (<batch> may be "latest:<label>", as in check_stability.py)
Writes Benchmarks/Summaries/<batch>_behaviour.md. Reads only the batch's manifest, CSV metadata and agent reports.

Why B0 is the reference: B0 updates every agent every frame, and with the fixed step every run simulates the same frames,
so B0's agent report is the exact "every-frame" behaviour (the B0 runs of a batch must agree with each other to the
printed precision; checked). Any other configuration updates an agent on a subset of those frames, with the accumulated
delta (02 section 9). Per agent (same index = same seed, same patrol circle) at the end of the run:

  position error   |p_run - p_ref| in cm (x, y; z is constant). SC6 tolerance = patrol speed x (max staleness + 1 frame):
                   an agent may be one staleness bound behind the reference on its circle, never more. Patrol speed =
                   patrolradius x patrolangularspeed, read from the report header; the max staleness from the capture's
                   ubmaxstaleness metadata. 150 cm/s x 0.5167 s = 77.5 cm with the defaults.
  time drift       (patrol_time_run - patrol_time_ref) - (last_update_run - last_update_ref), in ms: patrol time lost or
                   gained beyond the agent simply being staler. Must be 0 up to rounding (|drift| <= 0.1 ms): the
                   accumulated delta must never lose time, however rarely an agent runs.
  first alert      first_alert_run - first_alert_ref (s) for agents that saw the player in both runs. A run's updates
                   are a subset of B0's frames, so a delay is never negative and an alert B0 didn't have is impossible
                   (both counted; must be 0). An alert episode that lasted at least the staleness bound in B0 must be
                   noticed within the bound (an agent can't go longer without an update, SC2): a later first alert is a
                   violation. A shorter episode can be missed between two updates: counted, not a violation (sampling).
                   An episode still running at the end counts as long only if it began at least one bound before the
                   report, so a run is never blamed for an alert the reference saw in its last fraction of a second.

The SC6 verdict applies to UpdateBudget configurations (UB, UB-<b>ms): the tolerance is UB's staleness bound. Baselines
are shown against the same tolerance for comparison; B2 and B3 have no such bound (their far interval is fixed), so
"over" there is a property of the baseline, not a failure of SC6.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import statistics
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import csv_stats  # noqa: E402
import check_stability  # noqa: E402  (resolve_batch)
import run_bench  # noqa: E402  (is_failure)

PROJECT = os.path.dirname(TOOLS)
RAW = os.path.join(PROJECT, "Benchmarks", "Raw")
SUMMARIES = os.path.join(PROJECT, "Benchmarks", "Summaries")
DRIFT_LIMIT_MS = 0.1
REFERENCE_AGREEMENT_CM = 0.01   # B0 runs must agree to the report's printed precision (4 decimals)


def read_report(path: str) -> tuple[dict, dict[int, dict]]:
    """Header values (key=value pairs of the '#' line) and the agents by index (destroyed agents skipped)."""
    with open(path, newline="", encoding="utf-8") as handle:
        header = dict(re.findall(r"(\w+)=(\S+)", handle.readline()))
        rows = list(csv.DictReader(handle))
    agents = {}
    for row in rows:
        if row.get("x"):
            agents[int(row["index"])] = {key: float(value) for key, value in row.items() if key != "index" and value != ""}
    return header, agents


def percentile(values: list[float], p: float) -> float:
    return csv_stats.percentile(sorted(values), p) if values else math.nan


def compare(run: dict[int, dict], ref: dict[int, dict], bound_s: float, ref_end_time: float) -> dict:
    errors, drifts, delays = [], [], []
    late = missed_short = extra = negative = 0
    for index, r in ref.items():
        a = run.get(index)
        if a is None:
            continue
        errors.append(math.hypot(a["x"] - r["x"], a["y"] - r["y"]))
        drifts.append(((a["patrol_time"] - r["patrol_time"]) - (a["last_update"] - r["last_update"])) * 1000.0)
        ref_alert, run_alert = r.get("first_alert", -1.0), a.get("first_alert", -1.0)
        if ref_alert < 0.0:
            extra += 1 if run_alert >= 0.0 else 0
            continue
        ref_end = r.get("first_alert_end", -1.0)
        long_episode = ((ref_end if ref_end >= 0.0 else ref_end_time) - ref_alert) >= bound_s
        if run_alert < 0.0:
            if long_episode:
                late += 1
            else:
                missed_short += 1
            continue
        delay = run_alert - ref_alert
        negative += 1 if delay < -1e-6 else 0
        if delay > bound_s + 1e-6:
            if long_episode:
                late += 1
            else:
                missed_short += 1   # noticed only in a later episode: the first was shorter than the bound
            continue
        delays.append(delay * 1000.0)
    return {"agents": len(errors), "max_error": max(errors) if errors else math.nan, "p99_error": percentile(errors, 99),
            "max_drift": max((abs(d) for d in drifts), default=math.nan), "alerts": len(delays) + late + missed_short,
            "max_delay": max(delays) if delays else 0.0, "p99_delay": percentile(delays, 99) if delays else 0.0,
            "late": late, "missed_short": missed_short, "extra": extra, "negative": negative}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("batch")
    parser.add_argument("--fps", type=float, default=60.0, help="the fixed step of the runs")
    args = parser.parse_args(argv)
    batch = check_stability.resolve_batch(args.batch)
    with open(os.path.join(RAW, batch + "_manifest.json"), encoding="utf-8") as handle:
        manifest = json.load(handle)
    runs = [r for r in manifest["runs"] if not r.get("priming") and not run_bench.is_failure(r) and r.get("agents_report")]

    lines = [f"# SC6 behaviour check: {batch}", "",
             "Generated by `Tools/check_behaviour.py` from the agent reports (end of run, every agent). Reference: the "
             "batch's first B0 run at the same N (every agent every frame). Per configuration: the worst value over its "
             "runs. Tolerance = patrol speed x (max staleness + 1 frame). Delays are of the first Patrol -> Alert "
             "transition.", ""]
    problems: list[str] = []
    results = []
    for agents in sorted({r["agents"] for r in runs}):
        group = [r for r in runs if r["agents"] == agents]
        references = [r for r in group if r["config"] == "B0"]
        if not references:
            problems.append(f"N = {agents}: no B0 run, so no reference")
            continue
        ref_header, ref = read_report(os.path.join(RAW, references[0]["agents_report"]))
        metadata = csv_stats.load_capture(os.path.join(RAW, references[0]["capture"]))[2]
        bound_s = float(metadata["ubmaxstaleness"]) + 1.0 / args.fps
        speed = float(ref_header["patrolradius"]) * float(ref_header["patrolangularspeed"])
        tolerance = speed * bound_s
        ref_end_time = float(ref_header["reporttime"])
        for other in references[1:]:
            agreement = compare(read_report(os.path.join(RAW, other["agents_report"]))[1], ref, bound_s, ref_end_time)["max_error"]
            if not agreement <= REFERENCE_AGREEMENT_CM:
                problems.append(f"`{other['name']}` differs from the reference by {agreement:.4f} cm: B0 is not deterministic")
        by_config: dict[str, list[dict]] = {}
        for record in group:
            if record is references[0]:
                continue
            by_config.setdefault(record["config"], []).append(
                compare(read_report(os.path.join(RAW, record["agents_report"]))[1], ref, bound_s, ref_end_time))
        for config, compared in sorted(by_config.items()):
            worst = {key: (sum if key in ("late", "missed_short", "extra", "negative") else max)(c[key] for c in compared)
                     for key in compared[0]}
            worst["missed_short_median"] = statistics.median(c["missed_short"] for c in compared)
            verdict = (worst["max_error"] <= tolerance and worst["max_drift"] <= DRIFT_LIMIT_MS and worst["late"] == 0
                       and worst["extra"] == 0 and worst["negative"] == 0)
            results.append((agents, config, len(compared), tolerance, worst, verdict, config.startswith("UB")))

    lines += ["| N | Config | Runs | Max position error (cm) | p99 (cm) | Tolerance (cm) | Max time drift (ms) | First alerts "
              "in reference | Max alert delay (ms) | p99 delay (ms) | Late (violations) | Short episodes missed (median per run) "
              "| Impossible (extra / negative) | SC6 |", "|" + "---|" * 14]
    for agents, config, count, tolerance, w, verdict, is_ub in results:
        mark = ("PASS" if verdict else "FAIL") if is_ub else ("baseline: within" if verdict else "baseline: over")
        lines.append(f"| {agents} | {config} | {count} | {w['max_error']:.2f} | {w['p99_error']:.2f} | {tolerance:.1f} | "
                     f"{w['max_drift']:.4f} | {w['alerts']} | {w['max_delay']:.1f} | {w['p99_delay']:.1f} | {w['late']} | "
                     f"{w['missed_short_median']:g} | {w['extra']} / {w['negative']} | {mark} |")
    if problems:
        lines += ["", "**Problems:**", ""] + [f"- {p}" for p in problems]
    os.makedirs(SUMMARIES, exist_ok=True)
    out = os.path.join(SUMMARIES, batch + "_behaviour.md")
    with open(out, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    print("behaviour check:", out)
    ub_results = [r for r in results if r[-1]]
    return 0 if ub_results and all(r[-2] for r in ub_results) and not problems else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
