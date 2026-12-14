# -*- coding: utf-8 -*-
"""White-model v2 — rebuilt strictly from measured shoot_spec.json.

Fixes vs v1: real segment durations (~2s each), STATIC camera everywhere,
walk-in-place loops, measured figure:ball ratios, bottom-cropped giant
balls, 3 mini balls + 3 tiny figures fixed layout, and the three real
transition mechanisms (ball-grow reveal / horizontal wipe / rotate-settle).

Run: blender.exe -b -P whitemodel_scenes_v2.py -- <out_dir>
"""
import math
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.path.join(os.getcwd(), "whitemodel_v2")
os.makedirs(OUT, exist_ok=True)

W, H, FPS = 480, 864, 24


def setup(duration):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    try:
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = W
    sc.render.resolution_y = H
    sc.render.fps = FPS
    sc.frame_start = 1
    sc.frame_end = max(2, int(round(duration * FPS)))
    # AgX (4.2 default) tonemaps pure white to ~222 grey: background then
    # fails the <235 white-mask test and flattens all contrast. Standard
    # keeps the studio white truly white, matching the original footage.
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "FFMPEG"
    sc.render.ffmpeg.format = "MPEG4"
    sc.render.ffmpeg.codec = "H264"
    sc.render.ffmpeg.constant_rate_factor = "MEDIUM"
    world = bpy.data.worlds.new("WhiteWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (1, 1, 1, 1)
    bg.inputs[1].default_value = 1.0
    # modest lighting: over-bright area lights wash the grey ball to >235
    # and it vanishes from the white-background mask (measured area 6.7%
    # vs 46% in the original). Keep the ball clearly mid-grey.
    for nm, en, loc, rot in (("Key", 220, (4, -5, 7), (50, 0, 35)),
                             ("Fill", 80, (-5, -3, 4), (60, 0, -45))):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = en
        ld.size = 8
        lo = bpy.data.objects.new(nm, ld)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot)
        sc.collection.objects.link(lo)
    return sc


def grey(name="Grey", tone=0.62):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (tone, tone, tone, 1)
    b.inputs["Roughness"].default_value = 0.85
    return m


def sphere(name, r, loc, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def cyl(name, r, depth, loc, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = rot
    ob.data.materials.append(mat)
    return ob


def figure(name, h, loc, mat, bat=False):
    """Articulated blockout figure. Returns (root, legL, legR, armL, armR).
    Limbs pivot at hip/shoulder so a walk cycle can be keyed."""
    root = bpy.data.objects.new(name, None)
    root.location = loc
    bpy.context.scene.collection.objects.link(root)
    # box torso + nose marker so body yaw is readable in a grey blockout.
    # wide/shallow box: at yaw 65 deg the projected width shrinks visibly.
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, h * 0.52))
    torso = bpy.context.active_object
    torso.name = name + "_torso"
    torso.scale = (h * 0.36, h * 0.10, h * 0.42)
    torso.data.materials.append(mat)
    head = sphere(name + "_head", h * 0.09, (0, 0, h * 0.91), mat)
    # neck: torso top is 0.73h, head bottom 0.82h — without a neck the
    # contiguous-mask figure measurement stops at the gap and underreads
    neck = cyl(name + "_neck", h * 0.035, h * 0.14, (0, 0, h * 0.78), mat)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -h * 0.11, h * 0.91))
    nose = bpy.context.active_object
    nose.name = name + "_nose"
    nose.scale = (h * 0.04, h * 0.06, h * 0.04)
    nose.data.materials.append(mat)
    limbs = []
    for sx, tag in ((-1, "L"), (1, "R")):
        hip = bpy.data.objects.new(name + "_hip" + tag, None)
        hip.location = (sx * h * 0.06, 0, h * 0.42)
        bpy.context.scene.collection.objects.link(hip)
        leg = cyl(name + "_leg" + tag, h * 0.045, h * 0.42, (0, 0, -h * 0.21), mat)
        leg.parent = hip
        # foot box pointing forward (-Y) so contact + facing read on the ball
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -h * 0.05, -h * 0.42))
        foot = bpy.context.active_object
        foot.name = name + "_foot" + tag
        foot.scale = (h * 0.05, h * 0.11, h * 0.03)
        foot.data.materials.append(mat)
        foot.parent = hip
        sho = bpy.data.objects.new(name + "_sho" + tag, None)
        sho.location = (sx * h * 0.16, 0, h * 0.70)
        bpy.context.scene.collection.objects.link(sho)
        arm = cyl(name + "_arm" + tag, h * 0.035, h * 0.34, (0, 0, -h * 0.17), mat)
        arm.parent = sho
        if bat:
            sho.rotation_euler = (math.radians(-55), 0, sx * math.radians(15))
        limbs.append((hip, sho))
    for ob in (torso, head, nose, neck):
        ob.parent = root
    for hip, sho in limbs:
        hip.parent = root
        sho.parent = root
    return root, limbs


