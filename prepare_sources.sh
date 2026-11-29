#!/usr/bin/env bash
set -Eeuo pipefail
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
ROOT=${PAPER02_BUILD_ROOT:-$HERE/build/work}
BASE=69973b830859bc6529a7a0468ba0d80ee5117826
HEAD=8e76f4826daadebce6e7f5fe9cbd48823fd403a0
mkdir -p "$ROOT/sources" "$ROOT/logs"
echo '029098dcffab74875e086ae970e3828456838da6e0ba22ce3f64ef764f3d7f1a  linux-4.9.tar.xz' | (cd "$HERE/downloads"; sha256sum -c -)
CFS="$ROOT/sources/cfs-$BASE"
ULE="$ROOT/sources/ule-$HEAD"
if [[ ! -d "$CFS" ]]; then
 mkdir "$CFS"
 tar -xJf "$HERE/downloads/linux-4.9.tar.xz" --strip-components=1 -C "$CFS"
 printf '%s\n' "$BASE" > "$CFS/.paper02-source-sha"
fi
if [[ ! -d "$ULE" ]]; then
 cp -a "$CFS" "$ULE"
fi
# GitHub's history patch series can conflict around merged branches. Use the
# final changed blobs instead, validated against the compare API's blob IDs.
[[ -f "$HERE/downloads/author-files.tar" ]] || { echo 'Missing verified author-files.tar'; exit 1; }
tar -xf "$HERE/downloads/author-files.tar" -C "$HERE/downloads"
cp -a "$HERE/downloads/author-files/." "$ULE/"
python3 "$HERE/verify_sources.py" "$ULE" "$HERE/source-lock.json" > "$ROOT/logs/verify-author-files.json"
printf '%s\n' "$HEAD" > "$ULE/.paper02-source-sha"
echo 'Prepared verified upstream archive plus all 20 author-changed blobs; this reconstruction does not recreate original Git history.'
