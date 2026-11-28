"""Abre el Blender de MoldBoxer con el máster del Taller de moldes ya importado.

Lo lanza Pastelería 2.0:  blender.exe --python taller_blender.py -- <master.stl> <carpeta_de_exportación>
No toca el complemento MoldBoxer: sólo prepara la escena (milímetros, pieza importada y centrada)
y deja una nota con la carpeta donde exportar el molde.
"""
import os
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
master = args[0] if args else ""
out_dir = args[1] if len(args) > 1 else ""

scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = "MILLIMETERS"

for obj in list(bpy.data.objects):
    if obj.type == "MESH" and obj.name in ("Cube",):
        bpy.data.objects.remove(obj, do_unlink=True)

if master and os.path.isfile(master):
    if hasattr(bpy.ops.wm, "stl_import"):
        bpy.ops.wm.stl_import(filepath=master)
    else:
        bpy.ops.import_mesh.stl(filepath=master)
    for obj in bpy.context.selected_objects:
        obj.name = os.path.splitext(os.path.basename(master))[0]
        bpy.context.view_layer.objects.active = obj

note = bpy.data.texts.get("LEEME_Bobmoulds") or bpy.data.texts.new("LEEME_Bobmoulds")
note.clear()
note.write("Taller de moldes · Bobmoulds\n\n")
note.write("Pieza importada en milimetros: " + master + "\n")
note.write("Exporta las piezas de MoldBoxer en esta carpeta para que Pastelería las detecte:\n" + out_dir + "\n")
scene["bobmoulds_exportar_en"] = out_dir


def _frame():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                region = next((r for r in area.regions if r.type == "WINDOW"), None)
                if region:
                    with bpy.context.temp_override(window=window, area=area, region=region):
                        bpy.ops.view3d.view_selected()
                    for space in area.spaces:
                        if space.type == "VIEW_3D":
                            space.clip_end = 100000
                return None
    return None


bpy.app.timers.register(_frame, first_interval=1.0)
print("[Bobmoulds] Exporta el molde en:", out_dir)
