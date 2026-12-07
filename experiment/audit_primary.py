#!/usr/bin/env python3
"""Read-only audit: python3 audit_primary.py CFS80_DIR ULE80_DIR ULE40_DIR.

Reads bounded JSON, CSV and text logs only; never reads the large raw trace.
Writes one JSON document to stdout. Exit 0 means all required checks passed;
exit 2 means incomplete data or a failed check. Missing runs are never invented.
Compatible with Python 3.6.
"""
import argparse
import bisect
import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path


ROLES = (("cfs80", "cfs", 80), ("ule80", "ule", 80), ("ule40", "ule", 40))
NAMES = ("fibo", "mysql", "sysbench")
LOSS_KEYS = ("overrun", "commit overrun", "dropped events")
ISSUES = []


def check(condition, scope, name, detail=None):
    if not condition:
        ISSUES.append({"scope": scope, "check": name, "detail": detail})
    return bool(condition)


def read_json(path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def stats(values):
    if not values:
        return {"n": 0, "mean": None, "sample_stddev": None, "sum": 0}
    avg = sum(values) / len(values)
    sd = math.sqrt(sum((value - avg) ** 2 for value in values) / (len(values) - 1)) if len(values) > 1 else None
    return {"n": len(values), "mean": avg, "sample_stddev": sd, "sum": sum(values)}


def close(a, b, tolerance=1e-6):
    return math.isfinite(float(a)) and math.isfinite(float(b)) and abs(float(a) - float(b)) <= tolerance


def config_lines(text):
    return sorted(line for line in text.splitlines()
                  if (line.startswith("CONFIG_") or re.match(r"# CONFIG_\w+ is not set$", line))
                  and not line.startswith("CONFIG_LOCALVERSION="))


def cpu_identity(text):
    keys = {"processor", "vendor_id", "cpu family", "model", "model name", "flags",
            "siblings", "cpu cores", "physical id", "core id", "apicid", "initial apicid"}
    result = []
    for block in text.strip().split("\n\n"):
        fields = {}
        for line in block.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                if key.strip() in keys:
                    fields[key.strip()] = value.strip()
        if fields:
            result.append(fields)
    return result


def numeric_match(pattern, text, kind=float):
    match = re.search(pattern, text, re.S)
    if match is None:
        raise ValueError("Required Sysbench statistic missing: " + pattern)
    return kind(match.group(1))


def mysql_options(commands):
    servers = [command for command in commands
               if command and Path(command[0]).name == "mysqld"
               and "--initialize-insecure" not in command]
    if len(servers) != 1:
        raise ValueError("Expected exactly one private MySQL server command")
    options = {}
    for token in servers[0][1:]:
        key, separator, value = token.partition("=")
        options[key] = value if separator else True
    volatile = ("--datadir", "--socket", "--pid-file", "--log-error")
    return {key: value for key, value in options.items() if key not in volatile}


def interpolate(times, values, point):
    if point < times[0] - 1e-9 or point > times[-1] + 1e-9:
        raise ValueError("Window boundary outside recorded CSV; extrapolation forbidden")
    index = bisect.bisect_right(times, point) - 1
    if index < 0:
        return values[0]
    if index >= len(times) - 1:
        return values[-1]
    fraction = (point - times[index]) / (times[index + 1] - times[index])
    return values[index] + fraction * (values[index + 1] - values[index])


def fixed_window(seconds, run, parameters, times, series, scope):
    start = float(run["sysbench_launch_elapsed_s"])
    end = start + seconds
    exit_time = min(float(run["sysbench_end_elapsed_s"]), float(run["fibo_end_elapsed_s"]))
    # Do not silently shorten a requested fixed common window.  The explicit
    # margin also excludes a final polling interval around observed exit.
    margin = max(0.2, 2 * float(parameters["interval"]))
    alive = (float(run["fibo_launch_elapsed_s"]) <= start
             and end + margin <= exit_time
             and times[0] <= start and times[-1] >= end)
    result = {"requested_seconds": seconds, "start_elapsed_s": start,
              "end_elapsed_s": end, "recorded_earliest_exit_s": exit_time,
              "exit_margin_s": exit_time - end, "required_exit_margin_s": margin,
              "both_alive_by_recorded_lifetimes": alive,
              "boundary_method": "piecewise_linear_interpolation",
              "lifetime_evidence": "run.json observed lifetimes; exits have polling uncertainty"}
    if not check(alive, scope, "fixed_{}s_window_fully_alive".format(seconds), result):
        result["status"] = "invalid_window"
        return result
    residence = {}
    for name in NAMES:
        residence[name] = interpolate(times, series[name], end) - interpolate(times, series[name], start)
    residence["database"] = residence["mysql"] + residence["sysbench"]
    result.update({"status": "valid", "residency_seconds": residence,
                   "residency_share": {name: value / seconds for name, value in residence.items()}})
    return result


def audit_run(path, role, scheduler, threads, parameters, expected_limit):
    scope = role + "/" + path.name
    before = len(ISSUES)
    run = read_json(path / "run.json")
    trace = read_json(path / "trace_metadata.json")
    fibo = read_json(path / "fibo.json")
    log = (path / "sysbench_run.log").read_text(encoding="utf-8")
    counts = {
        "transactions": numeric_match(r"transactions:\s+(\d+)", log, int),
        "ignored_errors": numeric_match(r"ignored errors:\s+(\d+)", log, int),
        "reconnects": numeric_match(r"reconnects:\s+(\d+)", log, int),
        "sql_read": numeric_match(r"queries performed:.*?read:\s+(\d+)", log, int),
        "sql_write": numeric_match(r"queries performed:.*?write:\s+(\d+)", log, int),
        "sql_other": numeric_match(r"queries performed:.*?other:\s+(\d+)", log, int),
        "sql_total": numeric_match(r"queries performed:.*?total:\s+(\d+)", log, int),
    }
    performance = {
        "transactions_per_s": numeric_match(r"transactions:\s+\d+\s+\(([\d.]+) per sec\.\)", log),
        "latency_avg_ms": numeric_match(r"Latency \(ms\):.*?avg:\s+([\d.]+)", log),
        "sysbench_total_s": numeric_match(r"total time:\s+([\d.]+)s", log),
        "fibo_wall_s": float(fibo["wall_seconds"]),
    }
    check(run["status"] == "completed", scope, "completed", run.get("status"))
    check(run.get("returncodes") == {"fibo": 0, "sysbench": 0}, scope, "zero_exit_codes", run.get("returncodes"))
    check(run.get("scheduler") == scheduler and run.get("smoke") is False,
          scope, "scheduler_and_formal_status")
    check(run.get("accounting") == "trace" and run.get("authoritative_cpu_source") == "sched_switch_trace"
          and run.get("proc_counters_valid_for_analysis") is False, scope, "trace_is_authoritative")
    check(counts["transactions"] == int(parameters["events"]), scope, "completed_transaction_budget", counts["transactions"])
    check(counts["sql_total"] == counts["sql_read"] + counts["sql_write"] + counts["sql_other"],
          scope, "sql_count_reconciliation", counts)
    check(fibo["n"] == parameters["fibo_n"] and fibo["repeats"] == parameters["fibo_repeats"],
          scope, "fibo_workload_matches_parameters")
    check(all(run.get("observed_affinity", {}).get(name) == [parameters["cpu"]] for name in NAMES),
          scope, "all_workloads_on_target_cpu", run.get("observed_affinity"))
    check(run.get("cpu_shares") == {"database": "1024", "fibo": "1024"},
          scope, "equal_cgroup_cpu_shares", run.get("cpu_shares"))
    membership = run.get("observed_cgroups", {})
    mysql_cpu_group = [line for line in membership.get("mysql", "").splitlines()
                       if ":" in line and "cpu" in line.split(":")[1].split(",")]
    if check(len(mysql_cpu_group) == 1, scope, "mysql_cpu_controller_membership"):
        group_path = mysql_cpu_group[0].split(":", 2)[2]
        check(group_path.endswith("/database"), scope, "mysql_database_group", group_path)
        for name, expected in (("sysbench", group_path), ("fibo", group_path.rsplit("/", 1)[0] + "/fibo")):
            groups = [line.split(":", 2)[2] for line in membership.get(name, "").splitlines()
                      if ":" in line and "cpu" in line.split(":")[1].split(",")]
            check(groups == [expected], scope, name + "_cpu_group", groups)
    options = mysql_options(run["commands"])
    check(options.get("--max-connections") == str(expected_limit), scope,
          "mysql_max_connections_fixed", options.get("--max-connections"))
    sysbench = [command for command in run["commands"]
                if command and Path(command[0]).name == "sysbench" and command[-1] == "run"]
    if check(len(sysbench) == 1, scope, "one_sysbench_run_command"):
        check("--threads=" + str(threads) in sysbench[0]
              and "--events=" + str(parameters["events"]) in sysbench[0],
              scope, "actual_sysbench_threads_and_events")
    check(trace.get("status") == "completed", scope, "trace_completed")
    check(trace.get("measurement") == "scheduled_residency_seconds", scope, "trace_measurement_definition")
    check(trace.get("roots") == run.get("pids"), scope, "trace_root_pids_match_workloads")
    check(trace.get("cpu") == parameters["cpu"] and "[mono]" in trace.get("trace_clock", ""),
          scope, "trace_cpu_and_clock")
    mask = trace["tracing_cpumask"].replace("\x00", "").replace(",", "").strip()
    check(int(mask, 16) == 1 << parameters["cpu"], scope, "trace_cpu_mask", mask)
    counters = {key: int(trace["cpu_stats"][key]) for key in LOSS_KEYS}
    stats_text = (path / "trace_cpu_stats.txt").read_text(encoding="utf-8")
    text_stats = dict(line.split(":", 1) for line in stats_text.splitlines() if ":" in line)
    check(all(value == 0 for value in counters.values()), scope, "zero_trace_loss", counters)
    check(all(int(text_stats[key].strip()) == counters[key] for key in LOSS_KEYS), scope, "trace_stats_text_matches_json")
    check(trace["recording_started_monotonic"] <= trace["origin_monotonic"] < trace["end_monotonic"]
          <= trace["recording_stopped_monotonic"], scope, "trace_covers_measurement_window")
    check((path / "trace_raw.txt").is_file() or (path / "trace_raw.txt.gz").is_file(), scope, "raw_trace_preserved")
    with (path / "cpu_samples.csv").open(encoding="utf-8", newline="") as source:
        samples = list(csv.DictReader(source))
    if len(samples) < 2:
        raise ValueError("At least two CPU sample rows are required")
    times = [float(row["elapsed_s"]) for row in samples]
    series = {name: [float(row[name + "_cpu_s"]) for row in samples] for name in NAMES}
    check(all(math.isfinite(value) for value in times) and all(b > a for a, b in zip(times, times[1:])),
          scope, "strictly_increasing_sample_times")
    check(close(times[0], 0) and close(times[-1], trace["end_monotonic"] - trace["origin_monotonic"]),
          scope, "csv_time_bounds_match_trace")
    for name, values in series.items():
        check(all(math.isfinite(value) and value >= 0 for value in values)
              and all(b + 1e-9 >= a for a, b in zip(values, values[1:])), scope, name + "_cumulative_monotonic")
        check(close(values[-1], trace["parser"]["total_residency_s"][name])
              and close(values[-1], run["final_counters"][name + "_cpu_s"]), scope, name + "_final_counter_reconciliation")
    check(all(close(float(row["database_cpu_s"]), series["mysql"][index] + series["sysbench"][index])
              for index, row in enumerate(samples)), scope, "database_equals_mysql_plus_sysbench")
    check(all(sum(series[name][index] for name in NAMES) <= stamp + 1e-5 for index, stamp in enumerate(times)),
          scope, "no_more_than_one_cpu_of_residency")
    performance["fibo_total_residency_s"] = series["fibo"][-1]
    windows = {"first_15s": fixed_window(15, run, parameters, times, series, scope)}
    if threads == 80:
        windows["first_20s"] = fixed_window(20, run, parameters, times, series, scope)
    return {"run": str(path), "status": run["status"], "returncodes": run.get("returncodes"),
            "all_checks_passed": len(ISSUES) == before, "counts": counts, "performance": performance,
            "fibo_checksum": fibo["checksum"], "mysql_effective_options": options,
            "trace_loss_counters": counters, "trace_stats": trace["cpu_stats"],
            "trace_switch_events": trace["parser"]["switch_events"],
            "trace_fork_events": trace["parser"]["fork_events"], "fixed_windows": windows,
            "sysbench_only_tail_after_fibo_s": max(0.0, run["sysbench_end_elapsed_s"] - run["fibo_end_elapsed_s"]),
            "raw_trace_content_independently_reparsed": False}


def audit_dataset(path, role, scheduler, threads, expected_limit):
    if not path.is_dir():
        check(False, role, "dataset_directory_exists", str(path))
        return {"role": role, "directory": str(path), "status": "missing_directory", "runs": []}
    before = len(ISSUES)
    parameters = read_json(path / "parameters.json")
    environment = read_json(path / "environment.json")
    build = read_json(path / "build.json")
    check(parameters.get("scheduler") == scheduler and parameters.get("threads") == threads,
          role, "expected_role_parameters", parameters)
    check(parameters.get("runs") == 3 and parameters.get("smoke") is False and parameters.get("accounting") == "trace",
          role, "three_formal_trace_runs_configured")
    normalized_config = config_lines(environment["kernel_config"])
    required = ("CONFIG_RT_GROUP_SCHED=y", "CONFIG_FAIR_GROUP_SCHED=y", "CONFIG_CGROUP_SCHED=y",
                "CONFIG_SMP=y", "CONFIG_FTRACE=y", "CONFIG_EVENT_TRACING=y", "CONFIG_DEBUG_FS=y")
    check(all(setting in normalized_config for setting in required), role, "required_kernel_config")
    check(environment["kernel_release"] == "4.9.0-paper02-" + scheduler, role, "kernel_release_identity")
    check(environment.get("ktz_enabled") == ("1" if scheduler == "ule" else "absent"), role, "runtime_scheduler_identity")
    source = path.parent.parent / "experiment" / "fibo.c"
    source_check = None
    if source.is_file():
        source_check = hashlib.sha256(source.read_bytes()).hexdigest()
        check(source_check == build["source_sha256"], role, "exported_fibo_source_hash")
    binary = path / "fibo"
    binary_check = None
    if binary.is_file():
        binary_check = hashlib.sha256(binary.read_bytes()).hexdigest()
        check(binary_check == build["binary_sha256"], role, "actual_fibo_binary_hash")
    run_files = sorted(path.glob("*/run.json"))
    check(len(run_files) == 3, role, "exactly_three_run_records", len(run_files))
    runs = []
    for run_file in run_files:
        try:
            runs.append(audit_run(run_file.parent, role, scheduler, threads, parameters, expected_limit))
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            check(False, role + "/" + run_file.parent.name, "read_and_validate_run", str(error))
            runs.append({"run": str(run_file.parent), "status": "audit_failed", "error": str(error)})
    available = [run for run in runs if "counts" in run]
    summaries = {}
    for category in ("counts", "performance"):
        keys = set(key for run in available for key in run[category])
        summaries[category] = {key: stats([run[category][key] for run in available if key in run[category]])
                               for key in sorted(keys)}
    summaries["sysbench_only_tail_after_fibo_s"] = stats([run["sysbench_only_tail_after_fibo_s"] for run in available])
    summaries["fixed_windows"] = {}
    for window_name in ("first_15s", "first_20s"):
        valid = [run["fixed_windows"][window_name] for run in available
                 if run["fixed_windows"].get(window_name, {}).get("status") == "valid"]
        if valid:
            summaries["fixed_windows"][window_name] = {
                "n_fully_alive_runs": len(valid),
                "residency_seconds": {name: stats([window["residency_seconds"][name] for window in valid])
                                      for name in NAMES + ("database",)},
                "residency_share": {name: stats([window["residency_share"][name] for window in valid])
                                    for name in NAMES + ("database",)}}
    return {"role": role, "directory": str(path), "status": "passed" if len(ISSUES) == before else "failed",
            "parameters": parameters, "runs": runs, "summary": summaries,
            "binary_evidence": {"recorded_binary_sha256": build["binary_sha256"],
                                "recorded_source_sha256": build["source_sha256"],
                                "independently_hashed_exported_source": source_check,
                                "independently_hashed_exported_binary": binary_check},
            "normalized_config_sha256": hashlib.sha256("\n".join(normalized_config).encode()).hexdigest(),
            "normalized_config": normalized_config, "software_versions": environment["versions"],
            "cpu_identity": cpu_identity(environment["cpuinfo"]),
            "os_release": environment["os_release"], "boot_command_line": environment["boot_command_line"],
            "controller_affinity": environment.get("controller_affinity")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", type=Path, nargs=3, metavar="DIR",
                        help="In order: CFS80, ULE80, new ULE40 fixed-limit dataset")
    parser.add_argument("--mysql-max-connections", type=int, default=112)
    args = parser.parse_args()
    datasets = []
    for path, (role, scheduler, threads) in zip(args.directories, ROLES):
        try:
            datasets.append(audit_dataset(path.resolve(), role, scheduler, threads, args.mysql_max_connections))
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            check(False, role, "read_dataset_metadata", str(error))
            datasets.append({"role": role, "directory": str(path.resolve()), "status": "audit_failed", "error": str(error), "runs": []})
    comparable = [dataset for dataset in datasets if "parameters" in dataset]
    compared_keys = ("normalized_config_sha256", "software_versions", "cpu_identity", "os_release",
                     "boot_command_line", "controller_affinity")
    cross = {}
    if comparable:
        base = comparable[0]
        for key in compared_keys:
            cross[key + "_matches"] = check(all(dataset[key] == base[key] for dataset in comparable),
                                           "cross_dataset", key + "_matches")
        cross["recorded_fibo_binary_hashes_match"] = check(
            len({dataset["binary_evidence"]["recorded_binary_sha256"] for dataset in comparable}) == 1,
            "cross_dataset", "recorded_fibo_binary_hashes_match")
        cross["recorded_fibo_source_hashes_match"] = check(
            len({dataset["binary_evidence"]["recorded_source_sha256"] for dataset in comparable}) == 1,
            "cross_dataset", "recorded_fibo_source_hashes_match")
        effective = []
        for dataset in comparable:
            # Output destinations and declared scheduler/thread count are the
            # intended differences.  The server limit is verified from actual
            # commands, including datasets predating a new CLI limit option.
            excluded = {"output", "scheduler", "threads", "status", "max_connections", "mysql_max_connections"}
            normalized = {key: value for key, value in dataset["parameters"].items() if key not in excluded}
            effective.append(normalized)
        cross["other_parameters_match"] = check(all(value == effective[0] for value in effective),
                                               "cross_dataset", "other_parameters_match", effective)
        all_runs = [run for dataset in comparable for run in dataset["runs"] if "mysql_effective_options" in run]
        cross["all_mysql_effective_options_match"] = check(
            bool(all_runs) and all(run["mysql_effective_options"] == all_runs[0]["mysql_effective_options"] for run in all_runs),
            "cross_dataset", "all_mysql_effective_options_match")
        cross["fibo_checksums_match"] = check(len({run["fibo_checksum"] for run in all_runs}) == 1,
                                             "cross_dataset", "fibo_checksums_match")
    count = sum(run.get("status") == "completed" for dataset in datasets for run in dataset["runs"])
    check(count == 9, "primary", "exactly_nine_completed_runs", count)
    for dataset in datasets:
        dataset.pop("normalized_config", None)  # Full configuration remains in the source environment.json.
    result = {"status": "passed" if not ISSUES else "incomplete_or_failed", "primary_completed_run_count": count,
              "expected_mysql_max_connections": args.mysql_max_connections, "datasets": datasets,
              "cross_dataset_checks": cross, "issues": ISSUES,
              "limitations": [
                  "Read-only audit; missing datasets or runs are never synthesized.",
                  "Raw trace files are checked for existence but are not reread; integrity counters come from retained trace statistics.",
                  "Binary identity uses build-time hashes unless an exported executable is present for independent hashing.",
                  "Trace durations are scheduled residency, including interrupts and possible guest descheduling, not exact process CPU accounting.",
                  "Fixed windows are never clipped; all must fit both recorded lifetimes with at least two sampling intervals of exit margin.",
                  "Observed exit timestamps have polling uncertainty; CSV boundaries use linear interpolation at the saved sampling resolution.",
                  "Ignored/retried errors are reported without inferring their specific database error type.",
                  "Whole-run Sysbench throughput can include a Fibo-free tail in CFS; fixed-window residency is a separate measure."]}
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
    return 0 if not ISSUES else 2


if __name__ == "__main__":
    sys.exit(main())