def walk_cycle(root, limbs, frames, period=16, amp=38, phase0=math.pi / 2):
    """In-place walk: legs swing at hips, arms counter-swing, body bobs.
    phase0=pi/2 so frame 1 (and every half period) shows max stride."""
    z0 = root.location.z
    for f in range(1, frames + 1):
        ph = phase0 + 2 * math.pi * (f - 1) / period
        s = math.sin(ph)
        root.location.z = z0 + 0.015 * abs(math.cos(ph))
        root.keyframe_insert("location", frame=f)
        for i, (hip, sho) in enumerate(limbs):
            sign = 1 if i == 0 else -1
            hip.rotation_euler = (math.radians(amp) * s * sign, 0, 0)
            hip.keyframe_insert("rotation_euler", frame=f)
            sho.rotation_euler = (math.radians(-amp * 0.5) * s * sign, 0, 0)
            sho.keyframe_insert("rotation_euler", frame=f)


def static_cam(loc, target, lens=50):
    cd = bpy.data.cameras.new("Cam")
    cd.lens = lens
    co = bpy.data.objects.new("Cam", cd)
    co.location = loc
    bpy.context.scene.collection.objects.link(co)
    tgt = bpy.data.objects.new("Cam_tgt", None)
    tgt.location = target
    bpy.context.scene.collection.objects.link(tgt)
    con = co.constraints.new("TRACK_TO")
    con.target = tgt
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    bpy.context.scene.camera = co
    return co


def spin(ob, frames, turns=0.35, axis="Y"):
    idx = {"X": 0, "Y": 1, "Z": 2}[axis]
    for f, t in ((1, 0.0), (frames, turns)):
        rot = [0.0, 0.0, 0.0]
        rot[idx] = 2 * math.pi * t
        ob.rotation_euler = rot
        ob.keyframe_insert("rotation_euler", frame=f)
    linear(ob)


def linear(*obs):
    for ob in obs:
        if ob.animation_data and ob.animation_data.action:
            for fc in ob.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"


