# -*- coding: utf-8 -*-
"""换装卡点视频 UI 逐帧序列模板（四轮迭代验证版）。
用法：复制到会话 scripts/ 后改 CONFIG 区；依赖 output/images/items/l{look}_{idx}.png 单品产品卡
（flat-lay 2x3 按格裁切 + levels 归一，见 references/pipeline.md ④）。
产出：output/images/ui/look{n}.png 静态设计 + output/images/ui/seq/ui_%04d.png 逐帧序列。
合成：ffmpeg ... -framerate 30 -i output/images/ui/seq/ui_%04d.png ... overlay（见 pipeline.md ⑥）。
"""
from PIL import Image, ImageDraw, ImageFont
import os, math

# ===== CONFIG（按项目改这里）=====
TITLE_CN = "低能量穿搭"          # 主标题（超粗左对齐）
TITLE_EN = "LOW-ENERGY"          # 英文副标题
N_LOOKS = 5                      # 造型套数
CUT_FRAMES = [134, 196, 259, 321]  # 切点帧号 = round(原片实测切点秒 * 30)
TOTAL_FRAMES = 396               # 总帧数 = 时长秒 * 30
FPS = 30
# 每套 6 件单品的竖排 SKU（占位编号，可换真实款号）
SKUS = [["106600","101350","109567","105801","100840","102214"],
        ["108812","101101","107733","103908","105566","106600"],
        ["109921","101101","100840","103908","110277","104455"],
        ["108034","107290","103911","105078","106112","104455"],
        ["109730","109731","105802","110415","106390","108867"]]
# 电池档位：格数+颜色（能量递减叙事；无此叙事可删电池段）
LEVELS = [(5,(76,175,80)),(4,(139,195,74)),(3,(255,193,7)),(2,(255,152,0)),(1,(244,67,54))]
ITEMS_DIR = "output/images/items"
OUT_DIR = "output/images/ui"
# ===== 设计常量（对照原片截图，勿轻改）=====
W, H = 1080, 1920
F = "C:/Windows/Fonts/msyh.ttc"; FB = "C:/Windows/Fonts/msyhbd.ttc"
BLACK = (17,17,17); GRAY = (150,150,150)
PX, PY, PW2, PH2 = 100, 430, 430, 1084   # 面板列区域（参与旋转）
NF = 12; MINSC = 0.35; MINA = 205        # 旋转12帧；最小宽35%/透明度下限80%（低于会被判消失）

def font(sz, b=False): return ImageFont.truetype(FB if b else F, sz)

