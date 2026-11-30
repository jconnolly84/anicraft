"""Stage the GitHub Pages site in _site/: the checksum-verified AniCraft web build at /app/
(with upstream's licence files) and the student host page (host/) at the root."""
from pathlib import Path
import hashlib
import json
import re
import shutil

root = Path(__file__).resolve().parents[1]
site = root / '_site'
if site.exists():
    raise SystemExit('Use a fresh _site directory to avoid stale files.')

build = root / 'build'
metadata = json.loads((build / 'BUILD.json').read_text(encoding='utf-8'))
source = build / 'web'
actual = {p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()}
assert actual == set(metadata['files']), 'App file set differs from its manifest'
for relative, digest in metadata['files'].items():
    assert hashlib.sha256((source / relative).read_bytes()).hexdigest() == digest, relative
shutil.copytree(source, site / 'app')
shutil.copytree(build / 'licenses', site / 'app', dirs_exist_ok=True)
assert (site / 'app' / 'NOTICE').is_file()

(site / '.nojekyll').touch()
for asset in (root / 'host').rglob('*'):
    if asset.is_file():
        target = site / asset.relative_to(root / 'host')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(asset, target)
# The school font library (same files as PhotoCraft / VectorCraft; scripts/sync_font_library.py),
# served at school-fonts/: every file checked against the manifest, each family's licence kept.
library = root / 'font-library'
described = json.loads((library / 'school-fonts.json').read_text(encoding='utf-8'))
faces = 0
for line in (library / 'fonts/manifest.txt').read_text(encoding='utf-8').splitlines():
    if line.strip() and not line.startswith('#'):
        cells = [c.strip() for c in line.split('|')]
        rel, licence, digest = cells[2], cells[5], cells[6]
        assert rel.startswith('fonts/') and '..' not in Path(rel).parts, rel
        assert hashlib.sha256((library / rel).read_bytes()).hexdigest() == digest, f'Font differs from its manifest: {rel}'
        assert (library / licence).is_file(), f'Missing licence: {licence}'
        faces += 1
assert faces == sum(len(f['faces']) for f in described['families']), 'school-fonts.json is out of date: run scripts/sync_font_library.py'
shutil.copytree(library, site / 'school-fonts')
print(f'Staged the school font library: {len(described["families"])} families, {faces} faces.')

index = site / 'index.html'
html = index.read_text(encoding='utf-8')
for asset in list(site.glob('*.js')) + list(site.glob('*.css')):
    digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:12]
    html = re.sub(r'(src|href)="\./' + re.escape(asset.name) + r'(?:\?[^"]*)?"',
                  lambda m: f'{m.group(1)}="./{asset.name}?v={digest}"', html)
index.write_text(html, encoding='utf-8')
# The app's own files change name never: bust caches with the build's run id.
app_index = site / 'app' / 'index.html'
a = app_index.read_text(encoding='utf-8')
a = a.replace('"./anicraft.js"', f'"./anicraft.js?v={metadata["workflow_run"]}"')
app_index.write_text(a, encoding='utf-8')
print(f'Staged AniCraft {metadata["upstream_tag"]} build from workflow run {metadata["workflow_run"]} (patched: {metadata["patched"]}).')
