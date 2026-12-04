# SPDX-License-Identifier: CC0-1.0
"""Build editable product lighting and camera setups from a native Gaussian in the open Blender file."""
from argparse import ArgumentParser
from math import cos, pi, radians, sin
from pathlib import Path
import json
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

SHOTS = ("softbox", "halo", "orbit", "scan")
BASE = 0.29


def solid(name, rgb, roughness=.38, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def emissive(name, rgb, strength):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    emission = nt.nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*rgb, 1)
    emission.inputs["Strength"].default_value = strength
    surface = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(emission.outputs[0], surface.inputs["Surface"])
    return mat


def cloud_material(name, weight, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    capture = nt.nodes.new("ShaderNodeAttribute")
    capture.attribute_name = "radiance"
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.label = "Captured appearance"
    emit.inputs["Strength"].default_value = strength
    diffuse = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.label = "Approximate response to studio lights"
    diffuse.inputs["Roughness"].default_value = .45
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.label = "Relight amount"
    mix.inputs[0].default_value = weight
    output = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(capture.outputs["Color"], emit.inputs["Color"])
    nt.links.new(capture.outputs["Color"], diffuse.inputs["Color"])
    nt.links.new(emit.outputs[0], mix.inputs[1])
    nt.links.new(diffuse.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], output.inputs["Surface"])
    return mat, emit.inputs["Strength"]


def mesh(scene, name, vertices, polygons, mat):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], polygons)
    data.update()
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


