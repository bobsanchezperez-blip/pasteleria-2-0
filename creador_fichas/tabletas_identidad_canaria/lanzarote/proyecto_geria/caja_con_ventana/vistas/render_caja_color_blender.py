"""Render isométrico de la caja La Geria con ventana de PET y la tableta dentro (Blender/Cycles vía bpy)."""
import sys, math, os
import numpy as np
import bpy, bmesh

RES_X, RES_Y, SAMPLES = [int(v) for v in sys.argv[sys.argv.index('--') + 1:][:3]] if '--' in sys.argv else (900, 700, 32)
OUT = sys.argv[-1] if '--' in sys.argv and sys.argv[-1].endswith('.png') else '/home/claude/render_caja/prueba.png'
S = 0.001  # mm -> m

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------- medidas (del modelo) ----------------
L, W, D, B = 160.0, 84.0, 12.0, 0.45
LO, WO, HO = L + 2 * B, W + 2 * B, D + 2 * B
FW = 9.0
WL, WW = L - 2 * FW, W - 2 * FW          # 142 x 66


def rrect(l, w, r, n=10):
    pts = []
    for cx, cy, a0 in [(l / 2 - r, w / 2 - r, 0), (-l / 2 + r, w / 2 - r, 90),
                       (-l / 2 + r, -w / 2 + r, 180), (l / 2 - r, -w / 2 + r, 270)]:
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def prisma(nombre, pts, z0, z1, mat=None):
    bm = bmesh.new()
    vb = [bm.verts.new((x * S, y * S, z0 * S)) for x, y in pts]
    f = bm.faces.new(vb)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    vs = [e for e in r['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=vs, vec=(0, 0, (z1 - z0) * S))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(nombre)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nombre, me)
    sc.collection.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    return ob


def cubo(nombre, x0, y0, z0, x1, y1, z1, mat=None):
    return prisma(nombre, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, mat) if False else \
        _cubo(nombre, x0, y0, z0, x1, y1, z1, mat)


def _cubo(nombre, x0, y0, z0, x1, y1, z1, mat=None):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return prisma(nombre, pts, z0, z1, mat)


def restar(ob, cutter, op='DIFFERENCE'):
    m = ob.modifiers.new('b', 'BOOLEAN')
    m.operation = op
    m.object = cutter
    m.solver = 'EXACT'
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def principled(nombre, color, rough, metal=0.0, **kw):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    for k, v in kw.items():
        p.inputs[k].default_value = v
    return m


# ---------------- materiales ----------------
cartulina = principled('cartulina', (0.88, 0.84, 0.74), 0.52)
# leve textura de papel en el cartón
nt = cartulina.node_tree
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 2600; noise.inputs['Detail'].default_value = 6
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.06
nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
nt.links.new(bump.outputs['Normal'], nt.nodes['Principled BSDF'].inputs['Normal'])

oro = principled('oro', (0.80, 0.56, 0.22), 0.28, 1.0)
chocolate = principled('chocolate', (0.032, 0.015, 0.008), 0.30,
                       **{'Coat Weight': 0.25, 'Coat Roughness': 0.18,
                          'Subsurface Weight': 0.05, 'Subsurface Radius': (0.4, 0.15, 0.08)})
interior = principled('interior_carton', (0.80, 0.76, 0.67), 0.6)

# PET: vidrio fino, pero transparente para las sombras (si no, la tableta quedaría a oscuras)
pet = bpy.data.materials.new('pet'); pet.use_nodes = True
t = pet.node_tree; t.nodes.clear()
out = t.nodes.new('ShaderNodeOutputMaterial')
glass = t.nodes.new('ShaderNodeBsdfPrincipled')
glass.inputs['Base Color'].default_value = (1, 1, 1, 1)
glass.inputs['Transmission Weight'].default_value = 1.0
glass.inputs['Roughness'].default_value = 0.0
glass.inputs['IOR'].default_value = 1.57
transp = t.nodes.new('ShaderNodeBsdfTransparent')
lp = t.nodes.new('ShaderNodeLightPath')
mix = t.nodes.new('ShaderNodeMixShader')
t.links.new(lp.outputs['Is Shadow Ray'], mix.inputs['Fac'])
t.links.new(glass.outputs[0], mix.inputs[1])
t.links.new(transp.outputs[0], mix.inputs[2])
t.links.new(mix.outputs[0], out.inputs['Surface'])

suelo_m = principled('suelo', (0.0015, 0.0015, 0.0015), 0.22)

# ---------------- caja ----------------
caja = _cubo('caja', -LO / 2, -WO / 2, 0, LO / 2, WO / 2, HO, cartulina)
caja.data.materials.append(interior)
restar(caja, _cubo('hueco', -L / 2, -W / 2, B, L / 2, W / 2, B + D))
restar(caja, prisma('ventana', rrect(WL, WW, 3), HO - B - 1, HO + 1))
# caras interiores con el tono del reverso del cartón
for poly in caja.data.polygons:
    c = poly.center
    if abs(c.x) < (L / 2 - 0.01) * S and abs(c.y) < (W / 2 - 0.01) * S and B * S * 0.5 < c.z < (HO - B * 0.5) * S:
        poly.material_index = 1
# biselado leve de las aristas del cartón
bv = caja.modifiers.new('bisel', 'BEVEL'); bv.width = 0.35 * S; bv.segments = 3; bv.limit_method = 'ANGLE'

# lámina de PET pegada por dentro de la tapa (solapa 6 mm)
prisma('lamina_pet', rrect(WL + 12, WW + 12, 2), HO - B - 0.2, HO - B, pet)

# filete dorado alrededor de la ventana
filete = prisma('filete', rrect(WL + 6, WW + 6, 5), HO, HO + 0.06, oro)
restar(filete, prisma('fil_int', rrect(WL + 4.4, WW + 4.4, 4.2), HO - 1, HO + 1))

# nombre en el canto frontal (-Y), en oro
bpy.ops.object.text_add()
txt = bpy.context.object
txt.data.body = 'LA GERIA  ·  LANZAROTE'
txt.data.font = bpy.data.fonts.load('/usr/share/fonts/truetype/google-fonts/ofl/cardo/Cardo-Regular.ttf')
txt.data.size = 4.6 * S
txt.data.space_character = 1.25
txt.data.align_x = 'CENTER'; txt.data.align_y = 'CENTER'
txt.data.extrude = 0.03 * S
txt.data.offset = 0.06 * S
txt.rotation_euler = (math.radians(90), 0, 0)
txt.location = (0, -WO / 2 * S - 0.03 * S, HO / 2 * S)
txt.data.materials.append(oro)

# precinto redondo dorado Ø22 en el extremo +X, doblado sobre tapa y base
R = 11.0; h2 = HO / 2
def seg_pts(v0, sign, n=40):
    # parte del círculo con |v| > h2 (en el lado 'sign'), desplegada sobre la cara horizontal
    a0 = math.acos(h2 / R)
    pts = []
    for k in range(n + 1):
        a = -a0 + 2 * a0 * k / n
        u, v = R * math.sin(a), R * math.cos(a)
        pts.append((LO / 2 - (v - h2), u))
    return pts
top = prisma('sello_sup', seg_pts(h2, 1), HO, HO + 0.08, oro)
bot = prisma('sello_inf', seg_pts(h2, -1), -0.08, 0, oro)
# parte en el canto: rectángulo del círculo entre -h2 y h2 (con lados curvos)
bm = bmesh.new()
n = 30
a0 = math.asin(h2 / R)
cont = []
for k in range(n + 1):            # lado +u
    a = -a0 + 2 * a0 * k / n
    cont.append((R * math.cos(a), R * math.sin(a)))
for k in range(n + 1):            # lado -u
    a = math.pi - a0 + 2 * a0 * k / n
    cont.append((R * math.cos(a), R * math.sin(a)))
vs = [bm.verts.new(((LO / 2 + 0.08) * S, u * S, (h2 + v) * S)) for u, v in cont]
f = bm.faces.new(vs)
r_ = bmesh.ops.extrude_face_region(bm, geom=[f])
bmesh.ops.translate(bm, verts=[e for e in r_['geom'] if isinstance(e, bmesh.types.BMVert)], vec=(-0.08 * S, 0, 0))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new('sello_canto'); bm.to_mesh(me); bm.free()
ob = bpy.data.objects.new('sello_canto', me); sc.collection.objects.link(ob); ob.data.materials.append(oro)
# corona sencilla en relieve sobre el sello (marcador del logo, no el logo real)
bpy.ops.object.text_add()
cor = bpy.context.object
cor.data.body = '♛'
cor.data.font = bpy.data.fonts.load('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
cor.data.size = 0.1 * S
cor.hide_render = True


# ---------------- precinto con el logo de La Corona (referencia de baja resolución) ----------------
sello_m = bpy.data.materials.new('sello'); sello_m.use_nodes = True
st = sello_m.node_tree
sp = st.nodes['Principled BSDF']
img = st.nodes.new('ShaderNodeTexImage')
img.image = bpy.data.images.load('/home/claude/render_caja/mascara_logo.png')
img.image.colorspace_settings.name = 'Non-Color'
img.extension = 'CLIP'
mixc = st.nodes.new('ShaderNodeMixRGB')
mixc.inputs['Color1'].default_value = (0.92, 0.91, 0.88, 1)
mixc.inputs['Color2'].default_value = (0.80, 0.58, 0.24, 1)
st.links.new(img.outputs['Color'], mixc.inputs['Fac'])
st.links.new(mixc.outputs['Color'], sp.inputs['Base Color'])
mm_ = st.nodes.new('ShaderNodeMath'); mm_.operation = 'MULTIPLY'; mm_.inputs[1].default_value = 0.75
st.links.new(img.outputs['Color'], mm_.inputs[0]); st.links.new(mm_.outputs[0], sp.inputs['Metallic'])
mr = st.nodes.new('ShaderNodeMapRange')
mr.inputs['To Min'].default_value = 0.35; mr.inputs['To Max'].default_value = 0.22
st.links.new(img.outputs['Color'], mr.inputs['Value'])
st.links.new(mr.outputs['Result'], sp.inputs['Roughness'])
DUV = 17.5
def uv_sello(ob, modo):
    me = ob.data
    uvl = me.uv_layers.new(name='UV')
    for loop in me.loops:
        co = me.vertices[loop.vertex_index].co / S
        if modo == 'canto':
            u, v = co.y, co.z - h2
        elif modo == 'sup':
            u, v = co.y, h2 + (LO / 2 - co.x)
        else:
            u, v = co.y, -(h2 + (LO / 2 - co.x))
        uvl.data[loop.index].uv = (u / DUV + 0.5, v / DUV + 0.5)
    me.materials.clear(); me.materials.append(sello_m)
uv_sello(bpy.data.objects['sello_canto'], 'canto')
uv_sello(bpy.data.objects['sello_sup'], 'sup')
uv_sello(bpy.data.objects['sello_inf'], 'inf')

# firma «by Bobmoulds» en el marco de la tapa, abajo a la derecha
bpy.ops.object.text_add()
fb = bpy.context.object
fb.data.body = 'by Bobmoulds'
fb.data.font = bpy.data.fonts.load('/usr/share/fonts/truetype/google-fonts/ofl/cardo/Cardo-Italic.ttf')
fb.data.size = 3.2 * S
fb.data.align_x = 'RIGHT'; fb.data.align_y = 'CENTER'
fb.data.extrude = 0.02 * S
fb.location = ((WL / 2 + 3) * S, -(WW / 2 + 3 + (WO / 2 - WW / 2 - 3) / 2) * S, (HO + 0.03) * S)
fb.data.materials.append(principled('tinta_firma', (0.33, 0.20, 0.07), 0.45, 0.3))

# ---------------- tableta en color (picón, zocos de basalto y vides) ----------------
Z = np.load('/home/claude/render_color/Z.npy')
step = int(os.environ.get('PASO', '2'))
Zs = Z[::step, ::step]; ny, nx = Zs.shape
TL, TW = 157.0, 80.5
X, Y = np.meshgrid(np.linspace(-TL / 2, TL / 2, nx), np.linspace(-TW / 2, TW / 2, ny))
z0 = B + 0.3
verts = np.stack([X, Y, Zs + z0], -1).reshape(-1, 3) * S
idx = np.arange(nx * ny).reshape(ny, nx)
quads = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
me = bpy.data.meshes.new('tableta')
me.vertices.add(len(verts)); me.vertices.foreach_set('co', verts.ravel())
me.loops.add(quads.size); me.loops.foreach_set('vertex_index', quads.ravel())
me.polygons.add(len(quads)); me.polygons.foreach_set('loop_start', np.arange(0, quads.size, 4)); me.polygons.foreach_set('loop_total', np.full(len(quads), 4))
uv = np.stack([(X + TL / 2) / TL, (Y + TW / 2) / TW], -1).reshape(-1, 2)
uvl = me.uv_layers.new(name='UV'); uvl.data.foreach_set('uv', uv[quads.ravel()].ravel())
me.update(); me.validate()
me.polygons.foreach_set('use_smooth', np.ones(len(quads), bool))
tab = bpy.data.objects.new('tableta', me); sc.collection.objects.link(tab)
pint = bpy.data.materials.new('tableta_color'); pint.use_nodes = True
pn_ = pint.node_tree; bs = pn_.nodes['Principled BSDF']
ia = pn_.nodes.new('ShaderNodeTexImage'); ia.image = bpy.data.images.load('/home/claude/render_color/albedo.png')
ir = pn_.nodes.new('ShaderNodeTexImage'); ir.image = bpy.data.images.load('/home/claude/render_color/rugosidad.png'); ir.image.colorspace_settings.name = 'Non-Color'
hs = pn_.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value = 1.35; hs.inputs['Value'].default_value = 0.78
pn_.links.new(ia.outputs['Color'], hs.inputs['Color']); pn_.links.new(hs.outputs['Color'], bs.inputs['Base Color']); pn_.links.new(ir.outputs['Color'], bs.inputs['Roughness'])
tab.data.materials.append(pint)
_cubo('tableta_base', -TL / 2, -TW / 2, z0, TL / 2, TW / 2, z0 + float(Z.min()) + 0.01, principled('picon_base', (0.035, 0.036, 0.037), 0.9))

# ---------------- suelo, luces, cámara ----------------
_cubo('suelo', -2000, -2000, -2, 2000, 2000, -0.08, suelo_m)
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0, 0, 0, 1)
wn = sc.world.node_tree
bgn = wn.nodes['Background']; bgn.inputs['Color'].default_value = (1.0, 0.97, 0.92, 1); bgn.inputs['Strength'].default_value = 0.12
blk = wn.nodes.new('ShaderNodeBackground'); blk.inputs['Color'].default_value = (0, 0, 0, 1)
lpw = wn.nodes.new('ShaderNodeLightPath'); mxw = wn.nodes.new('ShaderNodeMixShader')
wn.links.new(lpw.outputs['Is Camera Ray'], mxw.inputs['Fac'])
wn.links.new(bgn.outputs[0], mxw.inputs[1]); wn.links.new(blk.outputs[0], mxw.inputs[2])
wn.links.new(mxw.outputs[0], wn.nodes['World Output'].inputs['Surface'])


def luz(nombre, loc, size, power, color=(1, 1, 1), mira=(0, 0, 0)):
    ld = bpy.data.lights.new(nombre, 'AREA'); ld.size = size; ld.energy = power; ld.color = color
    ob = bpy.data.objects.new(nombre, ld); sc.collection.objects.link(ob)
    ob.location = loc
    dvec = np.array(mira) - np.array(loc)
    import mathutils
    ob.rotation_euler = mathutils.Vector(dvec).to_track_quat('-Z', 'Y').to_euler()
    return ob

luz('clave', (-0.25, -0.15, 0.45), 0.35, 9, (1.0, 0.95, 0.88))
luz('relleno', (0.35, -0.40, 0.20), 0.30, 1.6, (0.85, 0.9, 1.0))
luz('contra', (0.10, 0.45, 0.25), 0.25, 6, (1.0, 0.9, 0.75))
ref = luz('reflejo', (-0.30, 0.30, 0.42), 1.0, 2.2, (1, 1, 1))
ref.data.shape = 'RECTANGLE'; ref.data.size = 0.06; ref.data.size_y = 1.2
ref.rotation_euler.rotate_axis('Z', math.radians(45))
recibe = bpy.data.collections.new('recibe_reflejo')
for o in list(sc.collection.objects):
    if o.type in ('MESH', 'FONT') and o.name != 'suelo':
        recibe.objects.link(o)
ref.light_linking.receiver_collection = recibe
luz('cenital', (0.0, 0.0, 0.40), 0.12, 1.2, (1, 1, 1))

cd = bpy.data.cameras.new('cam'); cd.type = 'ORTHO'; cd.ortho_scale = 0.205
cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam)
cam.rotation_euler = (math.radians(54.7356), 0, math.radians(45))
dvec = np.array([0.577, -0.577, 0.577]) * 1.0
cam.location = (dvec[0], dvec[1], dvec[2] + HO / 2 * S)
cd.clip_end = 5
sc.camera = cam

sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 12; sc.cycles.transmission_bounces = 12; sc.cycles.glossy_bounces = 6
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.render.resolution_x, sc.render.resolution_y = RES_X, RES_Y
sc.render.film_transparent = False
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Punchy'
sc.view_settings.exposure = -0.15
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print('OK', OUT)
