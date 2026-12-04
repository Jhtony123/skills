---
name: gaussian-splatting
description: Blender 原生高斯泼溅（3D Gaussian Splatting）产品拍摄单元。从绕拍视频/多视角照片重建原生 GAUSSIAN_SPLAT，在 Blender 5.3 中影棚布光、特效运镜、渲染交付。含四套可编辑灯位（softbox/halo/orbit/scan）、24 秒六镜开场时间线、radiance 混合材质重打光、开关灯 A/B 验收与显存预算。触发词：高斯泼溅、高斯溅射、Gaussian Splatting、3DGS、splat、点云产品视频、绕拍重建、产品开场镜头。
when_to_use: 用户提到高斯泼溅/3DGS/splat，或要用实拍绕拍素材重建产品并做影棚级产品视频/开场运镜时。
---

# 高斯泼溅产品拍摄（Blender 5.3 原生 GAUSSIAN_SPLAT）

来源：B站 up 主「小天fotos」《数字摄影棚｜3D 高斯产品拍摄指南》
（公开飞书文档 https://jis9vinf2br.feishu.cn/docx/WbIrdZZMMoqa7vxSOWKcNmENnCc ，无需登录）。
本单元提炼其方法论；`assets/` 内置其 CC0 1.0 影棚脚本（product-studio-lighting-v1）。

## 版本门禁（先查再干）

- **必须 Blender 5.3**：原生 `POINTCLOUD` + `data.type == "GAUSSIAN_SPLAT"` 读取与着色仅 5.3 支持；
  `assets/studio_shots.py` 开头硬校验 `bpy.app.version[:2] == (5,3)`，低版本直接 raise。
- 本机已装 `D:\Blender\blender-5.3.0-windows-x64\blender.exe`（5.3.0，2026-12-02 无头验证通过：
  pointcloud `type` 枚举含 `GAUSSIAN_SPLAT`，Cycles 可用；4.5.14 已卸载）。直接用该路径，不要改脚本绕过版本检查。
- Bash 调 Blender 遵守伞形铁律：**用 `-P` 不用 `--python`**（sidecar 会误改写 `--python` token）。
  官方文档示例里的 `--python studio_shots.py` 在本机要换成 `-P <绝对路径>/studio_shots.py`，
  `--python-exit-code 37` 可保留。

## 全流水线（五阶段）

```
① 看素材 → ② 训练高斯 → ③ 进建筑/影棚 → ④ 布光运镜渲染 → ⑤ 只凭产物验收
```

### ① 先看清要展示什么（选片三问）

| 打开的画面 | 要写下的观察 | 由此做的选择 |
|---|---|---|
| 原片接触表 + 1:1 裁切 | 哪面能认出产品？哪两处真实特征最重要？哪些角度失焦/过曝/缺失？ | 选实际帧名作正面（hero），标记关键区域和可支持的拍摄距离 |
| 主体蒙版叠图 | 黑面/透明边/孔洞/细件有没有被吃掉？底座是产品还是道具？ | 逐角度确认归属，修正抠边漏件后连查数帧 |
| 实拍机位分布 | 相机在走还是物体在转？可靠的正/侧/俯仰角域在哪？ | 静物绕拍借固定环境配准；转台用随物体转动的特征；近景只进已验证角域 |

### ② 训练能经得住近看的高斯

- **色彩基准 = 交付画面**：按声明的色彩空间/视频范围直接解码抽帧，保留曝光、白平衡、饱和度、对比度；
  跳过 LUT / Log 反变换 / 自动增强（仅明确标注待还原的 Log 原片才单独还原一次）。
  训练前选 3 个不同角度，抽帧 vs 原文件同帧并排放大核对主色与亮部纹理。
- 按相邻角度筛清晰帧；相机配准保留过渡帧，外观训练优先用主体合焦的原像素。
- **留出集**：同批分出跨方向留出照片并记名单——可参与估计相机位姿，但排除出外观训练。
- 工具链：固定版本 Brush v0.3.0 + COLMAP/PyCOLMAP。逐视图核对重投影、朝向、重建点是否落在产品上；
  低纹理静物用稳定环境/局部特征补配准。畸变镜头用同一映射去畸变 RGB 与蒙版；
  裁外圈记录裁切起点并更新主点，只裁不缩保留像素焦距。
- 上游 workflow 命令形态（需另下 product-splat-studio-v2.zip，见 references/source-and-packs.md）：
  `frames → masks → poses --hero → train → score`。
- **检查点选择**：同一留出集比较 ≥2 个检查点，看蒙版内指标 + 每方向表现 + 原像素关键细节 + 轮廓。
  点数增加但细线/纹理/透明边变差 → 保留更好的检查点。选中模型设为 `product.ply`。

