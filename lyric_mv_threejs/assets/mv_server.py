"""Static + save/export server for a three.js lyric MV preview.

  python scripts/mv_server.py [port] [root]
  # 或 $env:MV_ROOT = "output/files/mv"; python scripts/mv_server.py 8123

Serves the MV project directory at http://127.0.0.1:<port>/

Endpoints
  GET  /                     预览页（index.html）
  GET  /health               存活探测 → {ok, root}
  GET  /export-info          frames 计数 / 最近一次合成结果
  POST /save-cameras  {json} 写回 data/cameras.json（镜头单独修改后热保存，旧文件留 .bak）
  POST /save-frame?i=N       离线导出：接收第 N 帧 PNG（binary body）→ frames/frame_NNNNN.png
  POST /frame-reset          清空 frames/ 并重置计数（开始一次新导出）
  POST /mux  {fps,name}      ffmpeg 合成 frames/ + audio → export/<name>.mp4

设计要点
  - ThreadingHTTPServer：逐帧导出是高频并发 POST，单线程会排队拖慢
  - no-store：改了 cameras.json 后刷新必须拿到新文件，不能被缓存
  - /save-frame 不打日志：5000 帧会刷屏
  - /save-cameras 先校验再写、且留 .bak：坏 JSON 会让整个预览起不来
"""
import json, os, re, shutil, subprocess, sys, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8123
# root: argv[2] 或 MV_ROOT 环境变量；缺省 = 会话工作区 output/files/mv
_root = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("MV_ROOT")
BASE = os.path.abspath(_root or os.path.join("output", "files", "mv"))
FRAMES = os.path.join(BASE, "frames")
EXPORT = os.path.join(BASE, "export")
# 音轨：自动找 audio/ 下第一个 mp3/wav（也可用 MV_AUDIO 环境变量指定）
AUDIO = os.environ.get("MV_AUDIO")
STATE = {"frames": 0, "last_mux": None}


def _find_audio():
    if AUDIO:
        return AUDIO if os.path.isabs(AUDIO) else os.path.join(BASE, AUDIO)
    d = os.path.join(BASE, "audio")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.lower().endswith((".mp3", ".wav", ".m4a")):
                return os.path.join(d, f)
    return None


