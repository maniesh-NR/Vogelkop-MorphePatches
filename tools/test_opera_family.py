"""Run all seven known stock inputs through the supplied Manager 2.13 host."""
import argparse
import json
import lzma
import subprocess as sp
import zipfile
from pathlib import Path
from check_manager_apk import manifest
from verify_family_export import check

ROOT = Path(__file__).resolve().parents[1]
KEYS = ('103', 'stable', 'beta104', 'beta105', 'gx', 'mini98', 'mini99')
OPT = {'Skip welcome screen', 'Disable live scores by default',
       'Enable ad blocking on first use', 'GX ad blocking and promotion defaults',
       'GX quiet start page', 'Mini quiet sports defaults', 'Mini private defaults',
       'Mini ad blocking on first use (99.9)', 'Mini quiet sports defaults 99.9'}

def run(key, stock, manager, host, bundle, output, catalog):
    beta = key.startswith('beta')
    base = stock / (key + '.apk')
    src = stock / (key + ('.apkm' if beta else '.apk'))
    with zipfile.ZipFile(base) as z:
        m = manifest(z)
    pkg, v = m.get('package'), m.get('versionName')
    elig = [p for p in catalog if any(a['packageName'] == pkg and
            a['apkFileType'] == ('APKM' if beta else 'APK') and
            any(t['version'] == v for t in a['targets']) for a in p['compatiblePackages'])]
    requested = [p['name'] for p in elig if p['default'] or p['name'] in OPT]
    assert 'Skip welcome screen' in requested and len(requested) == (6 if key == 'gx' else 4 if key.startswith('mini') else 9)
    assert not set(requested) & {'Force ARMv7 engine on Beta 104', 'Spoof app signature',
                                 'Ignore browser boot failures', 'Hide broken installation dialog'}
    a = output / key
    a.mkdir()
    for sub in ('temp', 'workspace'):
        (a / sub).mkdir()
    out = a / 'export.apk'
    req = dict(packageName=pkg, inputFile=str(src), outputFile=str(out),
               mergedApkFile=str(a/'merged.apk'), temporaryDir=str(a/'temp'),
               workspaceDir=str(a/'workspace'), bundles=[dict(uid=1, patchesFile=str(bundle),
               patches=requested, options={})], stripUnusedNativeLibs=False,
               device=dict(supportedAbis=['arm64-v8a','armeabi-v7a'],localeTags=['en-US'],densityDpi=480))
    (a/'request.json').write_text(json.dumps(req))
    (a/'commands').write_text(json.dumps(dict(type='run',requestFile=str(a/'request.json'))) + '\n')
    sp.run(['java','-Xmx2400m','-cp',str(host)+':'+str(manager),
            'app.morphe.manager.patcher.host.HostMainKt',str(a/'commands'),str(a/'events')],
           check=True,timeout=350)
    events = [json.loads(x) for x in (a/'events').read_text().splitlines()]
    assert [e['failure'] for e in events if e['type']=='finished']==[None]
    assert sorted(x['name'] for x in events if x['type']=='patch')==sorted(requested)
    assert [x['count'] for x in events if x['type']=='patches_done']==[len(requested)]
    for e in events:
        if e.get('level') in ('ERROR','WARN','SEVERE','WARNING'):
            print(key,e.get('message',''))
    sp.run(['java','-cp',str(host),str(ROOT/'tools/CheckWelcomeRoute.java'),str(out),'direct'],check=True)
    if key=='gx':
        sp.run(['java','-cp',str(host),str(ROOT/'tools/GxReadback.java'),str(src),str(out)],check=True)
    check(src,out,base=base,merged=a/'merged.apk')
    print('PASS',key,len(requested),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('stock','manager','bundle','output'):
        p.add_argument('--'+arg,type=lambda x:Path(x).resolve(),required=True)
    p.add_argument('keys',choices=KEYS,nargs='*')
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    host=args.output/'host.jar'
    with zipfile.ZipFile(args.manager) as z:
        host.write_bytes(lzma.decompress(z.read('assets/jvm/patcher-host.jar.xz')))
    import hashlib
    assert hashlib.sha256(args.manager.read_bytes()).hexdigest() == 'c8f847ae9db0736288bc31a26a986000f1d7e1f91d237a9411443360d21b4daf'
    cat=json.loads((ROOT/'patches-list.json').read_bytes())['patches']
    for key in args.keys or KEYS:
        run(key,args.stock,args.manager,host,args.bundle,args.output,cat)
