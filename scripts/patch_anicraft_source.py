"""School patches for the AniCraft v0.3.0 web build (jconnolly84/anicraft).

Usage: python3 scripts/patch_anicraft_source.py <path to the storytold/anicraft checkout>

Every change is small and documented here. Patches 1 and 3 only affect the browser (wasm32)
build; patch 2 changes the built-in template list (no desktop builds are made from this repo).
Each replacement checks that the code it changes is still there, so a future AniCraft version
that moves the code stops the build instead of silently building something different.

1. Host bridge (src/web.rs, src/app.rs). AniCraft's web build draws everything on one canvas and
   has no page API, so the student page (host/) could not drive it. At start the editor now puts
   `window.anicraftSchool` on its page with:
     run(id, paramsJson)      -> ticket   run a registry command (as a script would)
     request(id, paramsJson)  -> ticket   run it as the person's own click would (asks first
                                          about unsaved work, opens pickers, etc.)
     result(ticket)           -> JSON string once the command has run, else undefined
     open(cmd, name, bytes)   open a file the page read ("file.open", "file.import",
                              "file.import_to_library" or "data.import_table")
     hide(jsonArrayOfIds)     commands that do not work in a browser: left out of the menus
                              and refused if a shortcut or anything else asks for them
     state()                  JSON: document size, fps, dirty, start screen open, status line
     commands()               JSON: every registry command (id, label, menu, shortcut)
   Host-only ids that go through run(): "school.invoke" {id} runs a command as its menu item or
   shortcut does (asking for a name or file first), "school.workspace" {key} switches the
   workspace (as Window > Workspace does) and "school.workspace_reset" resets the current one.
   Commands run at the start of the next frame, exactly where the editor handles a file the
   browser's picker delivered.
2. School templates (crates/doc/src/templates.rs): Animated logo (1920x1080, 25 fps, 5 s),
   Web banner 728x90 and 300x250 (25 fps, 15 s), Social square (1080x1080, 25 fps, 15 s) and
   Character scene (1920x1080, 25 fps, 10 s) come first in the start screen and in
   File > New from Template; upstream's own six templates stay after them.
3. Hidden commands (src/menus.rs, src/dialogs.rs, src/app.rs): the menus and the command
   palette leave out what `hide()` listed ("menu:<Top>" hides a whole top-level menu) and
   App::invoke / run / request / perform refuse it with a status-bar message (so shortcuts
   can't reach it either).
4. School font library (crates/text/src/lib.rs, src/panels.rs, src/web.rs). The Text font menu
   lists every school font (148 families, host page's font-library/) as well as the bundled
   ones. Choosing one that isn't loaded yet asks the host page for it (bridge: fontCatalog(json)
   sets the list, fontsWanted() -> JSON families asked for, addFonts(family, [Uint8Array])
   adds its files); when they arrive the choice is made. Adding fonts builds a new font library
   (the old one stays, as Fonts::get hands out 'static references). Text that asks for a school
   family that isn't loaded (e.g. editing old text) also asks for it. Text keeps its glyph
   outlines in the document, so drawing, tweens, exports and saved files don't need the font
   file again.
"""
from pathlib import Path
import sys


def replace(path: Path, old: str, new: str, count: int = 1) -> None:
    text = path.read_text(encoding='utf-8')
    found = text.count(old)
    if found != count:
        raise SystemExit(f'{path}: expected {count} copies of the anchor, found {found}:\n{old}')
    path.write_text(text.replace(old, new), encoding='utf-8')


def append(path: Path, text: str) -> None:
    path.write_text(path.read_text(encoding='utf-8') + text, encoding='utf-8')


root = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
web = root / 'src/web.rs'
app = root / 'src/app.rs'
menus = root / 'src/menus.rs'
templates = root / 'crates/doc/src/templates.rs'

# ---- 1. host bridge -------------------------------------------------------------------------
replace(web, """                let mut app = crate::app::App::new(cc, session, None);
""", """                let mut app = crate::app::App::new(cc, session, None);
                // School host bridge (jconnolly84/anicraft): window.anicraftSchool.
                school_install();
""")

