// 阶段 6 前量测：组件隔离 + 分辨率扫描 + gl.finish() 真同步计时
//
// 用法：
//   playwright-cli --raw run-code --filename=scripts/mv_probe_perf.js
//
// 三条铁律（违反任一都会得出错误结论，见 references/pitfalls.md 第 1 条）：
//   1. 计时必须 gl.finish()，否则测的是 GPU 提交时间不是渲染时间
//   2. setSize 后必须回读 buffer 尺寸断言生效（本项目曾因此误判导出需 6-9 小时）
//   3. 预热 2 次再取中位数（首帧含 shader 编译与纹理上传）
async page => {
  const out = [];
  const T = 40.0;   // 取样时刻：挑画面最密的区间之一（副歌后段）
  const FPS = 30;

  const bench = await page.evaluate(async ({ T, FPS }) => {
    const MV = window.__mv;
    if (!MV) return { fatal: 'window.__mv 不存在' };
    const cv = document.getElementById('stage');
    const gl = cv.getContext('webgl2') || cv.getContext('webgl');

    MV.pause();                                  // 防 rAF 插入重绘
    MV.setSize(1280, 720, 1);
    MV.setQuality({ bloom: true, grade: true, arc: true, particles: true, lyrics: true });
    await new Promise(r => setTimeout(r, 300));

    const bufCheck = MV.bufSize();               // 回读校验
    if (bufCheck.w !== 1280 || bufCheck.h !== 720) {
      return { fatal: `buffer 未生效：期望 1280x720，实际 ${bufCheck.w}x${bufCheck.h}` };
    }

    const timeOnce = (t) => {
      MV.fxEng.resync(t);                        // 注意：resync 必须重置 _lastScanT
      const a = performance.now();
      MV.renderAt(t, 1 / FPS);
      if (gl) gl.finish();                       // 真同步
      return performance.now() - a;
    };
    const measure = (label, n) => {
      timeOnce(T); timeOnce(T);                  // 预热 2 次
      const xs = [];
      for (let i = 0; i < n; i++) xs.push(timeOnce(T + i / FPS));
      xs.sort((a, b) => a - b);
      return { label, med: +xs[Math.floor(xs.length / 2)].toFixed(1),
               min: +xs[0].toFixed(1), max: +xs[xs.length - 1].toFixed(1) };
    };

    // --- 组件隔离：逐个关，看谁最贵 ---
    const rows = [];
    rows.push(measure('A 完整（bloom+grade+全部）', 6));
    MV.setQuality({ bloom: false });     rows.push(measure('B 关 bloom', 6));   MV.setQuality({ bloom: true });
    MV.setQuality({ grade: false });     rows.push(measure('C 关 grade', 6));   MV.setQuality({ grade: true });
    MV.setQuality({ arc: false });       rows.push(measure('D 关贯穿元素', 6)); MV.setQuality({ arc: true });
    MV.setQuality({ particles: false }); rows.push(measure('E 关粒子', 6));     MV.setQuality({ particles: true });
    MV.setQuality({ lyrics: false });    rows.push(measure('F 关歌词', 6));     MV.setQuality({ lyrics: true });
    MV.setQuality({ arc: false, particles: false, lyrics: false });
    rows.push(measure('G 全关内容（仅后期+背景）', 6));
    MV.setQuality({ arc: true, particles: true, lyrics: true });
    MV.setQuality({ bloom: false, grade: false });
    rows.push(measure('H 关 bloom+grade', 6));
    MV.setQuality({ bloom: true, grade: true });

    const info = MV.renderer.info;
    const stats = {
      calls: info.render.calls, tris: info.render.triangles,
      lines: info.render.lines, points: info.render.points,
      geo: info.memory.geometries, tex: info.memory.textures,
      programs: info.programs ? info.programs.length : -1,
    };

    // --- 分辨率扫描：用于外推目标分辨率成本 ---
    const resRows = [];
    for (const [w, h] of [[640, 360], [960, 540], [1280, 720], [1920, 1080]]) {
      const sz = MV.setSize(w, h, 1);
      await new Promise(r => setTimeout(r, 220));
      if (sz.bufW !== w || sz.bufH !== h) { resRows.push({ res: `${w}x${h}`, err: `buffer=${sz.bufW}x${sz.bufH}` }); continue; }
      const r1 = measure(`${w}x${h}`, 4);
      resRows.push({ res: `${w}x${h}`, buf: `${sz.bufW}x${sz.bufH}`, med: r1.med, min: r1.min, max: r1.max });
    }

    const totalFrames = Math.ceil(MV.track.dur * FPS);
    MV.setSize(window.innerWidth, window.innerHeight, Math.min(2, window.devicePixelRatio || 1));
    return { rows, stats, resRows, dur: MV.track.dur, totalFrames };
  }, { T, FPS });

  if (bench.fatal) return '[FATAL] ' + bench.fatal;

  out.push(`=== 组件隔离（1280x720, dpr=1, 中位 ms/帧, T=${T}s）===`);
  const base = bench.rows[0].med;
  for (const r of bench.rows) {
    const save = base - r.med;
    out.push(`  ${r.label.padEnd(30)} med=${String(r.med).padStart(7)} ms  (min ${r.min} max ${r.max})  ${r === bench.rows[0] ? '' : '省 ' + save.toFixed(1) + 'ms'}`);
  }
  const s = bench.stats;
  out.push(`=== renderer.info ===  drawCalls=${s.calls} tris=${s.tris} lines=${s.lines} points=${s.points} geometries=${s.geo} textures=${s.tex} programs=${s.programs}`);

  out.push('=== 分辨率扫描 → 全片导出 ETA ===');
  out.push(`  时长 ${bench.dur.toFixed(2)}s @${FPS}fps = ${bench.totalFrames} 帧`);
  for (const r of bench.resRows) {
    if (r.err) { out.push(`  ${r.res.padEnd(10)} [ERR] ${r.err}`); continue; }
    const fps = 1000 / Math.max(r.med, 0.001);
    const etaMin = bench.totalFrames * r.med / 60000;
    out.push(`  ${r.res.padEnd(10)} buffer ${String(r.buf).padEnd(10)} med=${String(r.med).padStart(6)} ms  → ${fps.toFixed(1).padStart(5)} fps  全片约 ${etaMin.toFixed(1)} 分钟`);
  }
  out.push('');
  out.push('[NOTE] 以上是纯渲染时间。逐帧导出还要加 toBlob(PNG编码) + POST 落盘，实测约再乘 1.5~2.5。');
  out.push('[NOTE] 若 640x360 也慢 → 是逻辑/overdraw 问题，不是像素问题；若只有高分辨率慢得离谱 → 先怀疑 buffer 尺寸没设对。');
  return out.join('\n');
}