def drift(ob, frames, amp, phase=0.0):
    x0, y0, z0 = ob.location
    for f in (1, frames // 2, frames):
        t = (f - 1) / frames
        ob.location = (x0 + amp * 0.4 * math.sin(2 * math.pi * t + phase),
                       y0, z0 + amp * math.sin(2 * math.pi * t + phase))
        ob.keyframe_insert("location", frame=f)


def render(name):
    bpy.context.scene.render.filepath = os.path.join(OUT, name + ".mp4")
    bpy.ops.render.render(animation=True)
    print("[RENDERED]", name, flush=True)


def floaters(ball_r, mat, dark, frames, fig_h, top_z):
    """Measured layout: top-edge lying figure+ball, left-edge cropped
    ball+lying figure, right-mid small ball+figure. Slow drift/tumble.
    Positions anchored to ball top (top_z) so they stay in frame."""
    obs = []
    specs = ((0.60, 0.3, 1.55, 0.30, True),    # top: lying tiny + ball (clear of head)
             (-1.05, 0.2, 0.55, 0.34, True),   # left edge (cropped by frame)
             (1.02, 0.2, 1.15, 0.24, False))   # right mid: partially cropped at
    # frame edge like the original, but above ball top so it never touches it
    for i, (dx, dy, dz, r, lying) in enumerate(specs):
        z = top_z + dz * ball_r
        mb = sphere(f"Mini{i}", r * ball_r, (dx * ball_r, dy * ball_r, z), mat)
        tiny_root, tiny_limbs = figure(f"Tiny{i}", fig_h * 0.30,
                                       (dx * ball_r, dy * ball_r, z + r * ball_r), dark)
        if lying:
            tiny_root.rotation_euler = (0, math.radians(90), 0)
        drift(mb, frames, 0.05 * ball_r, i * 1.3)
        drift(tiny_root, frames, 0.05 * ball_r, i * 1.3)
        spin(mb, frames, turns=0.25, axis="Z")
        obs += [mb, tiny_root]
    return obs


def giant_scene(name, dur, ratio, ball_frac, ball_w, trans, pose_bat=False, kind="baseball"):
    """Static-camera giant ball scene per measured spec.
    ratio: figure height / ball diameter. ball_frac: silhouette-top height
    from frame bottom. ball_w: ball diameter as fraction of frame width.
    trans: None | 'wipe' | 'rotate'. kind: surface feature style."""
    frames = int(round(dur * FPS))
    setup(dur)
    mat, dark = grey(), grey("GreyDark", 0.45)
    # composition: camera at z=1 looking horizontal; visible height ~0.72*dist
    # ball top arc at (1-ball_frac) of frame height; ball cropped at bottom
    # MEASURED screen geometry (fraction of frame): ball diameter as fraction
    # of frame WIDTH, silhouette-top height from frame BOTTOM.
    # Blender sensor AUTO: 36mm on longer side (height) -> vis_h = 0.72*dist,
    # vis_w = vis_h * W/H. Solve ball radius + center from the two measurements
    # so figure:ball ratios land exactly as measured (old bug: ball spanned
    # 100% of frame width vs 60-75% in the original -> figure looked too small).
    dist = 5.0
    cam_z = 1.0
    tilt = math.radians(8)
    vis_h = 0.72 * dist
    vis_w = vis_h * W / H
    ball_r = ball_w * vis_w / 2
    sil_r = ball_r / math.cos(math.asin(min(0.99, ball_r / dist)))
    top_z_screen = cam_z + vis_h * (ball_frac - 0.5)
    ball_cz = top_z_screen - sil_r
    top_z = ball_cz + ball_r  # surface top point (figure stands here, sunk)
    ball = sphere("GiantBall", ball_r, (0, 0, ball_cz), mat)
    # per-ball-type surface features on the visible TOP/front hemisphere so
    # tilt + spin read in the blockout (a featureless sphere shows neither)
    seam_mat = grey("Seam", 0.35)

    def top_dot(nm, dx, dz, r):
        dy = -math.sqrt(max(0.02, 1 - dx * dx - dz * dz))
        d = sphere(nm, r * ball_r, (dx * ball_r, dy * ball_r, ball_cz + dz * ball_r), seam_mat)
        d.parent = ball
        d.location = (dx * ball_r, dy * ball_r, dz * ball_r)

    if kind in ("baseball", "tennis"):
        # steep seam ring crossing the top face, like the original's S-seam
        bpy.ops.mesh.primitive_torus_add(major_radius=ball_r * 1.002,
                                         minor_radius=ball_r * 0.02,
                                         location=(0, 0, ball_cz),
                                         major_segments=64, minor_segments=8)
        seam = bpy.context.active_object
        seam.name = "BallSeam"
        # ring plane near-horizontal (normal mostly +Z): from the 8-deg
        # elevated camera it reads as an ellipse crossing the TOP face
        seam.rotation_euler = (math.radians(30), 0, math.radians(25))
        seam.data.materials.append(seam_mat)
        seam.parent = ball
        seam.location = (0, 0, 0)
    elif kind == "bowling":
        # three finger holes clustered on the top-front face
        for k, (dx, dz) in enumerate(((0.10, 0.90), (0.28, 0.84), (0.16, 0.78))):
            top_dot(f"Hole{k}", dx, dz, 0.055)
    elif kind == "golf":
        # dimple field across the visible upper hemisphere
        import random
        rnd = random.Random(7)
        for k in range(26):
            dx = rnd.uniform(-0.75, 0.75)
            dz = rnd.uniform(0.35, 0.95)
            if dx * dx + dz * dz < 0.97:
                top_dot(f"Dimple{k}", dx, dz, 0.035)
    # compensate silhouette inflation (r/cos(asin(r/d)) ~1.02) so the
    # ON-SCREEN figure:ball ratio matches the measured target
    fig_h = ratio * 2 * ball_r * 1.04
    # figure stands a touch camera-ward of ball center so feet land on the
    # visible top-front face (not the far silhouette shoulder)
    root, limbs = figure("Figure", fig_h, (-0.10 * ball_r, -0.30 * ball_r,
                                           top_z - 0.05 * ball_r), dark, bat=pose_bat)
    # measured: body/face 3/4 toward screen-left, stride along screen X
    root.rotation_euler = (0, 0, math.radians(-65))
    walk_cycle(root, limbs, frames)
    # spin about vertical Z so the seam keeps crossing the visible top face
    spin(ball, frames, turns=0.30, axis="Z")
    floaters(ball_r, mat, dark, frames, fig_h, top_z)
    # measured: level camera with slight down-tilt (narrow top face visible)
    cam = static_cam((0, -dist, cam_z + dist * math.tan(math.radians(8))), (0, 0, cam_z))
    if trans == "wipe":
        # whole scene group slides in from right over first 6 frames (~0.25s)
        grp = bpy.data.objects.new("SceneGrp", None)
        bpy.context.scene.collection.objects.link(grp)
        for ob in list(bpy.context.scene.objects):
            if ob not in (grp, cam) and ob.parent is None and ob.type in {"MESH", "EMPTY"} \
                    and not ob.name.startswith(("Cam", "Key", "Fill")):
                ob.parent = grp
        for f, x in ((1, 2.6), (7, 0.0)):
            grp.location.x = x
            grp.keyframe_insert("location", frame=f)
        linear(grp)
    elif trans == "rotate":
        grp = bpy.data.objects.new("SceneGrp", None)
        bpy.context.scene.collection.objects.link(grp)
        for ob in list(bpy.context.scene.objects):
            if ob not in (grp, cam) and ob.parent is None and ob.type in {"MESH", "EMPTY"} \
                    and not ob.name.startswith(("Cam", "Key", "Fill")):
                ob.parent = grp
        for f, ang, sc in ((1, 80, 0.85), (5, 35, 0.95), (10, 0, 1.0)):
            grp.rotation_euler = (math.radians(ang * 0.3), math.radians(ang), math.radians(ang * 0.5))
            grp.scale = (sc, sc, sc)
            grp.keyframe_insert("rotation_euler", frame=f)
            grp.keyframe_insert("scale", frame=f)
        linear(grp)
    render(name)


def swing_scene():
    """0-2s: medium shot ~50% frame, windup->swing at 1.0s, figure shrinks
    to small full-body (zoom-out feel), giant defocused ball passes near
    camera at 1.5s then flies left shrinking."""
    dur = 2.0
    frames = int(dur * FPS)
    setup(dur)
    mat, dark = grey(), grey("GreyDark", 0.45)
    dist = 2.4  # visible height ~1.73 -> 1.0m figure ~58% (knee-up crop via framing)
    root, limbs = figure("Batter", 1.0, (0, 0, 0), dark, bat=True)
    bat = cyl("Bat", 0.03, 0.85, (0.22, -0.05, 0.78), mat,
              rot=(math.radians(30), math.radians(15), 0))
    bat.parent = root
    # windup 0-0.9s (bat horizontal behind shoulder), swing at 1.0s
    for f, rx, rz in ((1, 30, -40), (8, 60, -70), (14, 80, -95), (22, 85, -100),
                      (25, 40, 30), (30, 20, 95), (frames, 15, 110)):
        bat.rotation_euler = (math.radians(rx), math.radians(15), math.radians(rz))
        bat.keyframe_insert("rotation_euler", frame=f)
    # figure shrinks 1.12-1.75s gradually after hit (area 50%->12%->7%)
    for f, s in ((1, 1.0), (27, 1.0), (29, 0.80), (31, 0.62), (33, 0.50),
                 (36, 0.42), (40, 0.38), (frames, 0.36)):
        root.scale = (s, s, s)
        root.keyframe_insert("scale", frame=f)
    for f, x in ((1, 0.0), (31, 0.0), (36, 0.35), (frames, 0.4)):
        root.location.x = x
        root.keyframe_insert("location", frame=f)
    # giant ball near lens at 1.5s (f36), flies left & away, still visible at end
    ball = sphere("PassBall", 0.5, (0.9, -1.6, 0.55), mat)
    for f, loc, r in ((36, (1.1, -1.9, 0.35), 0.85), (39, (0.6, -1.3, 0.55), 0.40),
                      (43, (0.0, -0.8, 0.7), 0.18), (frames, (-0.7, -0.3, 0.8), 0.08)):
        ball.location = loc
        ball.scale = (r / 0.5, r / 0.5, r / 0.5)
        ball.keyframe_insert("location", frame=f)
        ball.keyframe_insert("scale", frame=f)
    ball.hide_render = True
    ball.keyframe_insert("hide_render", frame=1)
    ball.hide_render = False
    ball.keyframe_insert("hide_render", frame=36)
    static_cam((0, -dist, 0.62), (0, 0, 0.62))
    render("wm2_a_swing")


def transition_scene():
    """2-4s: white void; tiny ball drifts left->upper-right (2.1-3.0),
    turns lower-right growing (3.1-3.9), new-scene elements appear around
    the growing ball at the end (reveal, no hard cut)."""
    dur = 2.0
    frames = int(dur * FPS)
    setup(dur)
    mat, dark = grey(), grey("GreyDark", 0.45)
    dist = 5.0
    ball = sphere("FlyBall", 0.08, (-1.4, 0, 1.3), mat)
    # path in camera-facing plane; radii kept >=0.05 so the dot stays visible
    keys = ((1, (-1.4, 0.0, 1.30), 0.080),   # 2.0s impact point left
            (12, (-0.6, 0.6, 1.70), 0.055),  # drift upper-right, smallest
            (24, (0.3, 1.0, 1.80), 0.050),   # 3.0s apex right-upper
            (30, (0.7, 0.4, 1.45), 0.12),    # turns lower-right, grows
            (38, (0.9, -0.4, 1.05), 0.35),
            (44, (0.9, -1.2, 0.85), 0.70),   # rushing toward lens
            (frames, (0.8, -1.8, 0.75), 1.10))
    for f, loc, r in keys:
        ball.location = loc
        ball.scale = (r / 0.08, r / 0.08, r / 0.08)
        ball.keyframe_insert("location", frame=f)
        ball.keyframe_insert("scale", frame=f)
    spin(ball, frames, turns=1.2, axis="Y")
    # new scene elements scale in around ball during last ~0.6s (reveal)
    big = sphere("RevealBall", 0.9, (0.55, 0.6, -0.15), mat)
    root, limbs = figure("RevealFig", 0.6, (0.55, 0.6, 0.72), dark, bat=True)
    mini = sphere("RevealMini", 0.22, (-0.5, 0.6, 1.6), mat)
    tiny, _ = figure("RevealTiny", 0.2, (-0.5, 0.6, 1.8), dark)
    for ob in (big, root, mini, tiny):
        ob.scale = (0.01, 0.01, 0.01)
        ob.keyframe_insert("scale", frame=34)
        ob.scale = (1, 1, 1)
        ob.keyframe_insert("scale", frame=frames)
    static_cam((0, -dist, 1.0), (0, 0, 1.0))
    render("wm2_b_transition")


if __name__ == "__main__":
    swing_scene()
    transition_scene()
    # FINAL clean mask measurements (contiguous figure block touching the
    # ball silhouette top; ball top found by walking up from widest row):
    #   bowling: ball 0.977W, top 0.689H from TOP, fig/ball 0.778
    #   golf:    ball 0.985W, top 0.771H from TOP, fig/ball 0.905
    #   tennis:  ball 0.992W, top 0.693H from TOP, fig/ball 0.771
    #   user screenshot (tennis): fig/ball 0.60, top 0.536H from TOP
    # -> figures are MUCH bigger than earlier renders (camera too close to
    # ball / figure too small). ball_frac = top height FROM BOTTOM, minus
    # ~0.02 empirical offset; world ratio = on-screen target / 1.10
    # (figure stands 0.3r camera-ward ~+6%, silhouette compensation 1.04).
    # closed-loop calibration: on-screen fig/ball = world ratio * ~0.95
    # (c 0.524@0.55, d 0.560@0.59, f 0.546@0.577). Targets from clean mask:
    # bowling/tennis 0.778/0.771, golf 0.905 (e read 0.951@0.785 is floater-
    # contaminated; use the same 0.95 factor). ball_top from-top targets:
    # d 0.689H, e 0.771H, f 0.693H -> ball_frac = 1 - target - 0.02 offset.
    # golf fix per vision check: figure ~1.2x too big + feet sunk 30-40px.
    # ratio 0.915->0.76 (x0.83); ball_frac 0.24->0.215 to restore measured
    # ball_top 0.771H from top. d/f passed narrow-band measure (0.425/0.424H
    # vs original 0.422/0.425H) — keep untouched.
    giant_scene("wm2_c_baseball", 2.0, 0.77, 0.325, 0.93, None, pose_bat=True, kind="baseball")
    giant_scene("wm2_d_bowling", 2.0, 0.79, 0.305, 1.02, "wipe", kind="bowling")
    # golf: mask target 0.495H may include a top floater (vision reads ~0.44H);
    # split the difference -> aim ~0.46H: ratio 0.76->0.86. Sink reduced to
    # 0.05r globally to fix the "feet buried" note.
    giant_scene("wm2_e_golf", 2.0, 0.86, 0.215, 1.06, "rotate", kind="golf")
    giant_scene("wm2_f_tennis", 2.27, 0.78, 0.305, 1.03, "rotate", kind="tennis")
    print("[ALL_DONE]", OUT, flush=True)