append(web, r'''
// ----- school host bridge (jconnolly84/anicraft, scripts/patch_anicraft_source.py) ----------

thread_local! {
    /// Commands the host page asked for: ticket, id, params (JSON), as the person's own (request).
    static SCHOOL_QUEUE: RefCell<Vec<(u32, String, String, bool)>> = const { RefCell::new(Vec::new()) };
    static SCHOOL_RESULTS: RefCell<Vec<(u32, String)>> = const { RefCell::new(Vec::new()) };
    static SCHOOL_TICKET: Cell<u32> = const { Cell::new(0) };
    static SCHOOL_HIDDEN: RefCell<Vec<String>> = const { RefCell::new(Vec::new()) };
    static SCHOOL_STATE: RefCell<String> = const { RefCell::new(String::new()) };
}

fn school_queue(id: String, params: String, request: bool) -> u32 {
    let t = SCHOOL_TICKET.with(|c| {
        c.set(c.get() + 1);
        c.get()
    });
    SCHOOL_QUEUE.with(|q| q.borrow_mut().push((t, id, params, request)));
    repaint();
    t
}

/// Whether the host page hid this command (it doesn't work in a browser).
pub fn school_hidden(id: &str) -> bool {
    SCHOOL_HIDDEN.with(|h| h.borrow().iter().any(|x| x == id))
}

fn school_set(obj: &js_sys::Object, name: &str, f: &JsValue) {
    let _ = js_sys::Reflect::set(obj, &JsValue::from_str(name), f);
}

fn school_install() {
    let Some(window) = web_sys::window() else { return };
    let obj = js_sys::Object::new();
    let run = Closure::<dyn FnMut(String, Option<String>) -> u32>::new(|id: String, p: Option<String>| school_queue(id, p.unwrap_or_else(|| "{}".into()), false));
    school_set(&obj, "run", run.as_ref());
    run.forget();
    let request = Closure::<dyn FnMut(String, Option<String>) -> u32>::new(|id: String, p: Option<String>| school_queue(id, p.unwrap_or_else(|| "{}".into()), true));
    school_set(&obj, "request", request.as_ref());
    request.forget();
    let result = Closure::<dyn FnMut(u32) -> JsValue>::new(|t: u32| {
        SCHOOL_RESULTS.with(|r| r.borrow().iter().find(|(k, _)| *k == t).map_or(JsValue::UNDEFINED, |(_, v)| JsValue::from_str(v)))
    });
    school_set(&obj, "result", result.as_ref());
    result.forget();
    let open = Closure::<dyn FnMut(String, String, js_sys::Uint8Array)>::new(|cmd: String, name: String, bytes: js_sys::Uint8Array| {
        let cmd: &'static str = match cmd.as_str() {
            "file.import" => "file.import",
            "file.import_to_library" => "file.import_to_library",
            "data.import_table" => "data.import_table",
            _ => "file.open",
        };
        PICKED.with(|p| p.borrow_mut().push(Picked { cmd, name, data: Ok(bytes.to_vec()) }));
        repaint();
    });
    school_set(&obj, "open", open.as_ref());
    open.forget();
    let hide = Closure::<dyn FnMut(String) -> bool>::new(|json: String| match serde_json::from_str::<Vec<String>>(&json) {
        Ok(ids) => {
            SCHOOL_HIDDEN.with(|h| *h.borrow_mut() = ids);
            repaint();
            true
        }
        Err(_) => false,
    });
    school_set(&obj, "hide", hide.as_ref());
    hide.forget();
    let state = Closure::<dyn FnMut() -> String>::new(|| SCHOOL_STATE.with(|s| s.borrow().clone()));
    school_set(&obj, "state", state.as_ref());
    state.forget();
    let commands = Closure::<dyn FnMut() -> String>::new(|| {
        let list: Vec<serde_json::Value> = anicraft_engine::commands().iter().map(|c| serde_json::json!({"id": c.id, "label": c.label, "menu": c.menu, "shortcut": c.shortcut, "params": c.params, "mutates": c.mutates})).collect();
        serde_json::Value::Array(list).to_string()
    });
    school_set(&obj, "commands", commands.as_ref());
    commands.forget();
    let _ = js_sys::Reflect::set(&window, &JsValue::from_str("anicraftSchool"), &obj);
}

/// At the start of each frame (where a picked file is handled): the host page's commands run,
/// and the state it can read is brought up to date.
pub fn school_frame(app: &mut crate::app::App) {
    let queue = SCHOOL_QUEUE.with(|q| std::mem::take(&mut *q.borrow_mut()));
    for (t, id, params, request) in queue {
        let params: serde_json::Value = serde_json::from_str(&params).unwrap_or_else(|_| serde_json::json!({}));
        let before = app.status.as_ref().map(|s| s.text.clone());
        let reply = if id == "school.workspace" {
            // Window > Workspace from the host page ("Simple tools" / "More tools").
            let key = params.get("key").and_then(|k| k.as_str()).unwrap_or("essentials").to_string();
            app.switch_workspace(&key);
            app.dock_changed();
            serde_json::json!({"ok": true, "result": {"current": app.prefs.workspaces.current}})
        } else if id == "school.invoke" {
            // As a menu click or shortcut: asks for a name or file first when the command needs one.
            let target = params.get("id").and_then(|k| k.as_str()).unwrap_or("").to_string();
            match anicraft_engine::commands().into_iter().find(|c| c.id == target) {
                Some(spec) => {
                    app.invoke(spec.id);
                    serde_json::json!({"ok": true})
                }
                None => serde_json::json!({"ok": false, "error": "unknown command"}),
            }
        } else if id == "school.workspace_reset" {
            app.reset_workspace();
            app.dock_changed();
            serde_json::json!({"ok": true})
        } else if request {
            app.request(&id, params);
            serde_json::json!({"ok": true})
        } else {
            match app.run(&id, params) {
                Some(v) => serde_json::json!({"ok": true, "result": v}),
                None => {
                    let now = app.status.as_ref().map(|s| s.text.clone());
                    serde_json::json!({"ok": false, "error": if now != before { now } else { None }})
                }
            }
        };
        SCHOOL_RESULTS.with(|r| {
            let mut r = r.borrow_mut();
            if r.len() > 200 {
                r.drain(..100);
            }
            r.push((t, reply.to_string()));
        });
    }
    let s = &app.s;
    let state = serde_json::json!({
        "ready": true,
        "width": s.doc.stage.width,
        "height": s.doc.stage.height,
        "fps": s.doc.stage.fps,
        "dirty": s.is_dirty(),
        "path": s.path.as_ref().map(|p| p.display().to_string()),
        "frame": s.frame,
        "scene": s.scene,
        "revision": s.revision,
        "start_screen": app.start.is_some(),
        "status": app.status.as_ref().map(|st| st.text.clone()),
        "status_error": app.status.as_ref().is_some_and(|st| st.error),
    })
    .to_string();
    SCHOOL_STATE.with(|c| *c.borrow_mut() = state);
}
''')

