// 冒烟测试：改动 js/ 后【必须】先跑这个，再跑质量门（秒级）
//
// 为什么需要它：node --check 只验语法，抓不到未定义变量 / 解构漏字段 / getter 抛错。
// 本会话连犯两次同类错误：
//   ①修C 里用裸 shot，但 update() 解构没有 shot → ReferenceError: shot is not defined
//   ②makeTexture 返回加了 ink，但 build() 解构仍是 {tex, aspect} → ReferenceError: ink is not defined
// 两次都是 boot() 崩溃、window.__mv 从未赋值，靠"重载页面+读 console"才发现，各浪费一整轮。
//
// 用法：
//   playwright-cli open http://127.0.0.1:<port>/
//   playwright-cli --raw run-code --filename=scripts/mv_smoke.js
async page => {
  // 捕获页面运行期错误（init 崩溃只会出现在 console，不体现在返回值里）
  const errs = [];
  page.on('pageerror', e => errs.push('pageerror: ' + (e && e.message)));
  page.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text()); });

  const R = await page.evaluate(async () => {
    const out = { steps: [] };
    const MV = window.__mv;
    if (!MV) { out.fatal = 'window.__mv 不存在 → boot() 崩溃了（看 console 的 ReferenceError）'; return out; }
    out.steps.push('[OK] window.__mv 已暴露');

    const need = ['renderAt', 'setTime', 'seekDeterministic', 'hardReset', 'setSize',
                  'bufSize', 'setQuality', 'pause', 'play', 'isPlaying', 'time',
                  'track', 'lyrics', 'fxEng', 'arc', 'particles',
                  'renderer', 'scene3d', 'camera', 'composer', 'bloomPass', 'gradePass'];
    const missing = need.filter(k => MV[k] === undefined);
    if (missing.length) { out.fatal = 'window.__mv 缺成员: ' + missing.join(', '); return out; }
    out.steps.push(`[OK] ${need.length}/${need.length} 契约成员齐全`);

    MV.pause();
    const sz = MV.setSize(1280, 720, 1);
    if (sz.bufW !== 1280 || sz.bufH !== 720) {
      out.fatal = `setSize 未生效: 期望 1280x720，实际 ${sz.bufW}x${sz.bufH}`; return out;
    }
    out.steps.push('[OK] setSize 回读校验通过 1280x720');

    // 渲染几个代表性时刻：覆盖不同 arc_mode / fx / 相机距离
    const track = MV.track;
    const D = track.dur;
    const probes = [0, 0.5, D * 0.05, D * 0.13, D * 0.25, D * 0.38,
                    D * 0.5, D * 0.62, D * 0.73, D * 0.85, D * 0.92, D - 0.2];
    MV.hardReset();
    const bad = [];
    for (const t of probes) {
      try {
        MV.renderAt(Math.min(t, D - 0.001), 1 / 30);
      } catch (e) {
        bad.push(`t=${t.toFixed(2)}: ${e && e.message}`);
      }
    }
    if (bad.length) { out.fatal = 'renderAt 抛错 ' + bad.length + '/' + probes.length + ' → ' + bad.join(' | '); return out; }
    out.steps.push(`[OK] renderAt ${probes.length}/${probes.length} 个时刻无抛错`);

    // activeCenter getter 是否可用且数值合理（修A 依赖它）
    MV.renderAt(D * 0.5, 1 / 30);
    const ac = MV.lyrics.activeCenter;
    out.activeCenter = ac ? { x: +ac.x.toFixed(3), y: +ac.y.toFixed(3), z: +ac.z.toFixed(3), n: ac.n } : null;
    if (ac && !(Math.abs(ac.x) < 100 && Math.abs(ac.y) < 100 && Math.abs(ac.z) < 100)) {
      out.fatal = `activeCenter 数值异常（疑似双重除法/NaN）: ${JSON.stringify(ac)}`; return out;
    }
    out.steps.push(ac ? `[OK] lyrics.activeCenter 可用 y=${ac.y.toFixed(3)} n=${ac.n}` : '[WARN] activeCenter 为 null（该时刻无可见词，可能正常）');

    // ink 墨迹边界是否被纹理带上（修D 依赖）
    let nInk = 0, nTot = 0, sample = null;
    for (const [, e] of MV.lyrics.byLine) {
      for (const it of e.items) {
        nTot++;
        if (it.ink && it.ink.u1 > it.ink.u0) { nInk++; if (!sample) sample = it.ink; }
      }
    }
    out.steps.push(`[OK] 墨迹边界 ink: ${nInk}/${nTot} 词有效`);
    if (sample) out.inkSample = { u0: +sample.u0.toFixed(3), u1: +sample.u1.toFixed(3), v0: +sample.v0.toFixed(3), v1: +sample.v1.toFixed(3) };
    if (nInk < nTot * 0.9) { out.fatal = `墨迹扫描失败率过高: 仅 ${nInk}/${nTot} 有效`; return out; }

    // seekDeterministic 是否可用（预览跳转依赖）
    try { MV.seekDeterministic(D * 0.6); out.steps.push('[OK] seekDeterministic 无抛错'); }
    catch (e) { out.fatal = 'seekDeterministic 抛错: ' + (e && e.message); return out; }

    MV.setSize(window.innerWidth, window.innerHeight, Math.min(2, window.devicePixelRatio || 1));
    out.ok = true;
    return out;
  });

  const lines = ['=== 冒烟测试（改 js/ 后必跑）==='];
  if (errs.length) {
    lines.push(`--- [页面错误 ${errs.length} 条] ---`);
    for (const e of errs.slice(0, 8)) lines.push('  ' + e);
  } else {
    lines.push('[OK] 无 pageerror / console error（favicon 404 已在服务端忽略）');
  }
  if (R.fatal) {
    lines.push('');
    lines.push('[FATAL] ' + R.fatal);
    for (const s of (R.steps || [])) lines.push('  ' + s);
    lines.push('');
    lines.push('→ 先修这个再跑质量门。质量门在 init 崩溃时会给出误导性结果。');
    return lines.join('\n');
  }
  for (const s of R.steps) lines.push('  ' + s);
  if (R.activeCenter) lines.push(`  activeCenter = ${JSON.stringify(R.activeCenter)}`);
  if (R.inkSample) lines.push(`  ink 样本(u,v) = ${JSON.stringify(R.inkSample)}`);
  lines.push('');
  lines.push(errs.length
    ? '[FAIL] 运行时正常但页面有错误输出，需人工确认是否无害。'
    : '[PASS] 冒烟通过：init 成功、契约齐全、renderAt/seekDeterministic 无抛错、墨迹与中心可用。可跑质量门。');
  return lines.join('\n');
}
