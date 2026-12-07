"""Audit and summarize the measured ULE concurrency sweep (no synthetic data)."""
import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import sys
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def interval_sum(times, values, start, end):
    """Independently integrate clipped increments instead of endpoint lookup."""
    assert times[0] <= start <= end <= times[-1]
    total = 0.0
    for i in range(1, len(times)):
        lo, hi = max(start, times[i-1]), min(end, times[i])
        if hi > lo:
            total += (values[i] - values[i-1]) * (hi-lo)/(times[i]-times[i-1])
    return total


def describe(values):
    return dict(n=len(values), mean=statistics.mean(values),
                sd=statistics.stdev(values), minimum=min(values), maximum=max(values))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('--project', type=Path, required=True)
    args = p.parse_args()
    root, project = args.root.resolve(), args.project.resolve()
    sys.path.insert(0, str(project/'experiment'))
    from analyze_results import analyze_run, read_curve, interpolate
    runs, signatures, source_hashes, binary_hashes, checksums = [], set(), set(), set(), set()
    environment_signatures = set()
    conditions = (1, 4, 16, 40, 80)
    markers = sorted(root.glob('threads-*/ULE_r*/run.json'))
    assert len(markers) == 15, 'Expected exactly 15 measured runs'
    for threads in conditions:
        cohort = root / ('threads-' + str(threads))
        assert len(list(cohort.glob('ULE_r*/run.json'))) == 3
        params = read_json(cohort/'parameters.json')
        assert params['threads'] == threads and params['runs'] == 3
        assert params['events'] == 10000 and params['table_size'] == 10000
        assert params['fibo_n'] == 40 and params['fibo_repeats'] == 100
        assert params['lead_seconds'] == 7 and params['cpu'] == 0
        assert params['accounting'] == 'trace' and params['smoke'] is False
        env = read_json(cohort/'environment.json')
        assert env['kernel_release'] == '4.9.0-paper02-ule'
        # Retain the full environment for inspection; compare stable fields below.
        environment_signatures.add(json.dumps({k: v for k, v in env.items()
                                               if k in ('kernel_release', 'kernel_config', 'cpuinfo',
                                                        'ktz_enabled', 'ktz_forced_timeslice',
                                                        'controller_affinity', 'versions')},
                                              sort_keys=True))
        build = read_json(cohort/'build.json')
        source_hashes.add(build['source_sha256'])
        binary_hashes.add(build['binary_sha256'])
        probe = read_json(cohort/'cpu_accounting_probe.json')
        assert probe['status'] == 'passed' and probe['accounting'] == 'trace'
        for marker in sorted(cohort.glob('ULE_r*/run.json')):
            directory = marker.parent
            result, signature = analyze_run(directory)
            signature.pop('threads')
            signatures.add(json.dumps(signature, sort_keys=True))
            assert signature['mysql_max_connections'] == '112'
            meta = read_json(marker)
            assert meta['returncodes'] == {'fibo': 0, 'sysbench': 0}
            command = next(c for c in meta['commands']
                           if c[-1] == 'run' and any(x.startswith('--events=') for x in c))
            assert '--threads=' + str(threads) in command
            assert '--events=10000' in command and '--table-size=10000' in command
            assert all(v == [0] for v in meta['observed_affinity'].values())
            assert meta['cpu_shares'] == {'fibo': '1024', 'database': '1024'}
            fibo = read_json(directory/'fibo.json')
            checksums.add(fibo['checksum'])
            raw = (directory/'sysbench_run.log').read_text()
            ignored = int(re.search(r'ignored errors:\s+(\d+)', raw).group(1))
            reconnects = int(re.search(r'reconnects:\s+(\d+)', raw).group(1))
            assert result['transactions'] == 10000 and reconnects == 0
            t, v = read_curve(directory/'cpu_samples.csv')
            start, end = result['window']['start_elapsed_s'], result['window']['end_elapsed_s']
            independently_summed = interval_sum(t, v, start, end)
            assert abs(independently_summed - result['fibo_residency_s_in_overlap']) < 1e-7
            row = dict(threads=threads, run=directory.relative_to(root).as_posix(),
                       fibo_share_pct=100*result['fibo_residency_share_in_overlap'],
                       overlap_seconds=end-start, fibo_wall_seconds=result['fibo_wall_s'],
                       longest_flat_seconds=result['longest_flat_sampled_interval']['seconds'],
                       tps=result['transactions_per_s'], latency_ms=result['latency_avg_ms'],
                       ignored_errors=ignored, reconnects=reconnects,
                       fibo_outlasts_database=result['fibo_alive_for_entire_sysbench_window'])
            rows = list(csv.DictReader((directory/'cpu_samples.csv').open()))
            database = [float(r['database_cpu_s']) for r in rows]
            row['database_share_pct'] = 100*interval_sum(t, database, start, end)/(end-start)
            row['other_or_idle_share_pct'] = 100-row['fibo_share_pct']-row['database_share_pct']
            assert row['other_or_idle_share_pct'] >= -0.01
            # Report all available predeclared fixed windows, not one chosen by result.
            for seconds in (5, 10, 20):
                name = 'first_{}_seconds_fibo_share_pct'.format(seconds)
                if end-start >= seconds:
                    delta = interpolate(t, v, start+seconds)-interpolate(t, v, start)
                    assert abs(delta - interval_sum(t, v, start, start+seconds)) < 1e-7
                    row[name] = 100*delta/seconds
                else:
                    row[name] = None
            runs.append(row)
    assert len(signatures) == 1, 'Unexpected parameter changes beyond thread count'
    assert len(source_hashes) == len(binary_hashes) == len(checksums) == 1
    assert len(environment_signatures) == 1, 'Stable environment fields changed'
    numeric = ('fibo_share_pct', 'database_share_pct', 'other_or_idle_share_pct',
               'overlap_seconds', 'fibo_wall_seconds', 'longest_flat_seconds', 'tps',
               'latency_ms', 'ignored_errors')
    common_windows = [sec for sec in (5, 10, 20)
                      if all(r['first_{}_seconds_fibo_share_pct'.format(sec)] is not None for r in runs)]
    groups = []
    for threads in conditions:
        group = [r for r in runs if r['threads'] == threads]
        metrics = {key: describe([r[key] for r in group]) for key in numeric}
        for sec in common_windows:
            key = 'first_{}_seconds_fibo_share_pct'.format(sec)
            metrics[key] = describe([r[key] for r in group])
        groups.append(dict(threads=threads, n=3, metrics=metrics,
                           runs_below_five_percent=sum(r['fibo_share_pct'] < 5 for r in group)))
    limitations = [
        'Only this adapted ULE kernel and fixed database workload were tested; no new CFS control.',
        'Five thread counts and three repeats each do not establish a universal sufficient condition.',
        'Actual cohort order was 16, 1, 4, 80, 40 after the user prioritized 4 threads; individual trials were not randomized.',
        'Host power, thermal state and background activity were not controlled.',
        'Scheduled residency includes possible interrupts and guest descheduling; it is not strict process CPU time.',
        'Finite flat intervals do not prove unbounded starvation.',
        'Sysbench threads are client concurrency; MySQL has additional threads, so this is not the full scheduler runnable-thread ratio.',
        'Ignored SQL errors are reported; specific codes and ULE interactivity classifications were not instrumented.',
        'Full-run TPS can include time after Fibo completion; Fibo shares use only joint-alive time.'
    ]
    output = dict(status='passed', formal_runs=len(runs), groups=groups, runs=runs,
                  actual_cohort_order=[16,1,4,80,40],
                  common_fixed_windows_seconds=common_windows,
                  fibo_source_sha256=next(iter(source_hashes)), fibo_binary_sha256=next(iter(binary_hashes)),
                  only_parameter_changed='threads', mysql_max_connections=112,
                  severe_deprivation_threshold_pct=5, limitations=limitations)
    (root/'sweep-analysis.json').write_text(json.dumps(output, indent=2), encoding='utf-8')
    with (root/'run-metrics.csv').open('w', newline='', encoding='utf-8') as f:
        writer=csv.DictWriter(f, fieldnames=list(runs[0])); writer.writeheader(); writer.writerows(runs)
    with (root/'summary.csv').open('w', newline='', encoding='utf-8') as f:
        writer=csv.writer(f); writer.writerow(['threads','n','fibo_share_mean_pct','fibo_share_sd_pp',
                                             'tps_mean','tps_sd','latency_mean_ms','latency_sd_ms'])
        for g in groups:
            m=g['metrics']; writer.writerow([g['threads'],g['n'],m['fibo_share_pct']['mean'],
                m['fibo_share_pct']['sd'],m['tps']['mean'],m['tps']['sd'],m['latency_ms']['mean'],m['latency_ms']['sd']])
    manifest=[]
    for path in sorted(root.glob('threads-*/*')):
        selected = list(path.glob('*')) if path.is_dir() else [path]
        for f in selected:
            if f.is_file() and f.suffix in ('.json','.csv','.log','.txt'):
                manifest.append(dict(path=f.relative_to(root).as_posix(),bytes=f.stat().st_size,
                                     sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    (root/'analysis-input-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps(dict(status=output['status'],groups=groups,common_windows=common_windows),indent=2))


if __name__ == '__main__':
    main()
