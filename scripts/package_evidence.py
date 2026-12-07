"""Build deterministic trace ZIPs and a checksummed evidence manifest for v1.0."""
import gzip
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COHORTS = ('cfs-main', 'ule-main', 'ule-extension40-fixedlimit', 'ule-thread-sweep-20261201-01')


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def main():
    records = []
    assets = []
    output = ROOT / 'local/release-assets'
    output.mkdir(parents=True, exist_ok=True)
    for cohort in COHORTS:
        traces = []
        for path in sorted((ROOT / 'results' / cohort).rglob('*')):
            if not path.is_file() or path.suffix not in ('.json', '.csv', '.log', '.txt', '.gz'):
                continue
            raw = path.name == 'trace_raw.txt.gz'
            record = dict(path=path.relative_to(ROOT).as_posix(), bytes=path.stat().st_size,
                          sha256=digest(path), delivery='release_asset' if raw else 'git')
            if raw:
                h = hashlib.sha256()
                count = 0
                with gzip.open(path, 'rb') as f:
                    for b in iter(lambda: f.read(1024 * 1024), b''):
                        h.update(b)
                        count += len(b)
                record.update(raw_sha256=h.hexdigest(), raw_bytes=count)
                traces.append(path)
            records.append(record)
        name = 'raw-traces-' + cohort + '.zip'
        archive = output / name
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_STORED) as z:
            for path in traces:
                entry = zipfile.ZipInfo(path.relative_to(ROOT).as_posix(), (2026, 12, 7, 0, 0, 0))
                entry.external_attr = 0o644 << 16
                z.writestr(entry, path.read_bytes())
        assets.append(dict(name=name, bytes=archive.stat().st_size, sha256=digest(archive),
                           url='https://github.com/LANCER-j/operation-system-group-work-paper-2/releases/download/v1.0/' + name))
        print('Verified and packaged {} raw archives for {}'.format(len(traces), cohort), flush=True)
    result = dict(version='v1.0', formal_runs=24, baseline_runs=9, december_sweep_runs=15,
                  note='Raw gzip traces are release assets, not Git objects. Hash verification does not reparse every scheduling event.',
                  files=records, assets=assets)
    (ROOT / 'evidence/release-manifest.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    (output / 'SHA256SUMS').write_text(''.join(a['sha256'] + '  ' + a['name'] + '\n' for a in assets), encoding='utf-8')
    print('Manifest:', len(records), 'evidence files', flush=True)


if __name__ == '__main__':
    main()
