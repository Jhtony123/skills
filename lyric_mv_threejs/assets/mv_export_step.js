async page => {
  // 分块离线导出：每次调用推进 CHUNK 帧，状态保存在 window.__exp（页面不重载即连续）
  // 顺序步进（非逐帧 seek）→ fx 状态连续演化，画质最好且完全确定
  const CFG = { fps: 30, w: 1920, h: 1080, chunk: 400 };
  return await page.evaluate(async (CFG) => {
    const MV = window.__mv;
    const cv = document.getElementById('stage');
    const dt = 1 / CFG.fps;

    if (!window.__exp) {
      MV.pause();
      MV.setSize(CFG.w, CFG.h, 1);
      await new Promise(r => setTimeout(r, 350));
      await fetch('/frame-reset', { method: 'POST' });
      MV.hardReset();                       // fx/arc/particles 全部回到干净状态
      window.__exp = {
        i: 0, total: Math.ceil(MV.track.dur * CFG.fps),
        ms: 0, bytes: 0, ok: 0, t0: performance.now(),
        cfg: CFG, buf: `${cv.width}x${cv.height}`,
      };
    }
    const E = window.__exp;
    const end = Math.min(E.total, E.i + CFG.chunk);
    const seg0 = performance.now();
    const samples = [];

    for (; E.i < end; E.i++) {
      const t = E.i * dt;
      const a = performance.now();
      MV.renderAt(t, E.i === 0 ? 0 : dt);
      const blob = await new Promise(r => cv.toBlob(r, 'image/png'));
      const res = await fetch('/save-frame?i=' + E.i, {
        method: 'POST', headers: { 'Content-Type': 'image/png' }, body: blob,
      });
      const j = await res.json();
      const ms = performance.now() - a;
      E.ms += ms; E.bytes += blob.size; if (j.ok) E.ok++;
      if (E.i < 8 || E.i % 50 === 0) samples.push(`#${E.i}:${ms.toFixed(0)}ms`);
      if (E.i % 200 === 0) await new Promise(r => setTimeout(r, 0));   // 让出事件循环
      // ↑ 频率 40 → 200。后台标签页里 setTimeout 会被 Chrome 钳到 ≥1000ms，
      //   调用越密、被节流拖的总时长越大（实测第2块 661 帧跑了 900s+，
      //   1361ms/帧 vs 第1块 157ms/帧，慢 8.7 倍）。每帧的 toBlob/fetch 本身
      //   已经让出过事件循环，这个定时器不需要那么密。
    }

    const segMs = performance.now() - seg0;
    const remain = E.total - E.i;
    const perFrame = E.ms / Math.max(1, E.i);
    return JSON.stringify({
      buffer: E.buf, target: `${CFG.w}x${CFG.h}@${CFG.fps}fps`,
      framesDone: E.i, total: E.total, saved: E.ok,
      pct: +(E.i / E.total * 100).toFixed(1),
      segSec: +(segMs / 1000).toFixed(1),
      msPerFrame: +perFrame.toFixed(1),
      MBsoFar: +(E.bytes / 1048576).toFixed(1),
      etaMin: +(remain * perFrame / 60000).toFixed(1),
      totalETAmin: +((E.total - E.i) * perFrame / 60000).toFixed(1),
      samples: samples.slice(0, 12).join(' '),
      finished: E.i >= E.total,
    });
  }, CFG);
}
