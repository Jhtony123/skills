// 可读性量测：歌词墨迹在屏幕上的实际像素高度（质量门此前缺这一维）
//
// 为什么需要：修E 把 fitW 下限从 0.45 放到 0.18 后，出框与交叠全消，
// 但代价是部分行的词被缩得很小。质量门报 PASS（零出框/零交叠），
// 真值核验却发现 chorus3 歌词「明显过小近于不可读」——门有盲区。
//
// 判据：墨迹 NDC 高度 × (分辨率高/2) = 屏幕像素高度
//   ≥ 34px  舒适可读
//   24~34px 偏小但可读
//   16~24px 明显偏小（1080p 上勉强辨认）
//   < 16px  不可读
//
// 用法：playwright-cli --raw run-code --filename=scripts/mv_readability.js
async page => {
  const CFG = { w: 1920, h: 1080, fps: 30, samplesPerLine: 3, inkAlpha: 16 };

  const R = await page.evaluate(async (CFG) => {
    const MV = window.__mv;
    if (!MV) return { fatal: 'window.__mv 不存在' };
    MV.pause();
    const sz = MV.setSize(CFG.w, CFG.h, 1);
    await new Promise(r => setTimeout(r, 350));
    if (sz.bufW !== CFG.w || sz.bufH !== CFG.h) return { fatal: `buffer 未生效 ${sz.bufW}x${sz.bufH}` };

    const track = MV.track, lines = track.mv.lines, dt = 1 / CFG.fps;
    const PX_PER_NDC = CFG.h / 2;          // NDC 1.0 → 540px（1080p）

    // 采样点：与质量门同口径（用词的真实时间范围，不用行声明范围）
    const samples = [];
    for (let li = 0; li < lines.length; li++) {
      const L = lines[li];
      const ws = (track.wordsOfLine ? track.wordsOfLine(li) : []) || [];
      let w0 = L.s, w1 = L.e;
      if (ws.length) {
        w0 = Math.min.apply(null, ws.map(x => x.s));
        w1 = Math.max.apply(null, ws.map(x => x.e));
      }
      const pad = 0.06, a = Math.min(w0 + pad, w1), b = Math.max(w1 - pad, a);
      for (let k = 0; k < CFG.samplesPerLine; k++) {
        const t = Math.min(a + (b - a) * (k / (CFG.samplesPerLine - 1 || 1)), track.dur - 0.001);
        samples.push({ li, t, frame: Math.min(Math.floor(t * CFG.fps), Math.ceil(track.dur * CFG.fps) - 1) });
      }
    }
    samples.sort((a, b) => a.frame - b.frame);
    const want = new Map();
    for (const s of samples) {
      if (!want.has(s.frame)) want.set(s.frame, []);
      want.get(s.frame).push(s);
    }

    const total = Math.ceil(track.dur * CFG.fps);
    MV.hardReset();
    const per = new Map();                 // li -> {minPx, maxPx, sum, n, scene}
    for (let f = 0; f < total; f++) {
      const isS = want.has(f);
      MV.renderAt(f * dt, f === 0 ? 0 : dt, isS ? undefined : { noDraw: true });
      if (!isS) { if (f % 400 === 0) await new Promise(r => setTimeout(r, 0)); continue; }
      const t = f * dt;
      for (const s of want.get(f)) {
        const entry = MV.lyrics.byLine.get(s.li);
        if (!entry) continue;
        let nVis = 0, minPx = 1e9, maxPx = 0, sumPx = 0;
        for (const it of entry.items) {
          if (!it.mesh || !it.mesh.visible) continue;
          const u = it.mat && it.mat.uniforms;
          if (u && u.uOpacity && u.uOpacity.value < 0.12) continue;
          const g = it.mesh.geometry;
          if (!g.boundingBox) g.computeBoundingBox();
          // 墨迹高度（世界单位）→ 投影到屏幕。用 mesh 缩放后的实际高度近似：
          // 世界高度 × 投影比例。取包围盒上下边中点投影差，避免旋转导致的失真
          const b = g.boundingBox;
          const sc = it.mesh.scale ? it.mesh.scale.y : 1;
          const inkFrac = it.ink ? (it.ink.v1 - it.ink.v0) : 1;
          const worldH = (b.max.y - b.min.y) * sc * inkFrac;
          // 相机距离 → 像素/世界单位
          const wp = it.mesh.matrixWorld.elements;
          const cx = wp[12], cy = wp[13], cz = wp[14];
          const cam = MV.camera;
          const dz = Math.hypot(cx - cam.position.x, cy - cam.position.y, cz - cam.position.z);
          const fovR = (cam.fov || 55) * Math.PI / 180;
          const pxPerWorld = CFG.h / (2 * Math.tan(fovR / 2) * Math.max(0.2, dz));
          const px = worldH * pxPerWorld;
          if (!(px > 0)) continue;
          nVis++; sumPx += px;
          if (px < minPx) minPx = px;
          if (px > maxPx) maxPx = px;
        }
        if (!nVis) continue;
        const rec = per.get(s.li) || { li: s.li, minPx: 1e9, maxPx: 0, sum: 0, n: 0, scene: track.sceneAt(t).id, text: lines[s.li].text };
        rec.minPx = Math.min(rec.minPx, minPx);
        rec.maxPx = Math.max(rec.maxPx, maxPx);
        rec.sum += sumPx / nVis; rec.n++;
        per.set(s.li, rec);
      }
      if (f % 200 === 0) await new Promise(r => setTimeout(r, 0));
    }

    const rows = [...per.values()].map(r => ({ ...r, avgPx: +(r.sum / r.n).toFixed(1),
      minPx: +r.minPx.toFixed(1), maxPx: +r.maxPx.toFixed(1) }));
    rows.sort((a, b) => a.avgPx - b.avgPx);
    const band = p => p < 16 ? 'UNREADABLE' : p < 24 ? 'TOO_SMALL' : p < 34 ? 'SMALL' : 'OK';
    for (const r of rows) r.band = band(r.avgPx);
    const counts = { OK: 0, SMALL: 0, TOO_SMALL: 0, UNREADABLE: 0 };
    for (const r of rows) counts[r.band]++;
    MV.setSize(window.innerWidth, window.innerHeight, Math.min(2, window.devicePixelRatio || 1));
    return { rows, counts, n: rows.length };
  }, CFG);

  if (R.fatal) return '[FATAL] ' + R.fatal;
  const out = ['=== 歌词可读性量测（1080p 屏幕像素高度）==='];
  out.push(`判据: ≥34px 舒适 | 24-34px 偏小可读 | 16-24px 明显偏小 | <16px 不可读`);
  out.push(`测得 ${R.n} 行: OK ${R.counts.OK} · SMALL ${R.counts.SMALL} · TOO_SMALL ${R.counts.TOO_SMALL} · UNREADABLE ${R.counts.UNREADABLE}`);
  out.push('');
  out.push('--- 按平均字高升序（最小的在最前）---');
  for (const r of R.rows) {
    const flag = r.band === 'OK' ? '[OK]  ' : r.band === 'SMALL' ? '[WARN]' : '[FAIL]';
    out.push(`  ${flag} L${String(r.li).padStart(2)} ${String(r.scene).padEnd(13)} avg=${String(r.avgPx).padStart(5)}px  min=${String(r.minPx).padStart(5)}  max=${String(r.maxPx).padStart(5)}  ${r.band.padEnd(10)} | ${r.text}`);
  }
  return out.join('\n');
}
