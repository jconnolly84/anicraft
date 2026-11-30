// Host page core: presets AniCraft's preferences, loads the editor in a same-origin frame and
// talks to it through window.anicraftSchool (the school patch, scripts/patch_anicraft_source.py).
'use strict';
(function () {
  const H = (window.HostAni = {});
  const frame = (H.frame = document.getElementById('editor'));

  // Commands that do not work in a browser (tested; see ANICRAFT-REPORT / README): left out of
  // AniCraft's menus and refused from shortcuts.
  H.HIDDEN = [
    'file.export_video', 'file.import_video', 'file.video_info', 'layer.set_video', // run ffmpeg, which a web page can't start (MP4 export is done by this page instead)
    'file.save_as_template', 'file.delete_template', // need a templates folder on the computer
    'plugin.install', 'plugin.list', 'plugin.reload', 'plugin.run', 'plugin.remove', 'file.export_plugin', // plug-ins live in a folder on the computer
    'macro.run', 'macro.list', 'macro.save', 'macro.rename', 'macro.delete', 'macro.move', 'macro.import', // saved commands live in a folder on the computer
    'desktop.integrate', 'desktop.remove', 'desktop.status', // desktop installation only
    'menu:Commands', // the whole Commands menu: only plug-ins and saved commands, both need folders
  ];

  // The "Simple" workspace: stage, tools, timeline with layers, Properties and Library.
  const SIMPLE = {
    left: { groups: [], size: null, collapsed: false },
    right: { groups: [{ tabs: ['properties'], active: 0, share: 5.8, folded: false }, { tabs: ['library'], active: 0, share: 3.2, folded: false }], size: null, collapsed: false },
    top: { groups: [], size: null, collapsed: false },
    bottom: { groups: [{ tabs: ['timeline'], active: 0, share: 1.0, folded: false }], size: null, collapsed: false },
    floating: [],
    homes: {
      align: { side: 'right', near: 'library', floating: false, beside: null, bar: false },
      colour: { side: 'right', near: 'library', floating: false, beside: null, bar: false },
      movie_explorer: { side: 'right', near: 'library', floating: false, beside: null, bar: false },
      history: { side: 'right', near: 'library', floating: false, beside: null, bar: false },
      motion_editor: { side: 'bottom', near: 'timeline', floating: false, beside: null, bar: false },
      layer_depth: { side: 'right', near: 'library', floating: false, beside: null, bar: false },
      actions: { side: 'right', near: null, floating: true, beside: null, bar: false },
      output: { side: 'bottom', near: 'timeline', floating: false, beside: null, bar: false },
      swatches: { side: 'right', near: 'colour', floating: false, beside: null, bar: false },
    },
    tools_bar: 'left',
  };

  function store(fn) { try { return fn(); } catch (e) { return null; } }

  // AniCraft reads its preferences once, at start: set the school defaults before it loads.
  function presetPrefs() {
    store(() => {
      let p = {};
      try { p = JSON.parse(localStorage.getItem('anicraft.prefs') || '{}') || {}; } catch (e) { p = {}; }
      p.workspaces = p.workspaces || { current: 'essentials', live: {}, saved: {} };
      p.workspaces.saved = p.workspaces.saved || {};
      p.workspaces.live = p.workspaces.live || {};
      p.workspaces.saved.Simple = SIMPLE;
      if (!localStorage.getItem('imedia.anicraft.setup')) {
        p.workspaces.current = 'Simple';
        delete p.workspaces.live.Simple;
        localStorage.setItem('imedia.anicraft.setup', '1');
      }
      p.autosave = true;
      p.autosave_secs = 30; // a crash copy every 30 s (AniCraft's default is 60 s)
      p.autosave_edits = 10; // ...or after 10 changes
      // AniCraft's own start screen stays on behind this page's welcome screen: a template then
      // replaces the untouched start document instead of opening in a second tab.
      p.start_screen = true;
      localStorage.setItem('anicraft.prefs', JSON.stringify(p));
    });
  }

  H.A = () => frame.contentWindow && frame.contentWindow.anicraftSchool;
  H.sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  H.ready = new Promise((resolve) => {
    const t0 = Date.now();
    const poll = () => {
      const A = H.A();
      if (A && A.state()) { H.loadMs = Date.now() - t0; A.hide(JSON.stringify(H.HIDDEN)); resolve(A); } else setTimeout(poll, 100);
    };
    poll();
  });
  H.state = () => { const A = H.A(); const s = A && A.state(); return s ? JSON.parse(s) : {}; };
  // Runs a command; resolves with {ok, result | error}.
  H.run = async (id, params = {}, asUser = false) => {
    const A = await H.ready;
    const t = asUser ? A.request(id, JSON.stringify(params)) : A.run(id, JSON.stringify(params));
    for (;;) { const r = A.result(t); if (r !== undefined) return JSON.parse(r); await H.sleep(30); }
  };
  H.focusEditor = () => { try { frame.contentWindow.focus(); const c = frame.contentDocument.getElementById('anicraft_canvas'); if (c) c.focus(); } catch (e) { /* ignore */ } };

  H.toast = (text, kind) => {
    const box = document.getElementById('toasts');
    const el = document.createElement('div');
    el.className = 'toast' + (kind ? ' ' + kind : '');
    el.textContent = text;
    box.appendChild(el);
    setTimeout(() => el.remove(), kind === 'warn' ? 12000 : 6000);
  };

  // A project saved under a typed name without ".anicraft" would download with no extension
  // (and the Open picker would not show it): add it.
  frame.addEventListener('load', () => {
    store(() => {
      const proto = frame.contentWindow.HTMLAnchorElement.prototype;
      const click = proto.click;
      proto.click = function () {
        if (this.download && !/\.[A-Za-z0-9]{2,8}$/.test(this.download)) this.download += '.anicraft';
        return click.call(this);
      };
    });
  });

  H.hasRecovery =() => !!store(() => Object.keys(localStorage).some((k) => k.startsWith('anicraft.recovery.') && k.endsWith('.meta')));

  presetPrefs();
  frame.src = './app/index.html';
})();
