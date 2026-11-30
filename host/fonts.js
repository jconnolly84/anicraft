// School fonts (the same library as PhotoCraft and VectorCraft, served at school-fonts/).
// Every family is in AniCraft's Text font menu from the start; a font's files are downloaded only
// when it is first chosen (or when text asks for it). Needs the school build's patch 4
// (scripts/patch_anicraft_source.py): anicraftSchool.fontCatalog(json), .fontsWanted() -> json,
// .addFonts(family, [Uint8Array]). Text keeps its glyph outlines in the document, so drawing,
// tweens, exports and saved files never need the font file again; fonts used in a project are
// still loaded when it opens, so its text can be edited in the same font.
'use strict';
(function () {
  const H = window.HostAni;
  const BASE = './school-fonts/';
  let library = null;
  const byFamily = new Map(); // lower-case family -> entry
  const loaded = new Set(); // lower-case families handed to AniCraft
  const loading = new Map(); // lower-case family -> promise

  async function catalog() {
    if (!library) {
      const r = await fetch(BASE + 'school-fonts.json');
      if (!r.ok) throw new Error('school-fonts.json: HTTP ' + r.status);
      library = await r.json();
      library.families.forEach((f) => byFamily.set(f.family.toLowerCase(), f));
    }
    return library;
  }

  // Download all of a family's files and hand them to AniCraft (once).
  function loadFamily(A, family) {
    const key = String(family || '').toLowerCase();
    const fam = byFamily.get(key);
    if (!fam || loaded.has(key)) return Promise.resolve(false);
    if (loading.has(key)) return loading.get(key);
    const p = (async () => {
      try {
        const files = await Promise.all(fam.faces.map(async (f) => {
          const r = await fetch(BASE + f.file);
          if (!r.ok) throw new Error(f.file + ': HTTP ' + r.status);
          return new Uint8Array(await r.arrayBuffer());
        }));
        // Arrays of the editor frame's own types (the app checks them in its realm).
        const W = H.frame.contentWindow;
        const arr = new W.Array();
        files.forEach((b) => arr.push(new W.Uint8Array(b)));
        A.addFonts(fam.family, arr);
        loaded.add(key);
        return true;
      } catch (e) {
        console.warn('school font', family, e);
        H.toast('The font "' + fam.family + '" could not be downloaded. Check the internet connection and choose it again.', 'warn');
        return false;
      } finally {
        loading.delete(key);
      }
    })();
    loading.set(key, p);
    return p;
  }

  // School fonts named in an .anicraft file's text (it is JSON: "font": "Lobster").
  function fontsIn(text) {
    const found = new Set();
    const re = /"font"\s*:\s*"((?:[^"\\]|\\.)*)"/g;
    let m;
    while ((m = re.exec(text))) {
      const name = m[1].toLowerCase();
      if (byFamily.has(name)) found.add(name);
    }
    return Array.from(found);
  }

  // Load every school font a project uses (before AniCraft opens it, so its text can be edited).
  H.preloadFontsFor = async (bytes) => {
    try {
      const A = await H.ready;
      if (!A.addFonts) return;
      await catalog();
      const text = new TextDecoder().decode(bytes);
      await Promise.all(fontsIn(text).map((f) => loadFamily(A, f)));
    } catch (e) { /* the project still opens; text keeps its outlines */ }
  };

  async function start() {
    const A = await H.ready;
    if (!A.fontCatalog) return; // an older build without patch 4
    const lib = await catalog();
    A.fontCatalog(JSON.stringify(lib.families.map((f) => f.family)));
    H.fontsReady = true;
    setInterval(() => {
      let wanted = [];
      try { wanted = JSON.parse(A.fontsWanted() || '[]'); } catch (e) { return; }
      wanted.forEach((f) => loadFamily(A, f));
    }, 200);
    // Crash copies AniCraft offers to restore: load their fonts too.
    try {
      const texts = Object.keys(localStorage).filter((k) => k.startsWith('anicraft.recovery.') && !k.endsWith('.meta')).map((k) => localStorage.getItem(k) || '');
      texts.forEach((t) => fontsIn(t).forEach((f) => loadFamily(A, f)));
    } catch (e) { /* no storage */ }
  }
  start().catch((e) => console.warn('school fonts', e));
})();