def _json_reply(handler, code, obj):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    handler.send_response(code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=BASE, **kw)

    def log_message(self, fmt, *args):
        msg = fmt % args
        if "/save-frame" in msg:      # 逐帧导出时不刷屏
            return
        sys.stderr.write("[srv] " + msg + "\n")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    # ---------------- GET ----------------
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/health":
            return _json_reply(self, 200, {"ok": True, "root": BASE, "audio": _find_audio()})
        if p == "/export-info":
            n = len([f for f in os.listdir(FRAMES) if f.endswith(".png")]) if os.path.isdir(FRAMES) else 0
            return _json_reply(self, 200, {"frames": n, "last_mux": STATE["last_mux"]})
        return super().do_GET()

    # ---------------- POST ----------------
    def do_POST(self):
        p = self.path.split("?")[0]
        q = self.path.split("?")[1] if "?" in self.path else ""
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n else b""

        if p == "/save-cameras":
            return self._save_cameras(raw)
        if p == "/frame-reset":
            os.makedirs(FRAMES, exist_ok=True)
            for f in os.listdir(FRAMES):
                if f.endswith(".png"):
                    os.remove(os.path.join(FRAMES, f))
            STATE["frames"] = 0
            return _json_reply(self, 200, {"ok": True, "frames": 0})
        if p == "/save-frame":
            return self._save_frame(q, raw)
        if p == "/mux":
            return self._mux(raw)
        self.send_error(404, "unknown endpoint")

    # ---- 镜头热保存（校验后写入，留 .bak）----
    def _save_cameras(self, raw):
        target = os.path.join(BASE, "data", "cameras.json")
        try:
            obj = json.loads(raw.decode("utf-8"))
            shots = obj.get("shots")
            if not isinstance(shots, list) or not shots:
                raise ValueError("shots[] missing or empty")
            for s in shots:
                if not isinstance(s.get("idx"), int) or "pos" not in s or "look" not in s:
                    raise ValueError(f"shot {s.get('id')} 缺 idx/pos/look")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if os.path.exists(target):
                shutil.copy2(target, target + ".bak")
            with open(target, "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=1)
            return _json_reply(self, 200, {"ok": True, "shots": len(shots), "path": "data/cameras.json"})
        except Exception as e:
            return _json_reply(self, 400, {"ok": False, "error": f"{type(e).__name__}: {e}"})

    # ---- 逐帧 PNG ----
    def _save_frame(self, q, raw):
        idx = None
        for kv in q.split("&"):
            if kv.startswith("i="):
                try:
                    idx = int(kv[2:])
                except ValueError:
                    idx = None
        if idx is None or idx < 0 or idx > 200000:
            return _json_reply(self, 400, {"ok": False, "error": "bad frame index"})
        if not raw:
            return _json_reply(self, 400, {"ok": False, "error": "empty body"})
        os.makedirs(FRAMES, exist_ok=True)
        fp = os.path.join(FRAMES, f"frame_{idx:05d}.png")
        with open(fp, "wb") as f:
            f.write(raw)
        STATE["frames"] = max(STATE["frames"], idx + 1)
        return _json_reply(self, 200, {"ok": True, "i": idx, "bytes": len(raw)})

    # ---- ffmpeg 合成 ----
    def _mux(self, raw):
        try:
            cfg = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            cfg = {}
        fps = int(cfg.get("fps", 30))
        name = str(cfg.get("name") or f"MV_{time.strftime('%Y%m%d-%H%M%S')}")
        name = re.sub(r"[^A-Za-z0-9._-]", "_", name)[:80]
        audio_src = _find_audio()
        pattern = os.path.join(FRAMES, "frame_%05d.png")
        os.makedirs(EXPORT, exist_ok=True)
        out = os.path.join(EXPORT, f"{name}.mp4")

        n_frames = len([f for f in os.listdir(FRAMES) if f.endswith(".png")]) if os.path.isdir(FRAMES) else 0
        if n_frames < 2:
            return _json_reply(self, 400, {"ok": False, "error": f"frames 不足（{n_frames}）"})
        if not audio_src or not os.path.isfile(audio_src):
            return _json_reply(self, 400, {"ok": False, "error": "audio/ 下未找到音轨（或设 MV_AUDIO）"})

        # crf 17：发光/暗场多，crf 23 会出色带
        # yuv420p：播放器兼容（不设会出 yuv444，很多设备放不了）
        # +faststart：moov 前置，便于网络播放
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-framerate", str(fps), "-i", pattern,
            "-i", audio_src,
            "-c:v", "libx264", "-preset", "medium", "-crf", "17",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", out,
        ]
        t0 = time.time()
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800,
                               encoding="utf-8", errors="replace")
        except FileNotFoundError:
            return _json_reply(self, 500, {"ok": False, "error": "ffmpeg not found in PATH"})
        except subprocess.TimeoutExpired:
            return _json_reply(self, 500, {"ok": False, "error": "ffmpeg timeout (>1800s)"})
        if r.returncode != 0:
            return _json_reply(self, 500, {"ok": False, "error": (r.stderr or "")[-1200:]})
        size = os.path.getsize(out)
        STATE["last_mux"] = {"path": out, "mb": round(size / 1048576, 2), "frames": n_frames,
                            "fps": fps, "seconds": round(time.time() - t0, 1),
                            "video_seconds": round(n_frames / fps, 3)}
        return _json_reply(self, 200, {"ok": True, **STATE["last_mux"]})


if __name__ == "__main__":
    if not os.path.isdir(BASE):
        print(f"[ERR] missing {BASE}")
        sys.exit(1)
    os.makedirs(FRAMES, exist_ok=True)
    os.makedirs(EXPORT, exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"[OK] MV preview   http://127.0.0.1:{PORT}/")
    print(f"[OK] root         {BASE}")
    print(f"[OK] audio        {_find_audio() or '(未找到，设 MV_AUDIO)'}")
    print(f"[OK] endpoints    POST /save-cameras | /save-frame?i=N | /frame-reset | /mux   GET /export-info | /health")
    sys.stderr.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("[OK] stopped")
