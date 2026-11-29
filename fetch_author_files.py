from pathlib import Path
import subprocess, hashlib, json, concurrent.futures
ROOT=Path(__file__).resolve().parent
lock=json.loads((ROOT/'source-lock.json').read_text(encoding='utf-8'))
out=ROOT/'downloads'/'author-files';out.mkdir(exist_ok=True)
def fetch(item):
 path=item['path'];p=out/path;p.parent.mkdir(parents=True,exist_ok=True)
 assert '..' not in Path(path).parts and not Path(path).is_absolute()
 url='https://raw.githubusercontent.com/JBouron/linux/'+lock['head']+'/'+path
 subprocess.run(['curl.exe','--fail','--silent','--show-error','--location','--retry','1','--max-time','90','--output',str(p),url],check=True)
 b=p.read_bytes();got=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
 if got!=item['sha']:raise RuntimeError('Blob mismatch: '+path)
 print('Verified '+path,flush=True)
 return dict(path=path,blob=got,bytes=len(b))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as e: results=list(e.map(fetch,lock['files']))
(ROOT/'downloads'/'author-files-verified.json').write_text(json.dumps(results,indent=2))
import tarfile
with tarfile.open(ROOT/'downloads'/'author-files.tar','w') as t:t.add(out,arcname='author-files')
