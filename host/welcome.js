// Welcome screen, templates, opening a project, top-bar buttons, save reminder.
'use strict';
(function () {
  const H = window.HostAni;
  const $ = (id) => document.getElementById(id);
  const welcome = $('welcome');
  const views = ['welcome-main', 'welcome-templates', 'welcome-tour'];
  const show = (v) => views.forEach((id) => { $(id).hidden = id !== v; });

  const TEMPLATES = [
    { id: 'school-animated-logo', name: 'Animated logo', info: '1920 × 1080 · 25 fps · 5 seconds', tip: 'An ident or logo sting for a film or advert.' },
    { id: 'school-banner-728x90', name: 'Web banner (wide)', info: '728 × 90 · 25 fps · 15 seconds', tip: 'A leaderboard banner for the top of a web page.' },
    { id: 'school-banner-300x250', name: 'Web banner (box)', info: '300 × 250 · 25 fps · 15 seconds', tip: 'A box banner for the side of a web page.' },
    { id: 'school-social-square', name: 'Social square', info: '1080 × 1080 · 25 fps · 15 seconds', tip: 'A square post for social media.' },
    { id: 'school-character-scene', name: 'Character scene', info: '1920 × 1080 · 25 fps · 10 seconds', tip: 'A scene with a ground line and layers for a character, props and background.' },
  ];

  let opened = false; // a document of the student's is open (not just the sample)
  function close() { welcome.hidden = true; H.focusEditor(); }
  let ready = false;
  function open() {
    welcome.hidden = false;
    // Until the editor has loaded only the loading message shows: nothing to click too early.
    show(ready ? 'welcome-main' : '');
    $('welcome-loading').hidden = ready;
    $('w-resume').hidden = !H.hasRecovery();
  }
  H.openWelcome = open;

  const list = $('template-list');
  for (const t of TEMPLATES) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'big template';
    b.innerHTML = `<strong></strong><span class="small"></span><span class="small tip"></span>`;
    b.querySelector('strong').textContent = t.name;
    b.querySelector('.small').textContent = t.info;
    b.querySelector('.tip').textContent = t.tip;
    b.addEventListener('click', async () => {
      // AniCraft opens it in a new tab of its own: the animation already open is kept.
      const r = await H.run('file.new_from_template', { template: t.id }, true);
      opened = true;
      close();
      if (!r.ok) H.toast('Could not start the template: ' + (r.error || ''), 'warn');
    });
    list.appendChild(b);
  }

  $('w-new').addEventListener('click', () => { show('welcome-templates'); $('w-replace-warning').hidden = !opened; });
  $('w-back').addEventListener('click', () => show('welcome-main'));
  $('w-tour').addEventListener('click', () => show('welcome-tour'));
  $('w-tour-back').addEventListener('click', () => show('welcome-main'));
  $('w-resume').addEventListener('click', () => {
    // AniCraft shows its own "Recover unsaved work" window at start: Restore brings it back.
    opened = true;
    close();
    H.toast('Click Restore in the "Recover unsaved work" window to carry on.');
  });
  $('w-close').addEventListener('click', close);

  // Open my project: the page reads the file and hands it to AniCraft.
  const picker = $('w-open-file');
  $('w-open').addEventListener('click', () => picker.click());
  picker.addEventListener('change', async () => {
    const f = picker.files && picker.files[0];
    picker.value = '';
    if (!f) return;
    const A = await H.ready;
    const bytes = new Uint8Array(await f.arrayBuffer());
    // School fonts the project uses are downloaded first, so its text can be edited in them.
    if (H.preloadFontsFor) await H.preloadFontsFor(bytes);
    A.open('file.open', f.name, bytes);
    opened = true;
    close();
  });

  // Top bar
  $('open-welcome').addEventListener('click', open);
  $('save-project').addEventListener('click', async () => {
    // As File › Save: asks for a name the first time, then downloads the .anicraft file.
    await H.run('school.invoke', { id: 'file.save' });
    H.focusEditor();
  });
  let more = false;
  $('toggle-tools').addEventListener('click', async () => {
    more = !more;
    const r = await H.run('school.workspace', { key: more ? 'essentials' : 'Simple' });
    if (!r.ok) H.toast('Could not change the tools.', 'warn');
    $('toggle-tools').textContent = more ? 'Simple tools' : 'More tools';
    $('toggle-tools').setAttribute('aria-pressed', String(more));
    H.focusEditor();
  });
  H.ready.then(() => {
    // The tools button follows the workspace AniCraft starts in.
    try { more = JSON.parse(localStorage.getItem('anicraft.prefs')).workspaces.current !== 'Simple'; } catch (e) { more = false; }
    $('toggle-tools').textContent = more ? 'Simple tools' : 'More tools';
    ready = true;
    $('welcome-loading').hidden = true;
    if (!welcome.hidden) show('welcome-main');
    $('w-resume').hidden = !H.hasRecovery();
  });

  // Save reminder: every 10 minutes while there are unsaved changes.
  let since = null;
  setInterval(() => {
    const s = H.state();
    if (!s.ready) return;
    if (!s.dirty) { since = null; return; }
    since = since || Date.now();
    if (Date.now() - since > 10 * 60 * 1000) {
      H.toast('Reminder: click Save project to keep a copy of your animation.', 'warn');
      since = Date.now();
    }
  }, 30000);

  // Full screen, hide tools
  $('fullscreen-toggle').addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => H.toast('Full screen is not allowed here.', 'warn'));
  });
  document.addEventListener('fullscreenchange', () => { $('fullscreen-toggle').textContent = document.fullscreenElement ? 'Exit full screen' : 'Full screen'; });
  const bar = $('host-toolbar');
  $('hide-toolbar').addEventListener('click', () => { bar.hidden = true; $('show-toolbar').hidden = false; document.body.classList.add('bar-hidden'); });
  $('show-toolbar').addEventListener('click', () => { bar.hidden = false; $('show-toolbar').hidden = true; document.body.classList.remove('bar-hidden'); });

  // Only one drop-down open at a time; clicking the editor closes them.
  const menus = [...document.querySelectorAll('#host-toolbar details')];
  menus.forEach((d) => d.addEventListener('toggle', () => { if (d.open) menus.forEach((o) => { if (o !== d) o.open = false; }); }));
  window.addEventListener('blur', () => setTimeout(() => { if (document.activeElement === H.frame) menus.forEach((d) => { d.open = false; }); }, 0));

  open();
})();
