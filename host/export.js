// Exports from the top bar. AniCraft's own exports (GIF, PNG, sequences, Lottie, HTML…) run as
// they do from File › Export. MP4 is made here: AniCraft's video export needs ffmpeg, which a web
// page can't start, so this page asks AniCraft for PNG frames (and the sound as WAV), encodes them
// with the browser's own H.264 / AAC encoder (WebCodecs) and packs an MP4 (mp4-muxer, MIT).
'use strict';
(function () {
  const H = window.HostAni;
  const status = document.getElementById('export-status');
  const say = (t) => { status.textContent = t; };
  let busy = false;

  // While capturing, files AniCraft hands to the browser as downloads come here instead.
  async function capture(fn) {
    const win = H.frame.contentWindow;
    const proto = win.HTMLAnchorElement.prototype;
    const original = proto.click;
    const files = [];
    const pending = [];
    proto.click = function () {
      if (this.download && this.href.startsWith('blob:')) {
        const name = this.download;
        pending.push(win.fetch(this.href).then((r) => r.blob()).then((b) => files.push({ name, blob: b })));
      } else original.call(this);
    };
    try {
      const r = await fn();
      await Promise.all(pending);
      return { r, files };
    } finally {
      proto.click = original;
    }
  }

  function download(blob, name) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  }

  function baseName() {
    const p = H.state().path;
    return p ? p.replace(/\.[^.]+$/, '') : 'my-animation';
  }

  async function movieInfo() {
    const r = await H.run('doc.info');
    if (!r.ok) throw new Error(r.error || 'AniCraft did not answer');
    const scenes = r.result.scenes || [];
    const frames = scenes.reduce((n, s) => n + (s.frames || 0), 0) || r.result.frames || 1;
    const st = H.state();
    return { frames, fps: st.fps, width: st.width, height: st.height };
  }

  // ---- a minimal ZIP writer (stored, no compression: PNG/SVG frames are already compressed) ----
  const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  const crc32 = (b) => { let c = 0xffffffff; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  async function zip(files) {
    const enc = new TextEncoder();
    const parts = [];
    const central = [];
    let offset = 0;
    for (const f of files) {
      const data = new Uint8Array(await f.blob.arrayBuffer());
      const name = enc.encode(f.name);
      const crc = crc32(data);
      const h = new DataView(new ArrayBuffer(30));
      h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint32(14, crc, true);
      h.setUint32(18, data.length, true); h.setUint32(22, data.length, true); h.setUint16(26, name.length, true);
      parts.push(h.buffer, name, data);
      const c = new DataView(new ArrayBuffer(46));
      c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint32(16, crc, true);
      c.setUint32(20, data.length, true); c.setUint32(24, data.length, true); c.setUint16(28, name.length, true); c.setUint32(42, offset, true);
      central.push(c.buffer, name);
      offset += 30 + name.length + data.length;
    }
    const size = central.reduce((n, p) => n + p.byteLength, 0);
    const e = new DataView(new ArrayBuffer(22));
    e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true);
    e.setUint32(12, size, true); e.setUint32(16, offset, true);
    return new Blob([...parts, ...central, e.buffer], { type: 'application/zip' });
  }

  // ---- MP4 ----
  async function exportMp4() {
    if (!('VideoEncoder' in window)) throw new Error('This browser cannot make MP4 files. Use Chrome or Edge, or export an animated GIF.');
    const m = await movieInfo();
    const fps = m.fps;
    const config = { codec: 'avc1.640028', width: m.width, height: m.height, bitrate: Math.min(12e6, Math.max(1e6, m.width * m.height * fps * 0.12)), framerate: fps, latencyMode: 'quality' };
    if (!(await VideoEncoder.isConfigSupported(config)).supported) {
      config.codec = 'avc1.42E028';
      if (!(await VideoEncoder.isConfigSupported(config)).supported) throw new Error('This computer\'s browser has no H.264 encoder for this size. Export an animated GIF instead.');
    }
    // The sound, if the animation has any.
    say('MP4: getting the sound…');
    const snd = await capture(() => H.run('file.export_audio', { path: 'sound.wav', rate: 48000 }));
    let audio = null;
    if (snd.r.ok && snd.r.result.sounds > 0 && snd.files.length && 'AudioEncoder' in window) {
      const ac = new OfflineAudioContext(2, 1, 48000);
      const buf = await ac.decodeAudioData(await snd.files[0].blob.arrayBuffer());
      const aconf = { codec: 'mp4a.40.2', sampleRate: 48000, numberOfChannels: 2, bitrate: 160000 };
      if ((await AudioEncoder.isConfigSupported(aconf)).supported) audio = { buf, aconf };
    }
    const muxer = new Mp4Muxer.Muxer({
      target: new Mp4Muxer.ArrayBufferTarget(),
      video: { codec: 'avc', width: m.width, height: m.height, frameRate: fps },
      audio: audio ? { codec: 'aac', numberOfChannels: 2, sampleRate: 48000 } : undefined,
      fastStart: 'in-memory',
    });
    let failure = null;
    const venc = new VideoEncoder({ output: (c, meta) => muxer.addVideoChunk(c, meta), error: (e) => { failure = e; } });
    venc.configure(config);
    const CHUNK = 50;
    const t0 = performance.now();
    for (let from = 0; from < m.frames; from += CHUNK) {
      const to = Math.min(from + CHUNK, m.frames) - 1;
      say(`MP4: frame ${from + 1} of ${m.frames}…`);
      const got = await capture(() => H.run('file.export_png_sequence', { dir: 'frames', from, to }));
      if (!got.r.ok) throw new Error(got.r.error || 'AniCraft could not draw the frames');
      got.files.sort((a, b) => a.name.localeCompare(b.name));
      for (let i = 0; i < got.files.length; i++) {
        if (failure) throw failure;
        const n = from + i;
        const bmp = await createImageBitmap(got.files[i].blob);
        const vf = new VideoFrame(bmp, { timestamp: Math.round((n * 1e6) / fps), duration: Math.round(1e6 / fps) });
        venc.encode(vf, { keyFrame: n % (Math.round(fps) * 2) === 0 });
        vf.close();
        bmp.close();
        while (venc.encodeQueueSize > 4) await H.sleep(5);
      }
    }
    await venc.flush();
    venc.close();
    if (audio) {
      say('MP4: adding the sound…');
      const aenc = new AudioEncoder({ output: (c, meta) => muxer.addAudioChunk(c, meta), error: (e) => { failure = e; } });
      aenc.configure(audio.aconf);
      const { buf } = audio;
      const length = Math.min(buf.length, Math.ceil((m.frames / fps) * 48000));
      const ch = [buf.getChannelData(0), buf.numberOfChannels > 1 ? buf.getChannelData(1) : buf.getChannelData(0)];
      for (let s = 0; s < length; s += 1024) {
        const n = Math.min(1024, length - s);
        const data = new Float32Array(n * 2);
        data.set(ch[0].subarray(s, s + n), 0);
        data.set(ch[1].subarray(s, s + n), n);
        const ad = new AudioData({ format: 'f32-planar', sampleRate: 48000, numberOfFrames: n, numberOfChannels: 2, timestamp: Math.round((s * 1e6) / 48000), data });
        aenc.encode(ad);
        ad.close();
      }
      await aenc.flush();
      aenc.close();
    }
    if (failure) throw failure;
    muxer.finalize();
    const blob = new Blob([muxer.target.buffer], { type: 'video/mp4' });
    H.lastExport = { kind: 'mp4', frames: m.frames, ms: Math.round(performance.now() - t0), bytes: blob.size, audio: !!audio, codec: config.codec };
    download(blob, baseName() + '.mp4');
    return `MP4 ready: ${m.frames} frames, ${(blob.size / 1e6).toFixed(1)} MB${audio ? ', with sound' : ''}. Check your Downloads.`;
  }

  // ---- AniCraft's own exports (tested in the browser) ----
  const OWN = {
    gif: { label: 'Animated GIF', run: () => H.run('file.export_gif', { path: baseName() + '.gif' }) },
    webp: { label: 'Animated WebP', run: () => H.run('file.export_webp', { path: baseName() + '.webp' }) },
    html: { label: 'Web page (HTML)', run: () => H.run('file.export_html', { path: baseName() + '.html' }) },
    lottie: { label: 'Lottie (JSON)', run: () => H.run('file.export_lottie', { path: baseName() + '.json' }) },
    png: { label: 'This frame as PNG', run: () => H.run('file.export_png', { path: baseName() + '.png' }) },
    svg: { label: 'This frame as SVG', run: () => H.run('file.export_svg', { path: baseName() + '.svg' }) },
  };

  async function zipped(kind) {
    const m = await movieInfo();
    const cmd = kind === 'pngzip' ? 'file.export_png_sequence' : 'file.export_svg_sequence';
    const got = await capture(() => H.run(cmd, { dir: 'frames' }));
    if (!got.r.ok) throw new Error(got.r.error || 'AniCraft could not draw the frames');
    got.files.sort((a, b) => a.name.localeCompare(b.name));
    const blob = await zip(got.files);
    download(blob, baseName() + (kind === 'pngzip' ? '-png-frames.zip' : '-svg-frames.zip'));
    return `${got.files.length} of ${m.frames} frames in a .zip file. Check your Downloads.`;
  }

  async function sprite() {
    const m = await movieInfo();
    // AniCraft's limit is 16,777,216 pixels per sheet: scale the frames down to fit.
    const scale = Math.min(1, Math.sqrt(16e6 / (m.width * m.height * m.frames)));
    const r = await H.run('file.export_sprite_sheet', { path: baseName() + '-sheet.png', scale: Math.floor(scale * 100) / 100 });
    if (!r.ok) throw new Error(r.error);
    return `Sprite sheet and its .json frame map downloaded${scale < 1 ? ` (frames at ${Math.floor(scale * 100)} % size)` : ''}.`;
  }

  async function go(kind) {
    if (busy) return;
    busy = true;
    document.body.classList.add('exporting');
    try {
      await H.ready;
      let msg;
      if (kind === 'mp4') msg = await exportMp4();
      else if (kind === 'pngzip' || kind === 'svgzip') { say('Drawing the frames…'); msg = await zipped(kind); }
      else if (kind === 'sprite') { say('Making the sprite sheet…'); msg = await sprite(); }
      else {
        say(OWN[kind].label + '…');
        await H.sleep(30);
        const r = await OWN[kind].run();
        if (!r.ok) throw new Error(r.error || 'it did not work');
        msg = OWN[kind].label + ' downloaded. Check your Downloads.';
      }
      say('');
      H.toast(msg);
    } catch (e) {
      say('');
      H.toast('Export did not work: ' + (e && e.message ? e.message : e), 'warn');
    } finally {
      busy = false;
      document.body.classList.remove('exporting');
      const d = document.getElementById('export-more');
      if (d) d.open = false;
    }
  }
  H.exportAs = go;
  document.querySelectorAll('[data-export]').forEach((b) => b.addEventListener('click', () => go(b.dataset.export)));
})();