replace(app, """        if let Some(p) = platform::picked_file() {
            self.open_picked(p);
        }
""", """        if let Some(p) = platform::picked_file() {
            self.open_picked(p);
        }
        // School host bridge (jconnolly84/anicraft): the host page's commands.
        #[cfg(target_arch = "wasm32")]
        crate::web::school_frame(self);
""")

# ---- 3. hidden commands: refused wherever they come from, left out of the menus -------------
REFUSE = """        // School build: commands that don't work in a browser are switched off (host page).
        #[cfg(target_arch = "wasm32")]
        if crate::web::school_hidden(id) {
            self.status_err("That isn't available in the browser version.");
            return%s;
        }
"""
replace(app, """    pub fn run(&mut self, id: &str, params: Value) -> Option<Value> {
""", """    pub fn run(&mut self, id: &str, params: Value) -> Option<Value> {
""" + REFUSE % ' None')
replace(app, """    pub fn request(&mut self, id: &str, mut params: Value) {
""", """    pub fn request(&mut self, id: &str, mut params: Value) {
""" + REFUSE % '')
replace(app, """    pub fn perform(&mut self, id: &str, params: Value) -> Option<Value> {
""", """    pub fn perform(&mut self, id: &str, params: Value) -> Option<Value> {
""" + REFUSE % ' None')
replace(menus, """pub fn bar(app: &mut App, ui: &mut egui::Ui) {
    let cmds = commands();
""", """pub fn bar(app: &mut App, ui: &mut egui::Ui) {
    let cmds = commands();
    // School build: leave out what the host page hid (it doesn't work in a browser).
    #[cfg(target_arch = "wasm32")]
    let cmds: Vec<CommandSpec> = cmds.into_iter().filter(|c| !crate::web::school_hidden(c.id)).collect();
""")

