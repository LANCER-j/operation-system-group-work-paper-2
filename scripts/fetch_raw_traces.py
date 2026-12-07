"""Download and safely restore v1.0 raw trace assets, checking all member hashes."""
import argparse
import hashlib
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--asset-directory', type=Path, help='Use downloaded ZIPs instead of downloading')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'evidence/release-manifest.json').read_text(encoding='utf-8'))
    wanted = {x['path']: x for x in manifest['files'] if x['delivery'] == 'release_asset'}
    cache = args.asset_directory or root / 'local/downloaded-traces'
    cache.mkdir(parents=True, exist_ok=True)
    for item in manifest['assets']:
        archive = cache / item['name']
        if not archive.exists():
            if args.asset_directory:
                raise SystemExit('Missing asset: ' + str(archive))
            part = archive.with_suffix('.part')
            with urllib.request.urlopen(item['url']) as response, part.open('wb') as f:
                shutil.copyfileobj(response, f)
            if sha256(part) != item['sha256']:
                raise SystemExit('Asset checksum mismatch: ' + item['name'])
            part.replace(archive)
        if sha256(archive) != item['sha256']:
            raise SystemExit('Asset checksum mismatch: ' + item['name'])
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                name = member.filename
                if name not in wanted or '\\' in name or '..' in Path(name).parts:
                    raise SystemExit('Unexpected archive member: ' + name)
                target = root / name
                expected = wanted[name]
                if target.exists():
                    if sha256(target) != expected['sha256']:
                        raise SystemExit('Refusing to replace a changed file: ' + name)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                part = target.with_suffix(target.suffix + '.part')
                with z.open(member) as source, part.open('wb') as destination:
                    shutil.copyfileobj(source, destination)
                if part.stat().st_size != expected['bytes'] or sha256(part) != expected['sha256']:
                    raise SystemExit('Member checksum mismatch: ' + name)
                part.replace(target)
    for name, item in wanted.items():
        if not (root / name).is_file() or sha256(root / name) != item['sha256']:
            raise SystemExit('Missing or changed trace after extraction: ' + name)
    print('Restored and verified {} gzip traces.'.format(len(wanted)))


if __name__ == '__main__':
    main()
