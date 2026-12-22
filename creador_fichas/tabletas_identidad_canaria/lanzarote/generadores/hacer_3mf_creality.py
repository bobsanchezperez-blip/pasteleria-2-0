"""Crea un proyecto 3MF de Creality Print con los ajustes del molde ya validado (perímetros, relleno, planchado, 0,08 mm…)
y uno o varios objetos colocados en la cama de 220 x 220.
Uso: python hacer_3mf_creality.py plantilla.3mf salida.3mf nombre1.stl:x:y [nombre2.stl:x:y ...]"""
import sys, zipfile, os, re, numpy as np, trimesh
tpl, out, items = sys.argv[1], sys.argv[2], sys.argv[3:]
zin = zipfile.ZipFile(tpl)
keep = {n: zin.read(n) for n in zin.namelist() if not n.startswith('3D/Objects/') and n not in
        ('3D/3dmodel.model', '3D/_rels/3dmodel.model.rels', 'Metadata/model_settings.config', 'Metadata/layer_heights_profile.txt')
        and not n.endswith('.gcode') and not n.endswith('.md5') and 'slice_info' not in n and not n.startswith('Metadata/plate_')}
HDR = '<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">\n'
res, build, rels, cfg, inst, asm, objfiles = [], [], [], [], [], [], {}
for i, it in enumerate(items):
    path, x, y = it.split(':'); x, y = float(x), float(y)
    name = os.path.basename(path); m = trimesh.load(path)
    lo, hi = m.bounds; c = (lo + hi) / 2; v = m.vertices - c
    oid, pid = 2 * i + 55, 2 * i + 56; fn = f'3D/Objects/{name}_{oid}.model'
    vs = '\n'.join(f'     <vertex x="{a:.4f}" y="{b:.4f}" z="{z:.4f}"/>' for a, b, z in v)
    ts = '\n'.join(f'     <triangle v1="{a}" v2="{b}" v3="{d}"/>' for a, b, d in m.faces)
    objfiles[fn] = (HDR + f' <resources>\n  <object id="{pid}" type="model">\n   <mesh>\n    <vertices>\n{vs}\n    </vertices>\n    <triangles>\n{ts}\n    </triangles>\n   </mesh>\n  </object>\n </resources>\n</model>\n').encode()
    tr = f'1 0 0 0 1 0 0 0 1 {x} {y} {c[2] - lo[2]:.4f}'
    res.append(f'  <object id="{oid}" type="model">\n   <components>\n    <component p:path="/{fn}" objectid="{pid}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n  </object>')
    build.append(f'  <item objectid="{oid}" transform="{tr}"/>')
    rels.append(f' <Relationship Target="/{fn}" Id="rel-{i + 1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
    cfg.append(f'''  <object id="{oid}">
    <metadata key="name" value="{name}"/>
    <metadata key="extruder" value="1"/>
    <metadata key="inner_wall_speed" value="150"/>
    <metadata key="ironing_type" value="top"/>
    <metadata key="layer_height" value="0.08"/>
    <metadata key="outer_wall_speed" value="80"/>
    <metadata key="top_surface_speed" value="100"/>
    <part id="{pid}" subtype="normal_part">
      <metadata key="name" value="{name}"/>
      <metadata key="matrix" value="1 0 0 0 1 0 0 0 1 0 0 0"/>
    </part>
  </object>''')
    inst.append(f'    <model_instance>\n      <metadata key="object_id" value="{oid}"/>\n      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{555 + i}"/>\n    </model_instance>')
    asm.append(f'    <assemble_item object_id="{oid}" instance_id="0" transform="{tr}" offset="0 0 0"/>')
model = HDR + ' <metadata name="Application">Creality_Print V5.1.6.10470 Release</metadata>\n <metadata name="bamboo_slicer:Version3mf">1</metadata>\n <resources>\n' + '\n'.join(res) + '\n </resources>\n <build>\n' + '\n'.join(build) + '\n </build>\n</model>\n'
config = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + '\n'.join(cfg) + '\n  <plate>\n    <metadata key="plater_id" value="1"/>\n    <metadata key="plater_name" value=""/>\n    <metadata key="locked" value="false"/>\n' + '\n'.join(inst) + '\n  </plate>\n  <assemble>\n' + '\n'.join(asm) + '\n  </assemble>\n</config>\n'
relx = '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + '\n'.join(rels) + '\n</Relationships>\n'
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for n, b in keep.items(): z.writestr(n, b)
    z.writestr('3D/3dmodel.model', model); z.writestr('3D/_rels/3dmodel.model.rels', relx)
    z.writestr('Metadata/model_settings.config', config)
    for n, b in objfiles.items(): z.writestr(n, b)
print(out, round(os.path.getsize(out) / 1e6, 1), 'MB')
