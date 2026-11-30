# AniCraft for iMedia

Online AniCraft (2D vector animation) for iMedia students — **trial**: https://jconnolly84.github.io/anicraft/

- **Editor:** [storytold/anicraft](https://github.com/storytold/anicraft) **v0.3.0** (commit
  `e2e8a68d6791d088553fb295d6820f2eb72015b7`) by the [ArtCraft](https://getartcraft.com) team. Its
  releases have no web build, so `.github/workflows/build-anicraft-web.yml` builds the official
  source with upstream's own `packaging/web/package.sh` (wasm32 + wasm-bindgen), applying the small,
  documented patches in `scripts/patch_anicraft_source.py` (browser build only):
  1. **Host bridge** `window.anicraftSchool` (run / request / result / open / hide / state /
     commands, plus `school.invoke`, `school.workspace`, `school.workspace_reset`), so the student
     page can drive the editor with the same commands as its menus.
  2. **School templates** at 25 fps: Animated logo (1920×1080, 5 s), Web banner 728×90 and
     300×250 (15 s), Social square (1080×1080, 15 s), Character scene (1920×1080, 10 s).
  3. **Hide list:** commands the host page names are left out of the menus and the command
     palette and refused from shortcuts.
  Everything runs in the browser (Rust compiled to WebAssembly, drawn on the CPU into a WebGL2
  canvas). Nothing is uploaded.
- **Host page** (`host/`): a student layer around the editor:
  - **Welcome screen:** Start a new animation (5 templates), Carry on with my last animation
    (AniCraft's own crash copy), Open my project (.anicraft), Quick tour.
  - **Simple tools** by default (stage, tools, timeline with layers, Properties, Library);
    **More tools** switches to AniCraft's full Essentials workspace.
  - **Export MP4:** AniCraft's own video export needs ffmpeg, which a web page can't run, so the
    page asks AniCraft for PNG frames (and the sound as WAV) and encodes H.264 + AAC with the
    browser's WebCodecs, packed by [mp4-muxer](https://github.com/Vanilagy/mp4-muxer) 5.1.3 (MIT,
    `host/mp4-muxer.js`, `host/MP4-MUXER-LICENSE.txt`).
  - **Other exports** (each tested): animated GIF, web page (HTML), animated WebP, Lottie, PNG or
    SVG of this frame, every frame as PNG or SVG (.zip), sprite sheet.
  - **Save project** (.anicraft download), **Recovery** notes, **Help** (draw, symbol, keyframes,
    tween with easing, shape tween, mask, onion skin, export, pictures and sound, saving), save
    reminder every 10 minutes, Full screen, Hide tools.
  - **Only options that work in a browser:** hidden are video export/import, Save as Template,
    plug-ins, saved commands, desktop integration and the Commands menu (see `host/app.js`).

## Credits and licence

AniCraft is © the ArtCraft Team and the AniCraft contributors, licensed under MIT OR Apache-2.0.
Its `LICENSE-APACHE`, `LICENSE-MIT`, `NOTICE`, `ATTRIBUTION.md` and bundled licence texts are served
unchanged with the app at [`app/NOTICE`](https://jconnolly84.github.io/anicraft/app/NOTICE) (kept
in `build/licenses/`). The ArtCraft name and marks belong to the ArtCraft Team. This site is an
independent school deployment and is not made or endorsed by them.

## How it is built

1. **Build:** run the *Build AniCraft for the web* workflow (`patch` on). It uploads
   `anicraft-web.zip`, the applied `anicraft-source.patch`, the licences and `BUILD.json`.
2. **Import:** `gh run download <run> -R jconnolly84/anicraft -D _dl` then
   `python scripts/import_build.py _dl/anicraft-web` (writes `build/` with every file's SHA-256).
3. **Deploy:** commit `build/`; the Pages workflow (`anicraft-pages.yml`) runs
   `scripts/prepare_site.py`, which checks every app file against `build/BUILD.json` and serves the
   app at `/app/` and the host page at `/`.

## Upgrading

Change `UPSTREAM_TAG` / `UPSTREAM_REF` in the build workflow, run it, import and test. Each patch
stops the build if the code it changes has moved, so it never builds something different silently.
If a future AniCraft release ships its own web build or a page API, the bridge patch may no longer
be needed.