replace(menus, """        for ((top, label), key) in TOP_MENUS.into_iter().zip(&labels).zip(&keys) {
""", """        for ((top, label), key) in TOP_MENUS.into_iter().zip(&labels).zip(&keys) {
            // School build: a whole menu the host page hid ("menu:Commands").
            #[cfg(target_arch = "wasm32")]
            if crate::web::school_hidden(&format!("menu:{top}")) {
                continue;
            }
""")
dialogs = root / 'src/dialogs.rs'
replace(dialogs, """    let mut v: Vec<Entry> = commands().into_iter().filter(runnable).map(Entry::Command).collect();
""", """    let mut v: Vec<Entry> = commands().into_iter().filter(runnable).map(Entry::Command).collect();
    // School build: the command palette leaves out what the host page hid.
    #[cfg(target_arch = "wasm32")]
    v.retain(|e| !matches!(e, Entry::Command(c) if crate::web::school_hidden(c.id)));
""")

replace(app, """            other => other,
        };
        if let Some(why) = platform::unavailable(id) {
""", """            other => other,
        };
        // School build: commands that don't work in a browser are switched off (host page).
        #[cfg(target_arch = "wasm32")]
        if crate::web::school_hidden(id) {
            self.status_err("That isn't available in the browser version.");
            return;
        }
        if let Some(why) = platform::unavailable(id) {
""")

