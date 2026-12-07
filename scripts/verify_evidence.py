"""Verify the release's evidence manifest; raw traces are optional release assets."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--include-raw', action='store_true', help='Also verify downloaded raw gzip traces')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'evidence/release-manifest.json').read_text(encoding='utf-8'))
    checked = 0
    for item in manifest['files']:
        if item['delivery'] == 'release_asset' and not args.include_raw:
            continue
        p = root / item['path']
        if not p.is_file() or p.stat().st_size != item['bytes'] or digest(p) != item['sha256']:
            raise SystemExit('Missing or changed evidence: ' + item['path'])
        checked += 1
    print('Verified {} evidence files{}'.format(checked, ' including raw archives' if args.include_raw else ' in the Git repository'))


if __name__ == '__main__':
    main()
