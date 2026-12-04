// 阶段 5 硬门：歌词可见性 / 出框 / 重叠检测（必须在导出前跑）
//
// ⚠️ 判据已用导出真值帧校准三轮（详见 references/quality_gate_calibration.md）：
//   第1轮：出框检测 6/6 帧与真值一致；但重叠检测误报 147 处
//   第2轮：真因 = text.js 的 makeTexture 给纹理加了 fontPx(110px) 水平内边距，
//          而 PlaneGeometry(aspect,1) 用的是含留白的整个面片宽度。
//          短词("me"/"the")留白占比 40-46% → 几何盒重叠但墨迹不接触。
//          修法：从纹理 alpha 通道扫出真实墨迹边界，用它替代面片边界。
//   第3轮：⚠️ 采样方式本身有系统性缺陷 —— 跳跃采样会让 fxEng 一次扫描吞掉
//          两个采样点之间【全部】词事件（3.76s ≈ 9 个词的 fx 同时触发：
//          amplify→textScale 1.6、focus→fov 30、impact→camPush、global_shake），
//          造成 fx 堆积假象（inkNdc 冲到 1.6）。而导出是顺序步进、fx 逐个触发
//          并按指数衰减，两者状态完全不同。
//          修法：门改成与导出【完全一致的顺序步进】——逐帧 noDraw 推进整条时间轴，
//          只在采样点做完整渲染与测量。这样 fxState 与导出帧严格一致。
//
// 用法：
//   playwright-cli open http://127.0.0.1:<port>/
//   playwright-cli --raw run-code --filename=scripts/mv_quality_gate.js
async page => {
  const CFG = {
    w: 1920, h: 1080, fps: 30,
    hard: 1.00,          // |ndc| > hard → 墨迹在画框外
    soft: 0.85,          // |center ndc| > soft → 贴边危险
    samplesPerLine: 3,   // 每行采样：首 / 中 / 尾
    inkAlpha: 16,        // 墨迹判定阈值（0-255）；shader smoothstep(0.06,..) ≈ 16/255
    ovHardGap: -0.02,    // 真交叠：墨迹重叠超过此值（NDC）
    ovHardY: 0.30,       // 且 y 方向墨迹重叠占较矮词比例超过此值
    onlyScenes: null,    // 例如 ['bridge']；null = 全部
  };

  const R = await page.evaluate(async (CFG) => {
    const MV = window.__mv;
    if (!MV) return { fatal: 'window.__mv 不存在：页面未加载完或 main.js 未暴露钩子' };
    const Vec3 = MV.camera.position.constructor;   // 与工程同源 THREE.Vector3

    MV.pause();                                    // 关键：防 rAF 插入重绘
    const sz = MV.setSize(CFG.w, CFG.h, 1);
    await new Promise(r => setTimeout(r, 350));
    if (sz.bufW !== CFG.w || sz.bufH !== CFG.h) {
      return { fatal: `buffer 未生效：期望 ${CFG.w}x${CFG.h}，实际 ${sz.bufW}x${sz.bufH}` };
    }

    const track = MV.track;
    const lines = track.mv.lines;
    const dt = 1 / CFG.fps;

    // ---------- 1. 先收集全部采样点，按时间排序 ----------
    // ⚠️ 采样窗口必须用【词的真实时间范围】，不能用行的声明范围 L.s/L.e。
    // 实测 L38：声明 154.854–163.128（8.3s），但它的两个词只占 154.854–155.368（0.5s），
    // 且概率 p=0.04/0.00（conf=low 的 ASR 噪声行）。按声明范围采样会在 t=158.99
    // 取到「无可见词」→ 误报 NEVER_SHOWN，把一个数据质量问题伪装成动画缺陷。
    const samples = [];
    const dataIssues = [];
    for (let li = 0; li < lines.length; li++) {
      const L = lines[li];
      const n = Math.max(1, CFG.samplesPerLine);
      const ws = (track.wordsOfLine ? track.wordsOfLine(li) : []) || [];
      let w0 = L.s, w1 = L.e;
      if (ws.length) {
        w0 = Math.min.apply(null, ws.map(x => x.s));
        w1 = Math.max.apply(null, ws.map(x => x.e));
      }
      // 数据一致性检查：行的声明时长远大于词的实际跨度 → 时间轴数据有问题
      const declared = L.e - L.s, actual = w1 - w0;
      if (declared - actual > 1.0) {
        const minP = ws.length ? Math.min.apply(null, ws.map(x => x.p === undefined ? 1 : x.p)) : null;
        dataIssues.push({
          li, text: L.text, declared: +declared.toFixed(2), actual: +actual.toFixed(2),
          gap: +(declared - actual).toFixed(2), minP: minP === null ? null : +minP.toFixed(3),
          conf: L.conf || null, nWords: ws.length, sec: L.sec,
        });
      }
      // 内缩 0.06s，避开淡入淡出边缘（uOpacity<0.12 会被过滤掉）
      const pad = 0.06;
      const a = Math.min(w0 + pad, w1), b = Math.max(w1 - pad, a);
      for (let k = 0; k < n; k++) {
        const t = Math.min(a + (b - a) * (k / (n - 1 || 1)), track.dur - 0.001);
        samples.push({ li, k, t, frame: Math.min(Math.floor(t * CFG.fps), Math.ceil(track.dur * CFG.fps) - 1) });
      }
    }
    samples.sort((a, b) => a.frame - b.frame);
    const wantFrame = new Map();                   // frame -> [sample]
    for (const s of samples) {
      if (!wantFrame.has(s.frame)) wantFrame.set(s.frame, []);
      wantFrame.get(s.frame).push(s);
    }

    // ---------- 2. 墨迹边界：从纹理 alpha 通道扫真实墨迹（不用面片盒）----------
    const inkCache = new Map();
    const inkScanStats = { scanned: 0, failed: 0 };
    function inkFracOf(it) {
      const key = (it.w.w || '').toLowerCase();
      if (inkCache.has(key)) return inkCache.get(key);
      let r = null;
      try {
        const tex = it.mat && it.mat.uniforms && it.mat.uniforms.uMap && it.mat.uniforms.uMap.value;
        const cv = tex && tex.image;               // CanvasTexture.image 就是那张 canvas
        if (cv && cv.width && cv.height && cv.getContext) {
          const g = cv.getContext('2d', { willReadFrequently: true });
          const d = g.getImageData(0, 0, cv.width, cv.height).data;
          let x0 = cv.width, x1 = -1, y0 = cv.height, y1 = -1;
          for (let y = 0; y < cv.height; y++) {
            for (let x = 0; x < cv.width; x++) {
              if (d[(y * cv.width + x) * 4 + 3] >= CFG.inkAlpha) {
                if (x < x0) x0 = x; if (x > x1) x1 = x;
                if (y < y0) y0 = y; if (y > y1) y1 = y;
              }
            }
          }
          if (x1 >= 0) {
            r = { u0: x0 / cv.width, u1: (x1 + 1) / cv.width,
                  v0: 1 - (y1 + 1) / cv.height, v1: 1 - y0 / cv.height };  // canvas y 向下，UV 向上
            inkScanStats.scanned++;
          }
        }
      } catch (e) { /* 跨域 canvas 等：回退到面片盒 */ }
      if (!r) { r = { u0: 0, u1: 1, v0: 0, v1: 1, fallback: true }; inkScanStats.failed++; }
      inkCache.set(key, r);
      return r;
    }

    const cornerCache = new Map();
    function inkCornersLocal(it) {
      const k = (it.w.w || '').toLowerCase();
      if (cornerCache.has(k)) return cornerCache.get(k);
      const g = it.mesh.geometry;
      if (!g.boundingBox) g.computeBoundingBox();
      const b = g.boundingBox;
      const f = inkFracOf(it);
      const x0 = b.min.x + (b.max.x - b.min.x) * f.u0;
      const x1 = b.min.x + (b.max.x - b.min.x) * f.u1;
      const y0 = b.min.y + (b.max.y - b.min.y) * f.v0;
      const y1 = b.min.y + (b.max.y - b.min.y) * f.v1;
      const cs = [new Vec3(x0, y0, 0), new Vec3(x1, y0, 0),
                  new Vec3(x1, y1, 0), new Vec3(x0, y1, 0)];
      cornerCache.set(k, cs);
      return cs;
    }
    function projectBounds(corners, mesh) {
      let minX = 9, maxX = -9, minY = 9, maxY = -9;
      for (const c of corners) {
        const v = c.clone().applyMatrix4(mesh.matrixWorld).project(MV.camera);
        if (v.x < minX) minX = v.x;
        if (v.x > maxX) maxX = v.x;
        if (v.y < minY) minY = v.y;
        if (v.y > maxY) maxY = v.y;
      }
      return { minX, maxX, minY, maxY };
    }

    // ---------- 3. 顺序步进整条时间轴（与导出完全一致）----------
    MV.hardReset();
    const totalFrames = Math.ceil(track.dur * CFG.fps);
    const RANK = { OK: 0, EDGE: 1, CLIP: 2, INVISIBLE: 3, NEVER_SHOWN: 4 };
    const results = new Map();                     // "li:k" -> 测量结果
    const ovHard = [];
    let ovSkipOffscreen = 0;
    const t0 = performance.now();

    for (let f = 0; f < totalFrames; f++) {
      const isSample = wantFrame.has(f);
      // 非采样帧：noDraw 只推进 fx 积分状态，不做 GPU 合成（省时间）
      MV.renderAt(f * dt, f === 0 ? 0 : dt, isSample ? undefined : { noDraw: true });
      if (!isSample) {
        if (f % 400 === 0) await new Promise(r => setTimeout(r, 0));   // 让出事件循环
        continue;
      }
      const t = f * dt;
      for (const s of wantFrame.get(f)) {
        const li = s.li;
        const scene = track.sceneAt(t);
        const shot = track.shotAt(t);
        const entry = MV.lyrics.byLine.get(li);
        if (!entry) { results.set(`${li}:${s.k}`, { noEntry: true, t, scene: scene.id }); continue; }

        const boxes = [];
        for (const it of entry.items) {
          if (!it.mesh || !it.mesh.visible) continue;
          const u = it.mat && it.mat.uniforms;
          if (u && u.uOpacity && u.uOpacity.value < 0.12) continue;   // 淡入淡出中，不计
          const ink = projectBounds(inkCornersLocal(it), it.mesh);
          const maxAbs = Math.max(Math.abs(ink.minX), Math.abs(ink.maxX),
                                  Math.abs(ink.minY), Math.abs(ink.maxY));
          boxes.push({ w: it.w.w, offscreen: maxAbs > CFG.hard, ...ink,
                       cx: (ink.minX + ink.maxX) / 2, cy: (ink.minY + ink.maxY) / 2, maxAbs });
        }
        if (!boxes.length) {
          results.set(`${li}:${s.k}`, { noWord: true, t: +t.toFixed(2), scene: scene.id });
          continue;
        }

        let nOut = 0, maxAbs = 0, maxCenter = 0, worstW = '';
        for (const b of boxes) {
          if (b.offscreen) nOut++;
          if (b.maxAbs > maxAbs) { maxAbs = b.maxAbs; worstW = b.w; }
          const c = Math.max(Math.abs(b.cx), Math.abs(b.cy));
          if (c > maxCenter) maxCenter = c;
        }
        const verdict = nOut === boxes.length ? 'INVISIBLE'
                      : nOut > 0 ? 'CLIP'
                      : maxCenter > CFG.soft ? 'EDGE' : 'OK';

        results.set(`${li}:${s.k}`, {
          verdict, maxAbs: +maxAbs.toFixed(3), maxCenter: +maxCenter.toFixed(3),
          worstW, nBoxes: boxes.length, nOut,
          t: +t.toFixed(2), scene: scene.id, shot: shot && shot.id,
        });

        // 重叠：只对框内可见的词做（框外做重叠检测无意义）
        const inBox = boxes.filter(b => !b.offscreen);
        ovSkipOffscreen += boxes.length - inBox.length;
        inBox.sort((a, b) => a.cx - b.cx);
        for (let i = 0; i < inBox.length - 1; i++) {
          const a = inBox[i], b = inBox[i + 1];
          const gap = b.minX - a.maxX;
          const yOv = Math.min(a.maxY, b.maxY) - Math.max(a.minY, b.minY);
          if (yOv <= 0) continue;
          const hMin = Math.min(a.maxY - a.minY, b.maxY - b.minY) || 1;
          const yRatio = yOv / hMin;
          if (gap < CFG.ovHardGap && yRatio > CFG.ovHardY) {
            ovHard.push({ line: li, t: +t.toFixed(2), scene: scene.id,
                          pair: a.w + '|' + b.w, gap: +gap.toFixed(3), yRatio: +yRatio.toFixed(2) });
          }
        }
      }
      if (f % 200 === 0) await new Promise(r => setTimeout(r, 0));
    }
    const scanSec = (performance.now() - t0) / 1000;

    // ---------- 4. 行级汇总 ----------
    const lineRows = [];
    for (let li = 0; li < lines.length; li++) {
      const L = lines[li];
      const per = { n: 0, invisible: 0, clip: 0, edge: 0, ok: 0, noWord: 0, noEntry: 0,
                    maxNdc: 0, worstT: null, worstW: '' };
      let sceneId = null, shotId = null;
      for (let k = 0; k < CFG.samplesPerLine; k++) {
        const r = results.get(`${li}:${k}`);
        if (!r) continue;
        per.n++;
        if (r.scene) sceneId = r.scene;
        if (r.shot) shotId = r.shot;
        if (r.noEntry) { per.noEntry++; continue; }
        if (r.noWord) { per.noWord++; continue; }
        per[r.verdict === 'INVISIBLE' ? 'invisible'
           : r.verdict === 'CLIP' ? 'clip'
           : r.verdict === 'EDGE' ? 'edge' : 'ok']++;
        if (r.maxAbs > per.maxNdc) { per.maxNdc = r.maxAbs; per.worstT = r.t; per.worstW = r.worstW; }
      }
      let lv;
      if (per.n === 0 || per.noWord + per.noEntry === per.n) lv = 'NEVER_SHOWN';
      else if (per.invisible > 0) lv = 'INVISIBLE';
      else if (per.clip > 0)      lv = 'CLIP';
      else if (per.edge > 0)      lv = 'EDGE';
      else                        lv = 'OK';
      lineRows.push({ li, text: L.text, scene: sceneId, shot: shotId, sec: L.sec,
                      verdict: lv, rank: RANK[lv], ...per });
    }
    lineRows.sort((a, b) => b.rank - a.rank || b.maxNdc - a.maxNdc);

    const byScene = {};
    for (const r of lineRows) {
      const key = r.scene || '(none)';
      const s = byScene[key] || (byScene[key] = {
        scene: key, lines: 0, invisible: 0, clip: 0, edge: 0, ok: 0, neverShown: 0, maxNdc: 0 });
      s.lines++;
      if (r.verdict === 'INVISIBLE') s.invisible++;
      else if (r.verdict === 'CLIP') s.clip++;
      else if (r.verdict === 'EDGE') s.edge++;
      else if (r.verdict === 'NEVER_SHOWN') s.neverShown++;
      else s.ok++;
      if (r.maxNdc > s.maxNdc) s.maxNdc = r.maxNdc;
    }

    const bad = lineRows.filter(r => r.rank >= RANK.CLIP);
    return {
      ok: bad.length === 0 && ovHard.length === 0,
      mode: 'sequential-step (与导出一致，无 fx 堆积假象)',
      scanSec: +scanSec.toFixed(1), totalFrames, nSamples: samples.length,
      inkScanStats, ovSkipOffscreen, nLines: lines.length,
      // 数据一致性问题（行声明时长 ≫ 词实际跨度）→ 属于时间轴数据缺陷，不是动画缺陷。
      // 必须单独报告，否则会把 ASR 噪声行误判成 NEVER_SHOWN 而让人去改动画
      dataIssues,
      counts: {
        neverShown: lineRows.filter(r => r.verdict === 'NEVER_SHOWN').length,
        invisible:  lineRows.filter(r => r.verdict === 'INVISIBLE').length,
        clip:       lineRows.filter(r => r.verdict === 'CLIP').length,
        edge:       lineRows.filter(r => r.verdict === 'EDGE').length,
        ok:         lineRows.filter(r => r.verdict === 'OK').length,
      },
      badLines: bad, edgeLines: lineRows.filter(r => r.verdict === 'EDGE'),
      ovHardCount: ovHard.length, ovHard: ovHard.slice(0, 25),
      byScene: Object.values(byScene).sort((a, b) =>
        (b.invisible + b.neverShown + b.clip) - (a.invisible + a.neverShown + a.clip) || b.maxNdc - a.maxNdc),
    };
  }, CFG);

  // ---- 人读报告 ----
  const out = [];
  out.push('=== 阶段5 质量门：歌词可见性 / 出框 / 重叠（墨迹级判据 + 顺序步进）===');
  if (R.fatal) return '[FATAL] ' + R.fatal;
  const c = R.counts;
  out.push(`模式 ${R.mode}`);
  out.push(`顺序步进 ${R.totalFrames} 帧，测量 ${R.nSamples} 点（${R.nLines} 行 × ${CFG.samplesPerLine}），耗时 ${R.scanSec}s`);
  out.push(`墨迹扫描：成功 ${R.inkScanStats.scanned} 词，回退面片盒 ${R.inkScanStats.failed} 词`);
  out.push('');
  out.push('--- 行级判定汇总（严重度递减，基于墨迹而非面片）---');
  out.push(`  NEVER_SHOWN ${c.neverShown}   所有采样点都无可见词（这行从没显示过）  [FAIL]`);
  out.push(`  INVISIBLE   ${c.invisible}   墨迹全部在画框外 → 观众完全看不到     [FAIL]`);
  out.push(`  CLIP        ${c.clip}   部分墨迹出框（被裁切）                 [FAIL]`);
  out.push(`  EDGE        ${c.edge}   贴边未出框                              [WARN]`);
  out.push(`  OK          ${c.ok}   完整可见`);
  out.push('');
  out.push('--- 每 scene 汇总 ---');
  for (const s of R.byScene) {
    const nBad = s.neverShown + s.invisible + s.clip;
    const flag = nBad > 0 ? '[FAIL]' : (s.edge > 0 ? '[WARN]' : '[OK]  ');
    out.push(`  ${flag} ${String(s.scene).padEnd(16)} 行=${String(s.lines).padStart(2)}  ` +
             `不可见=${s.invisible} 未显示=${s.neverShown} 裁切=${s.clip} 贴边=${s.edge} 正常=${s.ok}  ` +
             `maxNdc=${s.maxNdc.toFixed(2)}`);
  }
  if (R.badLines.length) {
    out.push('');
    out.push(`--- [FAIL] 缺陷行 ${R.badLines.length} 条 ---`);
    for (const r of R.badLines) {
      out.push(`  ${r.verdict.padEnd(11)} L${String(r.li).padStart(2)} @${r.worstT}s  ${String(r.scene).padEnd(14)} ` +
               `inkNdc=${String(r.maxNdc).padStart(5)} "${r.worstW}"  ` +
               `采样[${r.invisible}不可见/${r.clip}裁切/${r.noWord}无词]  | ${r.text}`);
    }
  }
  if (R.edgeLines.length) {
    out.push('');
    out.push(`--- [WARN] 贴边 ${R.edgeLines.length} 条（不阻断，镜头微调易出框）---`);
    for (const r of R.edgeLines) out.push(`  L${r.li} @${r.worstT}s ${r.scene} inkNdc=${r.maxNdc} | ${r.text}`);
  }
  out.push('');
  out.push(`--- 重叠检测（墨迹级；已排除框外词 ${R.ovSkipOffscreen} 个）---`);
  out.push(`  真交叠 ${R.ovHardCount} 处  [FAIL 阈值: 墨迹 gap<${CFG.ovHardGap} 且 yRatio>${CFG.ovHardY}]`);
  for (const o of R.ovHard.slice(0, 25)) {
    out.push(`    L${o.line} @${o.t}s ${o.scene} ${o.pair} gap=${o.gap} yRatio=${o.yRatio}`);
  }
  if (R.dataIssues && R.dataIssues.length) {
    out.push('');
    out.push(`--- [DATA] 时间轴数据不一致 ${R.dataIssues.length} 行（非动画缺陷，改 data/*.json 即可）---`);
    out.push('    行声明时长 ≫ 词实际跨度，通常是 ASR 在低置信段吐出的噪声行。');
    out.push('    这类行按声明范围采样会误报 NEVER_SHOWN，故本报告已改用词的真实时间范围采样。');
    for (const d of R.dataIssues) {
      out.push(`    L${String(d.li).padStart(2)} ${d.sec} conf=${d.conf} 声明=${d.declared}s 实际=${d.actual}s ` +
               `(空 ${d.gap}s) 词数=${d.nWords} minP=${d.minP} | ${d.text}`);
    }
  }
  out.push('');
  out.push(R.ok
    ? '[PASS] 质量门通过：零不可见、零裁切、零真交叠。可以进阶段 6 导出。'
    : `[FAIL] 质量门未过：${R.badLines.length} 行歌词观众看不到或被裁切` +
      (R.ovHardCount ? `，另有 ${R.ovHardCount} 处墨迹真交叠` : '') +
      `。先修运镜注视点或歌词排版，再重跑本门。禁止直接导出。`);

  await page.evaluate(() => {
    window.__mv.setSize(window.innerWidth, window.innerHeight, Math.min(2, window.devicePixelRatio || 1));
  });
  return out.join('\n');
}
