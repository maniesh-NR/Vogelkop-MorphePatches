"""Run after test_opera_family.py with its family directory, Manager and stock 104 APKM."""
import argparse
import hashlib
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

from check_beta_startup import ENGINE, check_apk

RECOVER = "Recover Beta 104 engine"


def libraries(path):
    with zipfile.ZipFile(path) as apk:
        return {n: hashlib.sha256(apk.read(n)).digest() for n in apk.namelist()
                if n.startswith("lib/") and n.endswith(".so")}


def run(family, manager, stock, root):
    original = family / 'beta104'
    template = json.loads((original / 'request.json').read_text())
    reduced = root / 'reduced.apk'
    with zipfile.ZipFile(original / 'merged.apk') as src, zipfile.ZipFile(reduced, 'w') as dst:
        assert ENGINE in src.namelist()
        for entry in src.infolist():
            if not entry.filename.startswith('lib/armeabi-v7a/'):
                dst.writestr(entry, src.read(entry))
    for label, donor in [('recovered', stock), ('wrong', reduced), ('missing', None)]:
        work = root / label
        work.mkdir()
        out = work / 'export.apk'
        bundle = template['bundles'][0]
        options = {RECOVER: {'stockApkm': str(donor)}} if donor else {}
        request = dict(template, inputFile=str(reduced), outputFile=str(out),
                       mergedApkFile=str(work / 'merged.apk'), temporaryDir=str(work / 'temp'),
                       workspaceDir=str(work / 'workspace'),
                       bundles=[dict(bundle, patches=bundle['patches']+[RECOVER], options=options)])
        (work / 'request.json').write_text(json.dumps(request))
        (work / 'commands').write_text(json.dumps(dict(type='run', requestFile=str(work / 'request.json'))) + '\n')
        subprocess.run(['java', '-Xmx2g', '-cp', str(family / 'host.jar') + ':' + str(manager),
                        'app.morphe.manager.patcher.host.HostMainKt', str(work / 'commands'),
                        str(work / 'events')], check=True, timeout=240)
        events = [json.loads(line) for line in (work / 'events').read_text().splitlines()]
        failure, = [e['failure'] for e in events if e['type'] == 'finished']
        if label == 'recovered':
            assert failure is None, str(failure)[:800]
            assert libraries(out) == libraries(original / 'merged.apk')
            check_apk(out)
        else:
            expected = 'Recovery requires' if donor else 'Missing ' + ENGINE
            assert failure and expected in failure['stackTrace'] and not out.exists(), failure
        print('PASS', label, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('family', 'manager', 'stock'):
        parser.add_argument(name, type=lambda p: Path(p).resolve())
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.family, args.manager, args.stock, Path(tmp))