def vtext(txt, sz=15, fill=GRAY):
    f = font(sz)
    im = Image.new("RGBA", (sz+6, (sz+3)*len(txt)), (0,0,0,0))
    d = ImageDraw.Draw(im)
    for i, ch in enumerate(txt):
        d.text(((sz+6)//2, i*(sz+3)+(sz+3)//2), ch, font=f, fill=fill, anchor="mm")
    return im

def make_panel(look, pnum, items, h):
    PW = 430
    im = Image.new("RGBA", (PW, h), (255,255,255,255))
    d = ImageDraw.Draw(im)
    d.rectangle([0,0,PW-1,h-1], outline=BLACK, width=2)   # 直角细黑框，无圆角无阴影
    d.text((18,14), str(pnum), font=font(34), fill=BLACK)  # 裸数字序号
    if pnum == 3:
        d.ellipse([PW-46,12,PW-14,44], outline=BLACK, width=2)
        d.text((PW-30,28), "i", font=font(22,True), fill=BLACK, anchor="mm")
    top = 58; ih = min(h-top-46, (PW-3*22)//2); iw = (PW-3*22)//2
    for k, it in enumerate(items):
        x = 22 + k*(iw+22)
        cell = Image.open(f"{ITEMS_DIR}/l{look}_{it}.png").convert("RGB")
        cell.thumbnail((iw-26, ih-8), Image.LANCZOS)
        im.paste(cell, (x+(iw-cell.width)//2, top+(ih-cell.height)//2))
        vt = vtext(SKUS[look-1][it], 15)
        im.paste(vt, (x+iw-14, top+(ih-vt.height)//2), vt)
        d.text((x+iw//2-8, top+ih+16), "1x", font=font(24), fill=BLACK, anchor="mm")
    return im

def make_look_ui(look):
    im = Image.new("RGBA", (W, H), (0,0,0,0)); d = ImageDraw.Draw(im)
    tx = 100
    d.ellipse([tx+18,86,tx+34,102], fill=BLACK)   # 首字上双黑圆点
    d.ellipse([tx+52,86,tx+68,102], fill=BLACK)
    d.text((tx,118), TITLE_CN, font=font(118,True), fill=BLACK)
    d.text((tx+4,258), TITLE_EN, font=font(40,True), fill=BLACK)
    bars, color = LEVELS[look-1]
    bx, by, bw, bh = W-190, 120, 120, 52
    d.rectangle([bx,by,bx+bw,by+bh], outline=BLACK, width=3)
    d.rectangle([bx+bw+4,by+15,bx+bw+12,by+37], fill=BLACK)
    segw = (bw-12-4*4)/5
    for k in range(bars):
        x0 = bx+6+k*(segw+4)
        d.rectangle([x0,by+6,x0+segw,by+bh-6], fill=color)
    d.text((bx+bw/2, by+bh+24), f"{bars*20}%", font=font(24,True), fill=color, anchor="mm")
    y = PY
    for pi, (h, pair) in enumerate(zip([210,330,500], [(0,1),(2,3),(4,5)]), 1):
        p = make_panel(look, pi, pair, h)
        im.paste(p, (PX, y), p); y += h + 14
    return im

def main():
    os.makedirs(f"{OUT_DIR}/seq", exist_ok=True)
    looks = {}
    for lk in range(1, N_LOOKS+1):
        looks[lk] = make_look_ui(lk)
        looks[lk].save(f"{OUT_DIR}/look{lk}.png")
    print(f"[OK] {N_LOOKS} look UI designs")
    # 面板区旋转帧（标题/电池不旋转）
    flips = {}
    for ci, c in enumerate(CUT_FRAMES):
        ro = looks[ci+1].crop((PX,PY,PX+PW2,PY+PH2))
        rn = looks[ci+2].crop((PX,PY,PX+PW2,PY+PH2))
        frames = []
        for f in range(NF):
            ph = f/(NF-1)
            sc = max(MINSC, abs(math.cos(math.pi*ph)))
            src = ro if ph < 0.5 else rn
            w = max(2, int(PW2*sc))
            rs = src.resize((w, PH2), Image.LANCZOS)
            a = max(MINA, int(255*min(1.0, sc*1.8)))
            rs.putalpha(rs.getchannel("A").point(lambda v: v*a//255))
            im = Image.new("RGBA", (PW2, PH2), (0,0,0,0))
            im.paste(rs, ((PW2-w)//2, 0), rs)
            frames.append(im)
        flips[ci] = frames
    def seg_look(n):
        lk = 1
        for c in CUT_FRAMES:
            if n >= c: lk += 1
        return lk
    for n in range(TOTAL_FRAMES):
        im = looks[seg_look(n)].copy()
        for ci, c in enumerate(CUT_FRAMES):
            if c-6 <= n <= c+5:
                base_lk = ci+1 if n < c else ci+2   # 标题/电池在切点帧整帧切换
                im = looks[base_lk].copy()
                fr = flips[ci][n-(c-6)]
                im.paste(fr, (PX, PY), fr)
                break
        im.save(f"{OUT_DIR}/seq/ui_{n:04d}.png")
    print(f"[OK] {TOTAL_FRAMES}-frame UI sequence")

if __name__ == "__main__":
    main()