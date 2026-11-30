"""Copy the school font library from the VectorCraft repo (same files as PhotoCraft) and describe it.

Usage:  python scripts/sync_font_library.py [path to the jconnolly84/vectorcraft checkout]

The library (148 families, 270 font files, each family with its licence beside its files) lives in
jconnolly84/vectorcraft's font-library/. This copies it to font-library/ in this repo, adds that
repo's design categories (host/font-catalog.json) and writes font-library/school-fonts.json:

  {"source": ..., "families": [{"family", "category", "licence", "licenceFile", "web", "webNote",
    "faces": [{"style", "weight", "italic", "variable", "wght", "file", "size"}]}]}

style / weight / italic come from each file's own name and OS/2 tables (fontTools), so the app
lists the same names the file has. "web" says whether the licence file allows the font to be
embedded in a web page (SIL OFL, Apache 2.0, CC0 = yes; anything else, or a licence text that
mentions personal or non-commercial use only = no). Font files are never converted or subset:
many OFL fonts have Reserved Font Names, and the OFL FAQ treats a format change as a modification
unless the font data stays exactly the same, so web pages use the unchanged TTF/OTF files.

Run it again whenever the VectorCraft library changes; commit font-library/ afterwards.
Needs: pip install fonttools
"""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys

from fontTools.ttLib import TTFont

args = [a for a in sys.argv[1:] if not a.startswith('--')]
root = Path(__file__).resolve().parents[1]
vectorcraft = Path(args[0]) if args else root.parent / 'Vectorcraft'
source = vectorcraft / 'font-library'
catalog_file = vectorcraft / 'host/font-catalog.json'
assert (source / 'fonts/manifest.txt').is_file(), f'No font library at {source}'
target = root / 'font-library'

# 1. Copy (font-library/ in this repo is only ever this copy, so it is replaced whole).
if target.exists():
    shutil.rmtree(target)
shutil.copytree(source, target)
shutil.copyfile(catalog_file, target / 'font-catalog.json')
try:
    rev = subprocess.run(['git', '-C', str(vectorcraft), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
except (OSError, subprocess.CalledProcessError):
    rev = 'unknown'

# 2. Describe.
categories = {f['family']: f['category'] for f in json.loads(catalog_file.read_text(encoding='utf-8'))}
WEB_LICENCES = {'OFL-1.1', 'Apache-2.0', 'CC0-1.0'}
BAD_WORDS = ('personal use', 'non-commercial', 'noncommercial', 'not for commercial', 'free for personal', 'demo version', 'shareware')


def licence_check(licence: str, licence_file: Path) -> tuple[bool, str]:
    if licence not in WEB_LICENCES:
        return False, f'licence {licence} is not one that allows web embedding'
    if not licence_file.is_file():
        return False, 'no licence file beside the font'
    text = licence_file.read_text(encoding='utf-8', errors='replace')
    low = ' '.join(text.lower().split())
    for w in BAD_WORDS:
        if w in low:
            return False, f'licence file mentions "{w}"'
    marks = {'OFL-1.1': ('sil open font license',), 'Apache-2.0': ('apache license',), 'CC0-1.0': ('cc0', 'creative commons', 'public domain')}[licence]
    if not any(m in low for m in marks):
        return False, f'licence file does not read as {licence}'
    return True, f'{licence} (licence file checked)'


def name(font: TTFont, *ids: int) -> str:
    for i in ids:
        n = font['name'].getDebugName(i)
        if n:
            return n.strip()
    return ''


families: dict[str, dict] = {}
for line in (target / 'fonts/manifest.txt').read_text(encoding='utf-8').splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    family, _style, file, _scripts, licence, licence_file, sha, _src = [c.strip() for c in line.split('|')]
    path = target / file
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha, f'{file}: checksum differs from the manifest'
    font = TTFont(path, lazy=True)
    os2 = font['OS/2'] if 'OS/2' in font else None
    style = name(font, 17, 2) or 'Regular'
    weight = int(os2.usWeightClass) if os2 else 400
    italic = bool(os2 and os2.fsSelection & 1) or bool(font['head'].macStyle & 2) or 'italic' in style.lower()
    wght = None
    if 'fvar' in font:
        for axis in font['fvar'].axes:
            if axis.axisTag == 'wght':
                wght = [int(axis.minValue), int(axis.maxValue)]
    font.close()
    fam = families.setdefault(family, {
        'family': family, 'category': categories.get(family, 'Other'), 'licence': licence,
        'licenceFile': licence_file, 'faces': [],
    })
    fam['faces'].append({'style': style, 'weight': weight, 'italic': italic, 'variable': wght is not None,
                         'wght': wght, 'file': file, 'size': path.stat().st_size})

out = []
for fam in sorted(families.values(), key=lambda f: f['family'].casefold()):
    ok, note = licence_check(fam['licence'], target / fam['licenceFile'])
    fam['web'], fam['webNote'] = ok, note
    fam['faces'].sort(key=lambda f: (f['italic'], f['weight'], f['style']))
    out.append(fam)

assert len(out) == len(categories), f'{len(out)} families in the manifest, {len(categories)} in the catalog'
(target / 'school-fonts.json').write_text(json.dumps({
    'source': f'jconnolly84/vectorcraft font-library at {rev}',
    'families': out,
}, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
faces = sum(len(f['faces']) for f in out)
excluded = [f['family'] + ': ' + f['webNote'] for f in out if not f['web']]
print(f'Copied the school font library: {len(out)} families, {faces} faces.')
print(f'Web embedding allowed for {len(out) - len(excluded)} families; not allowed for {len(excluded)}:')
for e in excluded:
    print('  ' + e)