### ③ 导入 Blender 与场景

- 原生 PLY 以 POINTCLOUD 导入，核对 `GAUSSIAN_SPLAT` 类型；用采集相机估计上下/正面/视角锥，
  按支撑面摆展台。**原始点云坐标轴各不相同，先看图再校正**。保留原 PLY 和可编辑工程。
- 完整开场可用附件的可替换公共领域「水庭展亭」（石拱/黄铜/水池/天光缝），四段镜头：
  外部建立 → 接近并跨门（真实视差）→ 室内揭示（视线沿线条和光转向展台）→ 收束停留（末段留可剪辑的稳定画面）。
- 只做影棚产品镜头 → 直接用本单元 `assets/` 四套灯位（下一节）。

### ④ 重打光核心：radiance 混合材质

高斯颜色记录了拍摄时的部分光照与视角变化。材质节点结构（`studio_shots.py::cloud_material`）：

```
Attribute("radiance") ── Color ─┬→ Emission（捕获外观）──┐
                                └→ Diffuse BSDF(rough≈.45)─┤ Mix Shader(fac=重打光量) → Output
```

- **Mix fac 从 0.25–0.45 起审片**；逆光镜头可先压低捕获外观贡献再渐升，同时物理主光渐入（halo 内置此动画）。
- 灯光效果受采集高光、球谐外观和近似法线影响；黑色/金属/透明件分别检视亮边、形体、原色。
- **A/B 灯检铁律**：完全相同相机、采样、曝光、显示变换下渲两次，只切换产品灯；
  用主体遮罩比较物体内部同像素。亮度只在墙/地面变化 → 回材质和灯位修，不算照到产品。

### ⑤ 四套可编辑灯位（assets/studio_shots.py）

| shot | 布光与运动 | 用途 |
|---|---|---|
| `softbox` | 45° 大面积暖白主光 + 弱填充 + 窄轮廓条灯，暖白弧形背景；斜前方滑轨推到正面减速 | 颜色/印刷/材质/外轮廓的干净解说镜头 |
| `halo` | 双背侧灯先描轮廓 + 背景光环；相机低位滑升，正面光与捕获外观渐入 | 开场先见形状再揭示产品 |
| `orbit` | 青/琥珀双侧轮廓 + 中性面光；可信前侧角域环拍，后半段 dolly-zoom（后移+加焦距，主体大小稳定背景透视变化） | 厚度/切边/弧面；严守品牌色时换冷暖白光 |
| `scan` | 窄条面光斜扫产品 + 背景同步窄光投射；相机斜滑，焦点由前排细节交还识别面 | 局部纹理/按键阵列/边沿亮面 |

关键 CLI 参数（完整表见 `references/lighting-and-camera.md`）：
`--front-deg` 正面方位（原工程 -Y 为 0°，向 +X 为正）｜`--max-arc` 每侧摆幅（初次 12–22°）｜
`--max-elevation` 高机位上限｜`--detail-height` 细节相对高度 0–1｜`--contact-offset` 展台接触微调。

### 渲染三步（proof → 修 → 整段）

```powershell
# 1) 建场（新 .blend，四选二起步；BLENDER_EXE 必须是 5.3）
& $BLENDER_EXE -b --disable-autoexec $SOURCE_BLEND --python-exit-code 37 `
  -P <skill>/assets/studio_shots.py -- --output review/studio.blend `
  --shot halo --shot scan --size 960x540 --duration 2 --max-arc 20 --max-elevation 16 --samples 24 --threads 2

# 2) 三帧小样 + 开关灯对照（start/mid/end + light-on/off）
& $BLENDER_EXE -b --disable-autoexec review/studio.blend --python-exit-code 37 `
  -P <skill>/assets/render_studio.py -- --out review/proof --shot halo scan --proof --light-check --percent 100 --samples 16 --threads 2

# 3) 看图修正后整段渲染 → ffmpeg 编码 → 全段解码校验
& $BLENDER_EXE -b --disable-autoexec review/studio.blend --python-exit-code 37 `
  -P <skill>/assets/render_studio.py -- --out review/frames --shot halo scan --threads 2
ffmpeg -v error -nostdin -framerate 24 -start_number 1 -i review/frames/halo/f%04d.png `
  -c:v libx264 -threads 2 -crf 17 -pix_fmt yuv420p -vf scale=out_color_matrix=bt709 `
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart review/halo.mp4
ffmpeg -v error -nostdin -threads 2 -xerror -i review/halo.mp4 -f null -
```