def box(scene, name, position, dimensions, mat, bevel=0):
    x, y, z = (size / 2 for size in dimensions)
    vertices = [(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
                (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)]
    ob = mesh(scene, name, vertices, [(3,2,1,0),(4,5,6,7),(0,1,5,4),
                                      (1,2,6,5),(2,3,7,6),(3,0,4,7)], mat)
    ob.location = position
    if bevel:
        rounded = ob.modifiers.new("Soft corners", "BEVEL")
        rounded.width, rounded.segments = bevel, 3
        ob.modifiers.new("Weighted surface normals", "WEIGHTED_NORMAL")
    return ob


def lathe(scene, name, profile, mat, rotation=(0,0,0), position=(0,0,0)):
    steps = 96
    vertices = [(r*cos(2*pi*j/steps), r*sin(2*pi*j/steps), z)
                for r, z in profile for j in range(steps)]
    faces = []
    for i in range(len(profile)-1):
        for j in range(steps):
            next_j = (j+1) % steps
            faces.append((i*steps+j, i*steps+next_j, (i+1)*steps+next_j, (i+1)*steps+j))
    faces.append(tuple(reversed(range(steps))))
    faces.append(tuple((len(profile)-1)*steps+i for i in range(steps)))
    ob = mesh(scene, name, vertices, faces, mat)
    for face in ob.data.polygons[:-2]:
        face.use_smooth = True
    ob.rotation_euler, ob.location = rotation, position
    return ob


def ring(scene, name, radius, thickness, center, mat):
    # Tubular crescent backdrop. The two rails are real geometry, behind the subject.
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions, data.resolution_u = "3D", 12
    data.bevel_depth, data.bevel_resolution = thickness, 3
    spline = data.splines.new("POLY")
    samples = 144
    spline.points.add(samples-1)
    for i, point in enumerate(spline.points):
        a = 2*pi*i/samples
        point.co = (radius*cos(a), 0, radius*sin(a), 1)
    spline.use_cyclic_u = True
    ob = bpy.data.objects.new(name, data)
    ob.location = center
    scene.collection.objects.link(ob)
    data.materials.append(mat)


def cyclorama(scene, rgb, roughness):
    bg = solid("Cyclorama | satin", rgb, roughness)
    radius = 1.5
    section = [(-13, -.012)]
    section += [(1.8 + radius*sin(radians(i*5)), -.012+radius*(1-cos(radians(i*5)))) for i in range(19)]
    section.append((3.3, 7.5))
    vertices = [(x, y, z) for y, z in section for x in (-10, 10)]
    polygons = [(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(section)-1)]
    ob = mesh(scene, "Seamless floor and backdrop", vertices, polygons, bg)
    for face in ob.data.polygons:
        face.use_smooth = True


def plinth(scene, radius, rgb, accent=(.28,.135,.061), roughness=.32):
    material = solid("Plinth | cast finish", rgb, roughness, .22)
    profile = [(radius*.92,0), (radius*.99,.025), (radius,.048),
               (radius,.225), (radius*.988,.255), (radius*.962,.272),
               (radius*.918,BASE)]
    lathe(scene, "Product plinth", profile, material)
    accent_mat = solid("Plinth | inset metal", accent, .31, .63)
    lathe(scene, "Inset edge", [(radius*1.001,.045),(radius*1.003,.050),
                               (radius*1.003,.059),(radius*1.001,.064)], accent_mat)


def area(scene, name, location, aim, watts, colour, width, height, spread=140, twist=0):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.energy, data.color = watts, colour
    data.size, data.size_y, data.spread = width, height, radians(spread)
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    aim_light(ob, location, aim, twist)
    return ob


def aim_light(ob, location, aim, twist=0):
    ob.location = location
    q = (Vector(aim)-ob.location).to_track_quat("-Z","Y")
    ob.rotation_euler = (q @ Quaternion((0,0,1), radians(twist))).to_euler()


def frame(scene, fraction):
    return 1 + round(fraction * (scene.frame_end - 1))


def time_keys(owner, path, values, scene):
    for fraction, value in values:
        setattr(owner, path, value)
        owner.keyframe_insert(data_path=path, frame=frame(scene, fraction))


def set_world(scene, amount):
    world = bpy.data.worlds.new("Studio | ambient light")
    world.use_nodes = True
    node = world.node_tree.nodes.get("Background")
    node.inputs["Color"].default_value = (.82,.87,1,1)
    node.inputs["Strength"].default_value = amount
    scene.world = world


def glow(scene, strength, threshold):
    tree = bpy.data.node_groups.new("Highlight diffusion", "CompositorNodeTree")
    scene.compositing_node_group = tree
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    render = tree.nodes.new("CompositorNodeRLayers")
    render.scene = scene
    render.location = (-360,0)
    blur = tree.nodes.new("CompositorNodeGlare")
    blur.inputs["Type"].default_value = "Fog Glow"
    blur.inputs["Quality"].default_value = "High"
    blur.inputs["Strength"].default_value = strength
    blur.inputs["Threshold"].default_value = threshold
    blur.inputs["Size"].default_value = .28
    out = tree.nodes.new("NodeGroupOutput")
    out.location = (240,0)
    tree.links.new(render.outputs["Image"], blur.inputs["Image"])
    tree.links.new(blur.outputs["Image"], out.inputs["Image"])


def fit_capture(source, front_angle, contact):
    pointcloud = source.data
    count = len(pointcloud.points)
    xyz = np.empty(count * 3, dtype=np.float32)
    pointcloud.attributes["position"].data.foreach_get("vector", xyz)
    transform = Matrix.Rotation(radians(-front_angle), 4, "Z") @ source.matrix_world
    matrix = np.asarray(transform)
    points = xyz.reshape(-1,3) @ matrix[:3,:3].T + matrix[:3,3]
    valid = np.isfinite(points).all(axis=1)
    for name in ("opacity","gaussian_opacity","gaussian_splat_opacity"):
        attr = pointcloud.attributes.get(name)
        if attr and attr.data_type == "FLOAT":
            opacity = np.empty(count, dtype=np.float32)
            attr.data.foreach_get("value", opacity)
            valid &= np.isfinite(opacity) & (opacity >= np.percentile(opacity[np.isfinite(opacity)], 29))
            break
    if valid.sum() < 100:
        raise ValueError("Too few finite visible points for product placement")
    low, high = np.percentile(points[valid], [.35, 99.65], axis=0)
    width, depth, height = high-low
    scale = 1/max(height, width*.69, depth*.83)
    center = Vector(((low[0]+high[0])/2, (low[1]+high[1])/2, low[2]))
    pose = Matrix.Translation((0,0,BASE+contact)) @ Matrix.Scale(scale,4) @ Matrix.Translation(-center) @ transform
    return pose, tuple(float(v*scale) for v in (width,depth,height))


def camera(scene, keys, dims, allowed_arc, allowed_elevation):
    width, depth, height = dims
    data = bpy.data.cameras.new("Studio camera | 36 mm")
    data.sensor_width = 36
    data.sensor_fit = "HORIZONTAL"
    data.clip_end = 80
    cam = bpy.data.objects.new("Camera", data)
    scene.collection.objects.link(cam)
    target = bpy.data.objects.new("Focus target", None)
    target.empty_display_type, target.empty_display_size = "SPHERE", .07
    scene.collection.objects.link(target)
    data.dof.use_dof = True
    data.dof.focus_object, data.dof.aperture_blades = target, 9
    scene.camera = cam
    gate_height = 36 * scene.render.resolution_y / scene.render.resolution_x
    previous = None
    for t, az, el, focal, fill, aim_h, focus_h, foreground, fstop, roll in keys:
        fraction = min(1, allowed_arc / 30)
        elevation = min(allowed_elevation, max(-7, el))
        az, el = radians(az*fraction), radians(elevation)
        distance = focal * max(height/(gate_height*fill), width/(36*min(.95, fill+.22)), .024) + depth*.12
        forward = Vector((sin(az), -cos(az), 0))
        direction = forward * cos(el) + Vector((0,0,sin(el)))
        look = Vector((0,0,BASE + height*aim_h))
        cam.location = look + direction * distance
        q = (-direction).to_track_quat("-Z","Y") @ Quaternion((0,0,1), radians(roll))
        euler = q.to_euler()
        if previous:
            euler.make_compatible(previous)
        cam.rotation_euler = euler
        previous = euler.copy()
        data.lens, data.dof.aperture_fstop = focal, fstop
        focus = Vector((0,0,BASE+height*focus_h)) + forward*depth*foreground
        target.location = focus
        f = frame(scene,t)
        for owner, prop in ((cam,"location"),(cam,"rotation_euler"),(data,"lens"),
                            (data,"dof.aperture_fstop"),(target,"location")):
            owner.keyframe_insert(data_path=prop,frame=f)


def setup_softbox(scene, dims, radius, _appearance, detail):
    h=dims[2]
    set_world(scene,.19)
    cyclorama(scene,(.43,.365,.281),.67)
    plinth(scene,radius,(.285,.229,.173),(.36,.166,.071))
    area(scene,"Key | large neutral softbox",(-2.4,-2.6,3.35),(0,0,BASE+h*.54),440,(1,.93,.82),2.65,2)
    area(scene,"Fill | white bounce",(2.1,-2.45,1.65),(0,0,BASE+h*.51),135,(.83,.90,1),2.2,2.45)
    area(scene,"Separation | strip",(.9,1.3,2.45),(0,0,BASE+h*.62),175,(1,.85,.64),.55,2.0,95,24)
    area(scene,"Background wash",(-2.4,.62,1.8),(.38,2.88,1.20),115,(1,.91,.8),1.4,1.67)
    return [
        (0,-17,12,49,.56,.42,detail,.15,6.3,0),
        (.35,-11,12,50,.61,.45,detail,.16,6.3,0),
        (.70,-3,12,52,.70,.46,detail,.18,6.3,0),
        (.88,0,12,53,.73,.47,detail,.19,6.3,0),
        (1,.6,12,53,.74,.47,detail,.19,6.3,0),
    ]


def setup_halo(scene, dims, radius, appearance, detail):
    h=dims[2]
    center=BASE+h*.53
    set_world(scene,.017)
    cyclorama(scene,(.014,.019,.028),.30)
    plinth(scene,radius,(.026,.024,.034),(.40,.17,.045),.25)
    ring(scene,"Halo | perimeter",0.82,.017,(0,1.73,1.19),
         emissive("Halo | tungsten", (1,.44,.13), 3.05))
    ring(scene,"Halo | outer bevel",0.848,.011,(0,1.752,1.19),
         solid("Halo | dark brass", (.29,.123,.04), .24, .78))
    area(scene,"Rim | warm left",(-1.30,.92,1.94),(0,0,center),190,(1,.46,.18),.34,1.50,85,-12)
    area(scene,"Rim | pale blue right",(1.50,1.18,2.05),(0,0,center),104,(.32,.58,1),.35,1.52,96,17)
    key=area(scene,"Reveal | neutral frontal key",(-1.65,-2.3,2.35),(0,0,center),12,(1,.92,.78),1.60,1.75)
    bounce=area(scene,"Reveal | cool front bounce",(2.45,-1.98,1.60),(0,0,center),0,(.85,.92,1),2.2,2.2)
    wall=area(scene,"Halo | wall reflection",(0,.84,1.50),(0,3.20,1.44),27,(1,.35,.08),1.1,1.1,75)
    time_keys(appearance,"default_value",[(0,.065),(.22,.19),(.49,.79),(.73,.96),(1,.96)],scene)
    time_keys(key.data,"energy",[(0,3),(.20,25),(.52,222),(.74,320),(1,320)],scene)
    time_keys(bounce.data,"energy",[(0,0),(.30,0),(.66,89),(1,89)],scene)
    time_keys(wall.data,"energy",[(0,11),(.58,44),(1,42)],scene)
    glow(scene,.17,1.45)
    return [
        (0,-16,-5,45,.55,.46,detail,.17,5.6,-3),
        (.24,-14,1,47,.58,.47,detail,.18,5.6,-2),
        (.52,-8,9,49,.65,.48,detail,.18,5.6,-.5),
        (.78,-1,13,53,.73,.48,detail,.21,5.6,0),
        (1,1,13,54,.75,.48,detail,.22,5.6,0),
    ]


def setup_orbit(scene, dims, radius, _appearance, detail):
    h=dims[2]
    central=BASE+h*.54
    set_world(scene,.052)
    cyclorama(scene,(.038,.054,.070),.34)
    plinth(scene,radius,(.047,.065,.082),(.20,.143,.075),.27)
    baffle=solid("Back wall | anodized graphite",(.048,.062,.076),.34,.39)
    for side in (-1,1):
        strip=emissive("Baffle | cold line" if side<0 else "Baffle | warm line",
                       (.085,.61,1) if side<0 else (1,.38,.105), 1.6)
        for i in range(9):
            x=side*(.60 + i*.245)
            y=2.13-i*.062
            box(scene,"Acoustic fin",(x,y,1.50),(.085,.18,2.96),baffle,.022)
            if i in (1,4,7):
                box(scene,"Fine practical light",(x,y-.109,1.52),(.024,.012,2.47),strip,.005)
    area(scene,"Cold edge | cyan",(-1.92,.96,1.67),(0,0,central),239,(.12,.73,1),.44,1.58,100,-15)
    area(scene,"Warm edge | amber",(1.92,.83,1.59),(0,0,central),214,(1,.47,.16),.42,1.49,100,16)
    area(scene,"Product key | neutral top",(-.31,-2.65,2.83),(0,0,central),293,(1,.95,.89),2.45,1.65,120)
    area(scene,"Cool backdrop pool",(-2.8,1.2,1.64),(-1.5,3,1.53),165,(.12,.65,1),1.2,1.43)
    area(scene,"Warm backdrop pool",(2.77,1.08,1.34),(1.3,3,1.43),155,(1,.33,.09),1.40,1.48)
    return [
        (0,-29,13,41,.57,.43,detail,.18,5.6,-2),
        (.23,-21,12,42,.61,.45,detail,.18,5.6,-1),
        (.49,-1,13,43,.65,.47,detail,.18,5.6,0),
        (.76,19,16,51,.65,.48,detail,.20,5.6,1),
        (1,28,17,58,.65,.48,detail,.20,5.6,1.6),
    ]


def setup_scan(scene, dims, radius, appearance, detail):
    h=dims[2]
    center=BASE+h*.61
    set_world(scene,.019)
    cyclorama(scene,(.037,.028,.023),.32)
    plinth(scene,radius,(.062,.052,.044),(.23,.119,.045),.29)
    area(scene,"Low fill | soft copper",(1.55,-2.15,1.92),(0,0,center),147,(1,.75,.49),1.42,1.65,125)
    area(scene,"Separation | cool gray",(-1.17,1.15,1.88),(0,0,center),165,(.63,.79,1),.38,1.47,102,25)
    panel=solid("Studio wall | brushed brown-black",(.095,.069,.046),.40,.37)
    for side in (-1,1):
        for i in range(3):
            panel_obj=box(scene,"Staggered black flags",(side*(1.28+i*.43),1.77+i*.17,1.25),
                          (.31,.15,2.46),panel,.018)
            panel_obj.rotation_euler[1]=radians(-13)
    key=area(scene,"Scanner | hard slit",(-1.10,-1.47,1.20),(-.77,0,center),38,(1,.87,.68),
             .078,1.48,16,-25)
    bg=area(scene,"Scanner | background projection",(-1.61,1.44,1.70),(-1.2,3,1.54),63,
            (1,.48,.165),.08,1.39,18,-25)
    for t,x,power in [(0,-1.10,20),(.19,-.78,22),(.43,-.12,24),(.64,.49,25),(.82,1.08,22),(1,1.22,19)]:
        aim_light(key,(x,-1.47,1.20),(x*.90,0,center),-25)
        aim_light(bg,(1.2*x,1.42,1.84),(1.28*x,3,1.52),-25)
        key.data.energy=power
        for light in (key,bg):
            light.keyframe_insert(data_path="location",frame=frame(scene,t))
            light.keyframe_insert(data_path="rotation_euler",frame=frame(scene,t))
        key.data.keyframe_insert(data_path="energy",frame=frame(scene,t))
    time_keys(appearance,"default_value", [(0,.49),(.42,.62),(.74,.77),(1,.80)],scene)
    return [
        (0,20,10,61,.79,min(.53,detail-.08),max(.25,detail-.36),.30,2.55,4),
        (.25,11,11,62,.88,detail-.035,max(.29,detail-.24),.38,2.55,3),
        (.51,2,12,65,1.04,detail,detail,.31,2.8,1.5),
        (.74,-8,12,66,.94,detail-.035,detail,.24,3.4,.25),
        (1,-11,12,64,.82,detail-.075,detail,.21,4.25,0),
    ]


SETUPS = {"softbox":setup_softbox, "halo":setup_halo, "orbit":setup_orbit, "scan":setup_scan}


def build(args):
    if bpy.app.version[:2] != (5,3):
        raise RuntimeError("Use Blender 5.3 to read and shade native Gaussian Splats.")
    candidates = [o for o in bpy.context.scene.objects
                  if o.type=="POINTCLOUD" and o.data.type=="GAUSSIAN_SPLAT"]
    if args.product:
        candidates = [o for o in candidates if o.name==args.product]
    if len(candidates)!=1:
        raise ValueError("Open a scene with one native Gaussian product, or specify --product.")
    source=candidates[0]
    pose,dims=fit_capture(source,args.front_deg,args.contact_offset)
    original_scenes=list(bpy.data.scenes)
    capture=source.data.copy()
    capture.name="Native splat | shared capture"
    capture.materials.clear()
    selected=args.shot or SHOTS
    created=[]
    for kind in dict.fromkeys(selected):
        scene=bpy.data.scenes.new(kind)
        scene.render.engine="CYCLES"
        scene.render.resolution_x,scene.render.resolution_y=args.size
        scene.render.resolution_percentage=100
        scene.render.image_settings.file_format="PNG"
        scene.render.image_settings.color_mode="RGB"
        scene.render.image_settings.compression=18
        scene.render.fps=24
        scene.render.threads_mode="FIXED"
        scene.render.threads=args.threads
        scene.render.filepath=f"//frames/{kind}/f"
        scene.render.use_persistent_data=True
        scene.render.film_transparent=False
        scene.cycles.samples=args.samples
        scene.cycles.use_denoising=True
        scene.cycles.use_adaptive_sampling=True
        scene.cycles.adaptive_threshold=.045
        scene.cycles.max_bounces=5
        scene.cycles.transparent_max_bounces=12
        scene.view_settings.view_transform="AgX"
        scene.view_settings.look="AgX - Medium High Contrast"
        scene.frame_start,scene.frame_end=1,round(args.duration*24)
        radius=max(.605,dims[0]*.56,dims[1]*.59)
        material,animation=cloud_material(f"{kind} | captured and studio-lit",
                                           {"softbox":.33,"halo":.72,"orbit":.40,"scan":.54}[kind],
                                           1)
        product=bpy.data.objects.new("Product | native Gaussian Splat",capture)
        scene.collection.objects.link(product)
        product.matrix_world=pose
        if not capture.materials:
            capture.materials.append(material)
        product.material_slots[0].link="OBJECT"
        product.material_slots[0].material=material
        keys=SETUPS[kind](scene,dims,radius,animation,args.detail_height)
        camera(scene,keys,dims,args.max_arc,args.max_elevation)
        if kind=="halo":
            scene.timeline_markers.new("Full front light",frame=frame(scene,.74))
        if kind=="scan":
            scene.timeline_markers.new("Scan and pull focus to hero",frame=frame(scene,.5))
        scene.frame_set(1)
        created.append(scene)
    bpy.context.window.scene=created[0]
    for previous in original_scenes:
        bpy.data.scenes.remove(previous)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.context.preferences.filepaths.save_version=0
    output=args.output.resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Choose a new project path: {output}")
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    info={"native_splats":len(capture.points),"normalized_width_depth_height":dims,
          "scenes":[s.name for s in created],"end_frame":created[0].frame_end,
          "fps":24,"size":args.size,"geometry_changed":False}
    output.with_suffix(".json").write_text(json.dumps(info,indent=2),encoding="utf-8")


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True,help="New .blend file")
    parser.add_argument("--shot",choices=SHOTS,action="append",help="Repeat to choose multiple setups")
    parser.add_argument("--product",help="Exact native point cloud object name if the source has several")
    parser.add_argument("--size",type=lambda s: tuple(map(int,s.lower().split("x"))),default=(1920,1080))
    parser.add_argument("--duration",type=float,default=3.0,help="Seconds per shot")
    parser.add_argument("--samples",type=int,default=40)
    parser.add_argument("--threads",type=int,default=2)
    parser.add_argument("--front-deg",type=float,default=0,help="Source front azimuth from negative Y toward positive X")
    parser.add_argument("--max-arc",type=float,default=29,help="Allowed azimuth to either side of the visible front")
    parser.add_argument("--max-elevation",type=float,default=18,help="Maximum supported positive camera elevation in degrees")
    parser.add_argument("--detail-height",type=float,default=.69,help="Close-up target height above product base as 0 to 1")
    parser.add_argument("--contact-offset",type=float,default=.001,help="Small vertical adjustment in normalized stage units")
    raw=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    args=parser.parse_args(raw)
    if (len(args.size)!=2 or not all(320<=v<=3840 and v%2==0 for v in args.size)
            or not 1.5<=args.duration<=12 or not 1<=args.samples<=512
            or not 1<=args.threads<=16 or not 0<=args.max_arc<=45 or not 3<=args.max_elevation<=27
            or not .30<=args.detail_height<=.90 or abs(args.contact_offset)>.1
            or args.output.suffix.lower()!=".blend"):
        parser.error("Invalid output size, timing, viewing range, height, or placement")
    build(args)


if __name__=="__main__":
    main()

