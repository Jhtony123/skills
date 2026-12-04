# 影棚布光与特效运镜

使用自己的 Blender 5.3 高斯工程。工程应有一个已经校正朝向和底面的原生 GAUSSIAN_SPLAT 产品。先看原片和留出视角，确定识别面、可靠的环拍角域以及能被看清的特征。压住灯光高光之前，判断需要给观众看色彩、轮廓、材质起伏还是一颗具体按键。

## 四套可编辑的灯位和运镜

| 参数 | 布光与运动 | 镜头用途 |
|---|---|---|
| softbox | 45° 大面积主光、柔弱填充、窄轮廓条灯，暖白弧形背景。由斜前方沿滑轨推到正面，最后减速。 | 能看清颜色、印刷、材质和外轮廓的干净产品镜头。 |
| halo | 两盏背侧灯先交代轮廓，配合背景光环。虚拟相机从低位滑升，正面光和可见产品颜色渐入，最后留出清楚正面。 | 开场先见形状、再揭示产品。 |
| orbit | 青色与暖琥珀色轮廓分列两侧，面部由中性光照亮，背景带有实际纵向层次。相机围绕已验证的前侧角域运动。后半段相机同步后移、焦距增加，主角大小近似保持，背景透视随之变化。 | 展示厚度、切边、弧面和轮廓变化。对严格色彩可把两侧灯换成不同冷暖程度的白色。 |
| scan | 具方向性的窄条面光扫过产品，背景有同步的窄光投射。相机从细节附近斜向滑动，独立焦点由前排细节转向识别面。 | 展示局部纹理、按键阵列、边沿亮面。 |

高斯颜色记录了拍摄时的部分光照与视角变化。保持捕获外观，再逐步混入漫反射响应。可先从 0.25–0.45 的混合量审片。逆光镜头可以降低初始的捕获外观贡献再把它提升，同时让物理主光渐入。保持品牌色和字样，用同相机、同曝光开关灯确认光真的照到主体。窄条扫过标志或浅色区域时优先控制功率与曝光。

## 从自己的工程开始

1. 把脚本解包到该项目的可写工作目录。选择原生高斯工程和木质、金属或浅淡背景所需的镜头。默认选中输入的活动场景里唯一的高斯产品。多产品时用 --product 填完整对象名。
2. 预先确认正面和安全角域。角度以原工程的 -Y 为 0°，向 +X 为正。--front-deg 校正正面，--max-arc 限制每侧摆动角度，--max-elevation 限制高机位。初次用 12–22° 的小幅度。
3. 首轮输出开场、中段、终点。确认正在拍有意义的特征、视野内没有缺面和悬浮、主要信息看得清晰。--detail-height 是产品基底到顶部的 0–1 相对高度值。--contact-offset 可以小幅校正展台接触。
4. 针对素材做一次看得见的修正。机位抖动或边缘散点明显时，压缩角域与最近景别，复看问题帧。窄光过曝时减低窄条灯功率，金属上的彩光盖住文字时减弱色灯并补中性白光。检查灯光覆盖和呼吸感后再渲染完整运动。
5. 轻量复作选两种效果，每条 2 秒、960×540、24 fps。每次只渲染一条，Blender 用 2 个 CPU 线程。确认预览后再上 1080p。工作站可先用 24–40 样本与自适应采样；检测到显存不足时降低预览尺寸、暂停额外 GPU 工作，必要时关闭持久缓存。可配置缓存沿用你有权限的可写高速缓存位置，并先确认挂载和空间。

## 命令

BLENDER_EXE 为可用的 Blender 5.3，SOURCE_BLEND 为自己生成的高斯工程。下面站在附件解包后的目录运行，或者给脚本完整路径。示例的效果与数值用在验证流程，最终请按视角证据调节。

    "$BLENDER_EXE" -b --disable-autoexec "$SOURCE_BLEND" --python-exit-code 37 \
      --python studio_shots.py -- --output review/studio.blend --shot halo --shot scan \
      --size 960x540 --duration 2 --max-arc 20 --max-elevation 16 --samples 24 --threads 2

    "$BLENDER_EXE" -b --disable-autoexec review/studio.blend --python-exit-code 37 \
      --python render_studio.py -- --out review/proof --shot halo scan --proof \
      --light-check --percent 100 --samples 16 --threads 2

查看图之后，调整工程的灯光、动画或焦点，或者用新路径重建。随后渲染这两个场景的整段运动。项目会在一个 .blend 里保留所选的独立场景，随时可在场景下拉框切换。

    "$BLENDER_EXE" -b --disable-autoexec review/studio.blend --python-exit-code 37 \
      --python render_studio.py -- --out review/frames --shot halo scan --threads 2

    ffmpeg -v error -nostdin -framerate 24 -start_number 1 -i review/frames/halo/f%04d.png \
      -c:v libx264 -threads 2 -crf 17 -pix_fmt yuv420p -vf scale=out_color_matrix=bt709 \
      -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart \
      review/halo.mp4

    ffmpeg -v error -nostdin -threads 2 -xerror -i review/halo.mp4 -f null -

按所选场景替换编码路径。ffprobe 读取尺寸、帧率和帧数，2 秒短片应为 48 帧。

## 交付

- 交付两种实际短片、一份保留原生高斯和关键帧的可编辑 .blend，以及各自的开场／中段／收束三帧。至少一组同机位、同曝光效果灯开关对照。
- 写下实际识别面、采用的灯位、视觉发现和修过的一个参数。如果已经能看清细节，可以用一次用户可辨认的造型调整验证效果，例如把青色边光换成较温和的冷白，或调整窄光的结束位置，让标识在末帧清楚可读。
- 前景和背景要随相机运动产生视差。逐帧看 0.5 秒的局部，确认移动方向连贯、光圈稳定、材质高光与主运动同步，末段有可用于剪辑的清楚停留点。
- 附件包含 CC0 场景生成及渲染代码。产品数据由任务提供，产品的使用许可沿用其原授权。
