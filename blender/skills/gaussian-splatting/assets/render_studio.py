# SPDX-License-Identifier: CC0-1.0
"""Proof or render a named studio scene inside Blender, without changing the saved project."""
from argparse import ArgumentParser
from pathlib import Path
import json
import sys

import bpy


def use_device(request):
    if request == "CPU":
        return request, "CPU"
    preferences=bpy.context.preferences.addons["cycles"].preferences
    order=("OPTIX","METAL","CUDA","HIP","ONEAPI") if request=="auto" else (request,)
    for backend in order:
        try:
            preferences.compute_device_type=backend
            preferences.refresh_devices()
        except (TypeError,RuntimeError):
            continue
        devices=[d for d in preferences.devices if d.type==backend]
        if devices:
            chosen=devices[0]
            for device in preferences.devices:
                device.use=device.id==chosen.id and device.type==backend
            return backend, chosen.name
    if request != "auto":
        raise RuntimeError(f"Requested renderer {request} is unavailable")
    return "CPU", "CPU"


def frame_for(scene, fraction):
    return scene.frame_start+round(fraction*(scene.frame_end-scene.frame_start))


def still(scene, frame, filepath):
    scene.frame_set(frame)
    scene.render.filepath=str(filepath)
    bpy.ops.render.render(write_still=True)


def configure(scene, backend, args):
    bpy.context.window.scene=scene
    scene.cycles.device="CPU" if backend=="CPU" else "GPU"
    scene.render.threads_mode="FIXED"
    scene.render.threads=args.threads
    scene.render.use_persistent_data=not args.no_persistent
    scene.render.image_settings.file_format="PNG"
    if args.samples:
        scene.cycles.samples=args.samples
    scene.render.resolution_percentage=args.percent or (50 if args.proof else 100)


def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--shot",nargs="+",required=True,choices=("softbox","halo","orbit","scan"))
    ap.add_argument("--backend",default="auto",choices=("auto","CPU","OPTIX","METAL","CUDA","HIP","ONEAPI"))
    ap.add_argument("--threads",type=int,default=2)
    ap.add_argument("--percent",type=int)
    ap.add_argument("--samples",type=int)
    ap.add_argument("--proof",action="store_true",help="Save beginning, middle and ending frames")
    ap.add_argument("--light-check",action="store_true",help="Proof-only toggle of the moving slit or reveal lights")
    ap.add_argument("--no-persistent",action="store_true",help="Release caches between frames if device memory is limited")
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:])
    device,name=use_device(args.backend)
    for shot in dict.fromkeys(args.shot):
        scene=bpy.data.scenes.get(shot)
        if scene is None or scene.render.engine!="CYCLES" or scene.camera is None:
            raise ValueError(f"Open a product studio project containing the editable {shot} scene")
        dst=args.out.resolve()/shot
        dst.mkdir(parents=True,exist_ok=False)
        configure(scene,device,args)
        if args.proof:
            for label, t in (("start",.05),("mid",.50),("end",.95)):
                still(scene,frame_for(scene,t),dst/f"{label}.png")
            if args.light_check and shot in ("halo","scan"):
                names=("Scanner |",) if shot=="scan" else ("Reveal |",)
                lights=[obj for obj in scene.objects if obj.type=="LIGHT" and obj.name.startswith(names)]
                for label, hidden in (("light-on",False),("light-off",True)):
                    for obj in lights:
                        obj.hide_render=hidden
                    still(scene,frame_for(scene,.49),dst/f"{label}.png")
        else:
            scene.render.filepath=str(dst/"f")
            bpy.ops.render.render(animation=True)
            expected=[dst/f"f{f:04d}.png" for f in range(scene.frame_start,scene.frame_end+1)]
            if not all(path.is_file() and path.stat().st_size>0 for path in expected):
                raise RuntimeError("Native rendering did not produce the expected complete frame sequence.")
        info={"scene":shot,"blender":bpy.app.version_string,"engine":scene.render.engine,
              "backend":device,"device":name,"samples":scene.cycles.samples,
              "first_frame":scene.frame_start,"last_frame":scene.frame_end,
              "width":scene.render.resolution_x*scene.render.resolution_percentage//100,
              "height":scene.render.resolution_y*scene.render.resolution_percentage//100,
              "fps":scene.render.fps/scene.render.fps_base,"proof":args.proof}
        (dst/"render.json").write_text(json.dumps(info,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()

