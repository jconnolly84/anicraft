"""Import an AniCraft web build produced by .github/workflows/build-anicraft-web.yml.

Usage:
  gh run download <run id> -R jconnolly84/anicraft -n anicraft-web -D <dir>
  python scripts/import_build.py <dir>

Writes build/web/ (the unzipped site), build/source.patch (the school patches, empty for an
unpatched build), build/licenses/ (upstream LICENSE-APACHE, LICENSE-MIT, NOTICE, ATTRIBUTION.md)
and build/BUILD.json (build metadata plus every file's SHA-256, which scripts/prepare_site.py
checks). Commit build/ to deploy it.
"""
from pathlib import Path, PurePosixPath
import hashlib
import json
import shutil
import sys
import zipfile

if len(sys.argv) != 2:
    raise SystemExit(__doc__)
artifact = Path(sys.argv[1])
root = Path(__file__).resolve().parents[1]
out = root / 'build'
metadata = json.loads((artifact / 'BUILD.json').read_text(encoding='utf-8'))

web = out / 'web'
if web.exists():
    shutil.rmtree(web)
web.mkdir(parents=True)
files = {}
with zipfile.ZipFile(artifact / 'anicraft-web.zip') as archive:
    for info in archive.infolist():
        if info.is_dir():
            continue
        name = PurePosixPath(info.filename)
        assert not name.is_absolute() and '..' not in name.parts, info.filename
        data = archive.read(info)
        (web / name).parent.mkdir(parents=True, exist_ok=True)
        (web / name).write_bytes(data)
        files[name.as_posix()] = hashlib.sha256(data).hexdigest()
for required in ('index.html', 'anicraft.js', 'anicraft_bg.wasm'):
    assert required in files, f'build lacks {required}'

lic = out / 'licenses'
if (artifact / 'out-licenses').is_dir():
    if lic.exists():
        shutil.rmtree(lic)
    shutil.copytree(artifact / 'out-licenses', lic)
for required in ('LICENSE-APACHE', 'LICENSE-MIT', 'NOTICE'):
    assert (lic / required).is_file(), f'missing upstream {required} in build/licenses'

metadata['zip_sha256'] = hashlib.sha256((artifact / 'anicraft-web.zip').read_bytes()).hexdigest()
metadata['files'] = dict(sorted(files.items()))
shutil.copyfile(artifact / 'anicraft-source.patch', out / 'source.patch')
json.dump(metadata, open(out / 'BUILD.json', 'w', encoding='utf-8'), indent=2)
print(f'Imported {len(files)} files from workflow run {metadata["workflow_run"]}')