# ---- 2. school templates --------------------------------------------------------------------
replace(templates, """pub static TEMPLATES: [Template; 6] = [
""", """pub static TEMPLATES: [Template; 11] = [
    // School templates (jconnolly84/anicraft): 25 fps, the UK video rate.
    Template { id: "school-animated-logo", name: "Animated logo", category: "School", description: "A 1920 × 1080 animated logo or ident at 25 fps, 5 seconds long, with title-safe area and centre on a guide layer", build: school_logo },
    Template { id: "school-banner-728x90", name: "Web banner 728 × 90", category: "School", description: "A 728 × 90 web banner at 25 fps, 15 seconds long, with its safe area on a guide layer", build: school_banner_728x90 },
    Template { id: "school-banner-300x250", name: "Web banner 300 × 250", category: "School", description: "A 300 × 250 web banner at 25 fps, 15 seconds long, with its safe area on a guide layer", build: school_banner_300x250 },
    Template { id: "school-social-square", name: "Social square", category: "School", description: "A 1080 × 1080 social media post at 25 fps, 15 seconds long, with a safe margin and thirds on a guide layer", build: school_social_square },
    Template { id: "school-character-scene", name: "Character scene", category: "School", description: "A 1920 × 1080 scene at 25 fps, 10 seconds long, with a ground line and safe areas on a guide layer, and layers for character, props and background", build: school_character_scene },
""")
replace(templates, """fn banner(width: u32, height: u32) -> Document {
    const FRAMES: u32 = 24 * 15;
    let mut d = blank(width, height, 24.0);
""", """fn banner(width: u32, height: u32) -> Document {
    banner_at(width, height, 24.0)
}

/// A banner at this frame rate, 15 seconds long (school patch: upstream's is 24 fps).
fn banner_at(width: u32, height: u32, fps: f32) -> Document {
    #[allow(non_snake_case)]
    let FRAMES: u32 = (fps * 15.0) as u32;
    let mut d = blank(width, height, fps);
""")
append(templates, r'''
// ----- school templates (jconnolly84/anicraft, scripts/patch_anicraft_source.py) ------------

fn school_banner_728x90() -> Document {
    banner_at(728, 90, 25.0)
}

fn school_banner_300x250() -> Document {
    banner_at(300, 250, 25.0)
}

/// Title-safe (90 %) and action-safe (93 %) areas and the centre cross, for 1920 × 1080.
fn school_hd_guides(d: &mut Document) -> Vec<Arc<Element>> {
    let (w, h) = (1920.0, 1080.0);
    let safe = |d: &mut Document, name: &str, keep: f32, color: u32| {
        let (mx, my) = (w * (1.0 - keep) / 2.0, h * (1.0 - keep) / 2.0);
        outline(d, name, (mx, my, w - 2.0 * mx, h - 2.0 * my), color, 2.0)
    };
    vec![
        safe(d, "Action safe", 0.93, GUIDE_SOFT),
        safe(d, "Title safe", 0.90, GUIDE),
        line(d, "Centre", (w / 2.0 - 30.0, h / 2.0), (w / 2.0 + 30.0, h / 2.0), GUIDE, 2.0),
        line(d, "Centre", (w / 2.0, h / 2.0 - 30.0), (w / 2.0, h / 2.0 + 30.0), GUIDE, 2.0),
    ]
}

/// An animated logo: 5 seconds at 25 fps, layers for the text, the logo and a background.
fn school_logo() -> Document {
    const FRAMES: u32 = 25 * 5;
    let mut d = blank(1920, 1080, 25.0);
    let guides = school_hd_guides(&mut d);
    let mut layers = vec![layer(&mut d, "Safe areas", LayerKind::Guide, GUIDE, FRAMES, guides)];
    layers.extend(drawing_layers(&mut d, &["Text", "Logo", "Background"], FRAMES));
    d.timeline_mut(0).layers = layers;
    d
}

/// A post at 25 fps (upstream's social square, at the school's frame rate), 15 seconds long.
fn school_social_square() -> Document {
    let mut d = social_square();
    d.stage.fps = 25.0;
    for l in &mut d.timeline_mut(0).layers {
        for k in &mut Arc::make_mut(l).keyframes {
            Arc::make_mut(k).duration = 25 * 15;
        }
    }
    d
}

/// A character scene: 10 seconds at 25 fps, a ground line on the guide layer, and layers for
/// the character, props and background.
fn school_character_scene() -> Document {
    const FRAMES: u32 = 25 * 10;
    let mut d = blank(1920, 1080, 25.0);
    let mut guides = school_hd_guides(&mut d);
    guides.push(line(&mut d, "Ground", (0.0, 900.0), (1920.0, 900.0), GUIDE, 2.0));
    let mut layers = vec![layer(&mut d, "Safe areas", LayerKind::Guide, GUIDE, FRAMES, guides)];
    layers.extend(drawing_layers(&mut d, &["Character", "Props", "Background"], FRAMES));
    d.timeline_mut(0).layers = layers;
    d
}
''')
# ---- 4. school font library ------------------------------------------------------------------
# All the school fonts in the Text font menu; a font's files are fetched by the host page when it
# is first chosen (host/fonts.js), then the choice is made. Text keeps its glyph outlines in the
# document, so drawing, tweens, exports and saved files never need the font file again.
text_lib = root / 'crates/text/src/lib.rs'
panels = root / 'src/panels.rs'

replace(text_lib, """    pub fn get() -> &'static Fonts {
        FONTS.get_or_init(|| {
""", """    pub fn get() -> &'static Fonts {
        // School patch 4 (jconnolly84/anicraft): the newest library once school fonts were added.
        if let Some(f) = *SCHOOL_CURRENT.read().unwrap_or_else(std::sync::PoisonError::into_inner) {
            return f;
        }
        FONTS.get_or_init(|| {
""")

replace(text_lib, """    pub fn resolve(&self, asked: &str) -> Option<String> {
        let find = |name: &str| self.families.iter().find(|f| f.eq_ignore_ascii_case(name)).cloned();
        if !asked.trim().is_empty()
            && let Some(f) = find(asked.trim())
        {
            return Some(f);
        }
""", """    pub fn resolve(&self, asked: &str) -> Option<String> {
        let find = |name: &str| self.families.iter().find(|f| f.eq_ignore_ascii_case(name)).cloned();
        if !asked.trim().is_empty()
            && let Some(f) = find(asked.trim())
        {
            return Some(f);
        }
        // School patch 4: a school font that isn't loaded yet is asked for (the host page fetches it).
        if self.school_is_pending(asked.trim()) {
            Fonts::school_want(asked.trim());
        }
""")

