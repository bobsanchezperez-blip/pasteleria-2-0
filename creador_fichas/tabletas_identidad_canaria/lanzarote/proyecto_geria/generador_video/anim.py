"""Animación de cierre del anuncio: la caja se pliega alrededor de la tableta La Geria.
Uso: python3 anim.py -- ANCHO ALTO MUESTRAS F0 F1 CARPETA"""
import sys, math
args = sys.argv[sys.argv.index('--') + 1:]
W_, H_, SAMP, F0, F1, CARPETA = int(args[0]), int(args[1]), int(args[2]), int(args[3]), int(args[4]), args[5]
sys.argv = [sys.argv[0], '--', str(W_), str(H_), str(SAMP), '/tmp/nada.png']
exec(open('/home/claude/render_caja/base_escena.py').read())
import mathutils

# --- quitar la caja maciza y montar los paneles por separado ---
bpy.data.objects.remove(bpy.data.objects['caja'], do_unlink=True)
def panel(nombre, x0, y0, z0, x1, y1, z1):
    ob = _cubo(nombre, x0, y0, z0, x1, y1, z1, cartulina)
    m = ob.modifiers.new('bisel', 'BEVEL'); m.width = 0.2 * S; m.segments = 2
    return ob
base = panel('base', -LO / 2, -WO / 2, 0, LO / 2, WO / 2, B)
frontal = panel('frontal', -LO / 2, -WO / 2, B, LO / 2, -WO / 2 + B, HO - B)
trasera = panel('trasera', -LO / 2, WO / 2 - B, B, LO / 2, WO / 2, HO - B)
ext_d = panel('ext_d', LO / 2 - B, -WO / 2 + B, B, LO / 2, WO / 2 - B, HO - B)
ext_i = panel('ext_i', -LO / 2, -WO / 2 + B, B, -LO / 2 + B, WO / 2 - B, HO - B)
tapa = panel('tapa', -LO / 2, -WO / 2, HO - B, LO / 2, WO / 2, HO)
tapa.modifiers.clear()
restar(tapa, prisma('vent', rrect(WL, WW, 3), HO - 2, HO + 1))
lengua = panel('lengueta', -LO / 2 + 1.5, -WO / 2 + B, HO - B - 12, LO / 2 - 1.5, -WO / 2 + 2 * B, HO - B)

textos = {o.data.body: o for o in bpy.data.objects if o.type == 'FONT'}
nombre_txt = textos['LA GERIA  ·  LANZAROTE']
firma = textos['by Bobmoulds']


def empty(nombre, loc, padre=None):
    e = bpy.data.objects.new(nombre, None); sc.collection.objects.link(e)
    e.location = [v * S for v in loc]
    if padre:
        bpy.context.view_layer.update()
        e.parent = padre; e.matrix_parent_inverse = padre.matrix_world.inverted()
    return e

def colgar(hijos, e):
    bpy.context.view_layer.update()
    for h in hijos:
        mw = h.matrix_world.copy()
        h.parent = e
        h.matrix_parent_inverse = e.matrix_world.inverted()

eF = empty('eF', (0, -WO / 2, 0)); colgar([frontal, nombre_txt], eF)
eB = empty('eB', (0, WO / 2, 0)); colgar([trasera], eB)
eD = empty('eD', (LO / 2, 0, 0)); colgar([ext_d], eD)
eI = empty('eI', (-LO / 2, 0, 0)); colgar([ext_i], eI)
eT = empty('eT', (0, WO / 2, HO), eB); colgar([tapa, bpy.data.objects['lamina_pet'], bpy.data.objects['filete'], firma], eT)
eL = empty('eL', (0, -WO / 2 + B, HO - B), eT); colgar([lengua], eL)
eS = empty('eS', (LO / 2, 0, HO / 2)); colgar([bpy.data.objects[n] for n in ('sello_canto', 'sello_sup', 'sello_inf')], eS)
# la luz de reflejo también debe iluminar los paneles nuevos
rec = bpy.data.collections['recibe_reflejo']
for o in (base, frontal, trasera, ext_d, ext_i, tapa, lengua):
    rec.objects.link(o)
# el suelo no recibe luz directa: así el fondo queda negro y solo refleja la caja
for o in sc.collection.objects:
    if o.type == 'LIGHT':
        o.light_linking.receiver_collection = rec


def key(ob, f, rot=None, loc=None, eje=0):
    if rot is not None:
        r = list(ob.rotation_euler); r[eje] = math.radians(rot); ob.rotation_euler = r
        ob.keyframe_insert('rotation_euler', frame=f)
    if loc is not None:
        ob.location = loc; ob.keyframe_insert('location', frame=f)

# paredes: planas -> verticales
for e, eje, plano, a, b in ((eD, 1, 90, 14, 44), (eI, 1, -90, 14, 44), (eF, 0, 90, 26, 56), (eB, 0, -90, 26, 56)):
    key(e, 1, plano, eje=eje); key(e, a, plano, eje=eje); key(e, b, 0, eje=eje)
# tapa: en línea con la trasera -> cerrada; lengüeta se dobla hacia dentro
key(eT, 1, -90); key(eT, 60, -90); key(eT, 94, 0)
key(eL, 1, -90); key(eL, 72, -90); key(eL, 92, 0)
# precinto: entra desde fuera y se asienta
p0 = eS.location.copy()
off = p0 + mathutils.Vector((14 * S, 0, 0))
eS.scale = (0, 0, 0); eS.keyframe_insert('scale', frame=1); eS.keyframe_insert('scale', frame=98)
eS.scale = (1, 1, 1); eS.keyframe_insert('scale', frame=108)
key(eS, 1, loc=off); key(eS, 100, loc=off); key(eS, 116, loc=p0)
for e in (eF, eB, eD, eI, eT, eL, eS):
    for fc in e.animation_data.action.fcurves if hasattr(e.animation_data.action, 'fcurves') else []:
        for kp in fc.keyframe_points:
            kp.interpolation = 'BEZIER'; kp.easing = 'AUTO'

# --- cámara ortográfica que pasa de casi cenital a isométrica ---
cd = bpy.data.cameras.new('cam'); cd.type = 'ORTHO'; cd.sensor_fit = 'HORIZONTAL'; cd.clip_end = 5
cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam); sc.camera = cam
diana = empty('diana', (0, 0, 0))
tc = cam.constraints.new('TRACK_TO'); tc.target = diana; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'

def pos_cam(az, el, dist=1.0):
    a, e = math.radians(az), math.radians(el)
    return mathutils.Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * dist

for f, az, el, esc, tgt in ((1, -62, 66, 0.300, (0, 28, 0)), (60, -52, 50, 0.255, (0, 12, 4)), (135, -45, 35.26, 0.205, (0, 0, HO / 2))):
    t = mathutils.Vector([v * S for v in tgt])
    diana.location = t; diana.keyframe_insert('location', frame=f)
    cam.location = t + pos_cam(az, el); cam.keyframe_insert('location', frame=f)
    cd.ortho_scale = esc; cd.keyframe_insert('ortho_scale', frame=f)

sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
sc.cycles.samples = SAMP; sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8; sc.cycles.transmission_bounces = 8; sc.cycles.glossy_bounces = 4
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
sc.render.resolution_x, sc.render.resolution_y = W_, H_
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.render.image_settings.file_format = 'PNG'
sc.frame_start, sc.frame_end = F0, F1
sc.render.filepath = CARPETA + '/c_'
sc.render.use_persistent_data = True
bpy.ops.render.render(animation=True)
print('OK')