- 首轮轻量复作：两种效果 × 2 秒 × 960×540 × 24fps（48 帧，ffprobe 核对）。预览通过再上 1080p。
- **共享电脑纪律**：每次只渲一条，CPU 线程 2；工作站 24–40 样本 + 自适应采样；
  显存不足 → 降预览尺寸、暂停其他 GPU 工作、`--no-persistent` 关持久缓存。
- 至少做一处**看得见的素材相关修正**（压角域/减窄灯功率/彩光换冷白/调 focus 高度），复看问题帧后再渲全段。

## 24 秒六镜开场（进阶，需 light-gallery-v1.zip）

先对照原片选**两个可辨认细节**（识别面 + 次要细节），归一化坐标：宽=1、中心 x=0、底=0 顶=1。
第一镜与第五镜起幅若第一眼落到同一块标识 → 回原片换观察位置（不同高度/表面/深度）。

| 时间 | 相机 × 灯 | 回放判据 |
|---|---|---|
| 0–2s 扫光揭面 | 侧前小弧线推进，窄条实灯斜扫细节后衰减，中性柔光托轮廓 | 首帧认出主体；最亮刻仍分辨浅色纹路 |
| 2–7s 室外穿门 | 贴水面推向门洞，拱灯在镜头抵达前亮起接力 | 静音也能顺光找到产品；门框前后层视差 |
| 7–10.67s 弧升揭形 | 低机位绕升，先亮背弧灯/轮廓光，到位后接正面大柔光 | 先轮廓后正面；弧灯与主体轮廓留间隔 |
| 10.67–15s 掠镜冷暖交接 | 近景构件带暖亮边横掠，越过后环拍+后移+加焦距，暖退冷进 | 逐帧找遮挡进/盖/出；主体大小稳定背景透视变 |
| 15–19s 拉焦 | 起幅容纳前景+次要细节，焦平面移到识别面，竖向光带同步抵达 | 起幅与第一镜读到两种不同结构 |
| 19–24s 百叶移影收尾 | 中性大柔光 + 硬光穿实体遮光片在后墙移动斜影，缓推停稳 | 开关窗光墙面明显移影、主体正色稳定；末尾留 ~1s 接解说 |

六镜 = 24fps × 576 帧；复作 960×540，母版 1920×1080。每次光线变化都要与一次相机移动/对焦/视线转移相遇。

## 诊断决策树（模糊与斑纹归因）

同机位同尺寸做四张图：实拍原帧 / 训练器原生渲染 / Blender 捕获色直出 / 正式灯光图。

1. **实拍已软**：沿运动方向拖长细边=曝光内运动；不同深度清晰度持续不同=景深。选真实合焦相邻角度补训；都看不到的文字写补拍清单。
2. **实拍清楚、训练输出软**：对齐裁切/主点/焦距在原像素比细边；测清晰局部采样权重、允许/暂停增点；点数↑而高频↓则回退检查点。可试成像模糊模拟训练器（BAGS/Deblurring 3DGS）。
3. **训练前超分对照**：保留原像素基线，普通插值 vs 学习型超分各一组；按倍率同步更新宽高/焦距/主点；同位姿同初始化同步数同留出图。新出现的纹理必须有实拍佐证。
4. **捕获色干净、打灯出斑纹**：固定近景分别渲捕获直出/正式混合/降漫反射占比/纯灰材质，换种子提采样。斑纹固定且灰材质也有 → 降产品漫反射占比，逐镜恢复亮度，保留环境灯光运动。
5. **展示超分（SwinIR-S 2×）**：先在清晰源图上降采样回放验真值；CUDA 按块推理重叠拼接默认 8GiB 限额；静帧可接受的强度可能令运动闪烁 → 小混合量或该段回普通放大。训练质量始终用原始照片验收。

## 交付验收（只凭产物）

- 交付：原生模型 + 可重开打包工程 + 正常解码连续视频 + 视觉报告（≥3 次打开了什么图/看见什么/改了什么/复看是否通过）。
- 列出：留出机位、相机可用范围、原生与增强分辨率、最近可靠景别、仍缺失的真实细节；判断不了的直说。
- 干净目录重开工程核验：真高斯（非 mesh 冒充）、相机与焦点轨迹可编辑、灯在主体上生效、起止帧/帧率/画幅/全片解码/首中末构图。
- 影棚短片交付另含：两条短片 + 各自三帧 + 至少一组同机位同曝光开关灯对照 + 写明识别面/灯位/修过的一个参数。

## 文件路由

- `references/lighting-and-camera.md` — CLI 参数全表、脚本内部机制（fit_capture/camera keys）、逐帧验收细则
- `references/source-and-packs.md` — 原文档链接、三个附件包说明与 SHA-256、上游工具许可
- `assets/studio_shots.py` · `assets/render_studio.py` · `assets/Studio-Lighting-Guide.md` — CC0 原版脚本与指南（未改动）