append(text_lib, r'''
// ----- school font library (jconnolly84/anicraft, scripts/patch_anicraft_source.py, patch 4) --

/// The library after school fonts were added (each addition builds a new one; the old one is
/// kept, as `Fonts::get` hands out `&'static` references).
static SCHOOL_CURRENT: std::sync::RwLock<Option<&'static Fonts>> = std::sync::RwLock::new(None);
/// Every school family the font menu offers, loaded or not (set by the host page).
static SCHOOL_CATALOG: std::sync::RwLock<Vec<String>> = std::sync::RwLock::new(Vec::new());
/// School families text asked for that aren't loaded yet (the host page fetches them).
static SCHOOL_WANTED: std::sync::Mutex<Vec<String>> = std::sync::Mutex::new(Vec::new());

impl Fonts {
    /// Add font files to the library (a new library replaces the current one). Returns how many
    /// faces were added.
    pub fn school_add(faces: Vec<Vec<u8>>) -> usize {
        let mut db = Fonts::get().db.clone();
        let before = db.len();
        for f in faces {
            db.load_font_data(f);
        }
        let added = db.len().saturating_sub(before);
        if added > 0 {
            let next: &'static Fonts = Box::leak(Box::new(Fonts::from_db(db)));
            *SCHOOL_CURRENT.write().unwrap_or_else(std::sync::PoisonError::into_inner) = Some(next);
        }
        added
    }

    /// The school families the font menu offers.
    pub fn school_set_catalog(families: Vec<String>) {
        *SCHOOL_CATALOG.write().unwrap_or_else(std::sync::PoisonError::into_inner) = families;
    }

    /// Installed families plus the school catalog, sorted, for the font menu.
    pub fn school_menu_families(&self) -> Vec<String> {
        let mut v = self.families.clone();
        for f in SCHOOL_CATALOG.read().unwrap_or_else(std::sync::PoisonError::into_inner).iter() {
            if !v.iter().any(|x| x.eq_ignore_ascii_case(f)) {
                v.push(f.clone());
            }
        }
        v.sort_by_key(|f| f.to_lowercase());
        v
    }

    /// A school family that is in the menu but not loaded yet.
    pub fn school_is_pending(&self, family: &str) -> bool {
        !family.is_empty()
            && !self.families.iter().any(|f| f.eq_ignore_ascii_case(family))
            && SCHOOL_CATALOG.read().unwrap_or_else(std::sync::PoisonError::into_inner).iter().any(|f| f.eq_ignore_ascii_case(family))
    }

    /// Ask the host page for a school family.
    pub fn school_want(family: &str) {
        let mut w = SCHOOL_WANTED.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
        if !w.iter().any(|f| f == family) {
            w.push(family.to_string());
        }
    }

    /// The families asked for since the last call.
    pub fn school_take_wanted() -> Vec<String> {
        std::mem::take(&mut *SCHOOL_WANTED.lock().unwrap_or_else(std::sync::PoisonError::into_inner))
    }
}
''')

replace(panels, """    let families = app.font_families.get_or_insert_with(|| anicraft_engine::text::Fonts::get().families().to_vec()).clone();
    let mut out: Option<(&'static str, Value)> = None;
    row_prose(ui, tr!("Font"), |ui| {
""", """    let families = app.font_families.get_or_insert_with(|| anicraft_engine::text::Fonts::get().school_menu_families()).clone();
    let mut out: Option<(&'static str, Value)> = None;
    // School patch 4: a school font chosen before it was loaded is chosen now that it is here.
    #[cfg(target_arch = "wasm32")]
    if let Some(f) = crate::web::school_font_ready() {
        st.font = f.clone();
        out = Some((tr_noop!("Font"), json!({"font": f})));
    }
    row_prose(ui, tr!("Font"), |ui| {
""")
replace(panels, """                if ui.selectable_label(*f == shown, f).clicked() {
                    st.font = f.clone();
""", """                if ui.selectable_label(*f == shown, f).clicked() {
                    // School patch 4: a school font not loaded yet is fetched first (host page).
                    #[cfg(target_arch = "wasm32")]
                    if anicraft_engine::text::Fonts::get().school_is_pending(f) {
                        crate::web::school_font_wait(f);
                        continue;
                    }
                    st.font = f.clone();
""")

