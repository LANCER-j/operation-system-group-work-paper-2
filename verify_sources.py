import sys, json, hashlib
from pathlib import Path
root=Path(sys.argv[1]); lock=json.loads(Path(sys.argv[2]).read_text())
checks=[]
for f in lock['files']:
 data=(root/f['path']).read_bytes()
 sha=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
 checks.append({'path':f['path'],'expected_blob':f['sha'],'actual_blob':sha,'match':sha==f['sha']})
print(json.dumps({'upstream_commit':lock['base'],'author_commit':lock['head'],'checks':checks},indent=2))
if not all(x['match'] for x in checks): raise SystemExit('Source reconstruction differs from author HEAD')
