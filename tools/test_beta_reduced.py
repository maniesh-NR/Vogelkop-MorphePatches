"""Run after test_opera_family.py with its output folder and the same Manager APK."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

from check_beta_startup import ARMV7_PATCH, ENGINE


def run(family, key, manager):
    source = family / key
    template = json.loads((source / 'request.json').read_text())
    assert not template['stripUnusedNativeLibs']
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reduced = root / 'reduced.apk'
        with zipfile.ZipFile(source / 'merged.apk') as src, zipfile.ZipFile(reduced, 'w') as dst:
            assert ENGINE in src.namelist()
            for entry in src.infolist():
                if not entry.filename.startswith('lib/armeabi-v7a/'):
                    dst.writestr(entry, src.read(entry))
        selections = [template['bundles'][0]['patches'], ['Startup diagnostics']]
        if key == 'beta104':
            selections.append([ARMV7_PATCH])
        for index, patches in enumerate(selections):
            work = root / str(index)
            work.mkdir()
            out = work / 'export.apk'
            request = dict(template, inputFile=str(reduced), outputFile=str(out),
                           mergedApkFile=str(work / 'merged.apk'), temporaryDir=str(work / 'temp'),
                           workspaceDir=str(work / 'workspace'),
                           bundles=[dict(template['bundles'][0], patches=patches)])
            (work / 'request.json').write_text(json.dumps(request))
            (work / 'commands').write_text(json.dumps(dict(type='run', requestFile=str(work / 'request.json'))) + '\n')
            subprocess.run(['java', '-Xmx2g', '-cp', str(family / 'host.jar') + ':' + str(manager),
                            'app.morphe.manager.patcher.host.HostMainKt', str(work / 'commands'),
                            str(work / 'events')], check=True, timeout=180)
            events = [json.loads(line) for line in (work / 'events').read_text().splitlines()]
            failures = [e['failure'] for e in events if e['type'] == 'finished']
            assert len(failures) == 1 and failures[0], failures
            trace = failures[0]['stackTrace']
            assert ENGINE in trace and 'Optimize for device architecture' in trace, trace[:450]
            assert not out.exists()
            print('PASS reduced', key, patches[0], 'no export', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('family', type=Path)
    parser.add_argument('manager', type=Path)
    args = parser.parse_args()
    for target in ('beta104', 'beta105'):
        run(args.family.resolve(), target, args.manager.resolve())