replace(web, """    let _ = js_sys::Reflect::set(&window, &JsValue::from_str("anicraftSchool"), &obj);
}
""", """    // School patch 4: the school font library.
    let font_catalog = Closure::<dyn FnMut(String) -> bool>::new(|json: String| match serde_json::from_str::<Vec<String>>(&json) {
        Ok(families) => {
            anicraft_engine::text::Fonts::school_set_catalog(families);
            SCHOOL_FONTS_CHANGED.with(|c| c.set(true));
            repaint();
            true
        }
        Err(_) => false,
    });
    school_set(&obj, "fontCatalog", font_catalog.as_ref());
    font_catalog.forget();
    let fonts_wanted = Closure::<dyn FnMut() -> String>::new(|| serde_json::json!(anicraft_engine::text::Fonts::school_take_wanted()).to_string());
    school_set(&obj, "fontsWanted", fonts_wanted.as_ref());
    fonts_wanted.forget();
    let add_fonts = Closure::<dyn FnMut(String, js_sys::Array) -> u32>::new(|family: String, files: js_sys::Array| {
        let faces: Vec<Vec<u8>> = files.iter().filter_map(|f| f.dyn_into::<js_sys::Uint8Array>().ok()).map(|a| a.to_vec()).collect();
        let n = anicraft_engine::text::Fonts::school_add(faces);
        SCHOOL_FONT_WAIT.with(|w| {
            if w.borrow().as_deref().is_some_and(|x| x.eq_ignore_ascii_case(&family)) {
                *w.borrow_mut() = None;
                SCHOOL_FONT_READY.with(|r| *r.borrow_mut() = Some(family.clone()));
            }
        });
        SCHOOL_FONTS_CHANGED.with(|c| c.set(true));
        repaint();
        n as u32
    });
    school_set(&obj, "addFonts", add_fonts.as_ref());
    add_fonts.forget();
    let _ = js_sys::Reflect::set(&window, &JsValue::from_str("anicraftSchool"), &obj);
}

thread_local! {
    /// The school font chosen in a font menu while its file was on its way (patch 4).
    static SCHOOL_FONT_WAIT: RefCell<Option<String>> = const { RefCell::new(None) };
    /// That font, now loaded: the font menu makes the choice on its next frame.
    static SCHOOL_FONT_READY: RefCell<Option<String>> = const { RefCell::new(None) };
    /// The menu's family list must be read again.
    static SCHOOL_FONTS_CHANGED: Cell<bool> = const { Cell::new(false) };
}

/// A school font was chosen before it was loaded: ask the host page for it (patch 4).
pub fn school_font_wait(family: &str) {
    anicraft_engine::text::Fonts::school_want(family);
    SCHOOL_FONT_WAIT.with(|w| *w.borrow_mut() = Some(family.to_string()));
    SCHOOL_FONT_READY.with(|r| *r.borrow_mut() = None);
    let found = family.to_string();
    SCHOOL_STATE_NOTE.with(|n| *n.borrow_mut() = Some(found));
    repaint();
}

thread_local! {
    /// The family last asked for from a font menu (shown in `state()` as `font_waiting`).
    static SCHOOL_STATE_NOTE: RefCell<Option<String>> = const { RefCell::new(None) };
}

/// The waited-for school font, once it is loaded (taken once).
pub fn school_font_ready() -> Option<String> {
    let f = SCHOOL_FONT_READY.with(|r| r.borrow_mut().take());
    if f.is_some() {
        SCHOOL_STATE_NOTE.with(|n| *n.borrow_mut() = None);
    }
    f
}
""")
replace(web, """pub fn school_frame(app: &mut crate::app::App) {
    let queue = SCHOOL_QUEUE.with(|q| std::mem::take(&mut *q.borrow_mut()));
""", """pub fn school_frame(app: &mut crate::app::App) {
    // School patch 4: the font menu reads its families again after the school list changed.
    if SCHOOL_FONTS_CHANGED.with(|c| c.replace(false)) {
        app.font_families = None;
    }
    let queue = SCHOOL_QUEUE.with(|q| std::mem::take(&mut *q.borrow_mut()));
""")
replace(web, """        "status_error": app.status.as_ref().is_some_and(|st| st.error),
    })""", """        "status_error": app.status.as_ref().is_some_and(|st| st.error),
        "font_waiting": SCHOOL_STATE_NOTE.with(|n| n.borrow().clone()),
    })""")

print('AniCraft school patches applied.')
