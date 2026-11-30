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
