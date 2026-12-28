"""The studio all foods are photographed in: one camera, one light, one board, one place for the needle. Blender 5.1.

1 unit is 1 cm. The cut stands upright in the plane y = 0 and looks at the camera (which is at -y); the food goes back from there. The needle lies
half sunk in the cut, on the line through (NEEDLE_MID, z = 0). The board is moved up or down to the lowest place of the food, never the needle."""
import bpy, math, sys, time
import numpy as np
from mathutils import Vector
from shapes import *

W, H = 1200, 640; DOWN = -40 / W   # the camera looks this much lower than its middle: less empty dark above the food
CAM = Vector((0, 0, .42)) + Vector((0, -math.cos(math.radians(16)), math.sin(math.radians(16)))) * 40.6; LOOK = (Vector((0, 0, .42)) - CAM).to_track_quat('-Z', 'Y'); LENS = 85
SLOPE = math.tan(math.radians(3)); MID = -.4; POINT = -4.32; AIR = 6.95; RADIUS = .20
INCH = 8.62 / 3.05   # The steel of the real one is 3.05 inches long from its point to the collar. Its marks and sensors lie here at the same parts of the length
SENSORS = tuple(round(POINT + i * INCH, 3) for i in (.5, 1., 1.5, 2.))   # each at one of the marks
FELT = (-3.92, -1.52, .88, 3.28)   # the places of the cut, from the middle to near the surface, that get the colour of what the four sensors say
SUNK = .06   # how far the middle of the steel lies behind the cut
needle_z = lambda x: SLOPE * (x - MID)


def rays():
    """The place on the cut that every pixel of the picture sees: X and Z in the plane y = 0."""
    u, v = np.meshgrid((np.arange(W) + .5) / W - .5, .5 * H / W + DOWN - (np.arange(H) + .5) / W); r = np.stack([u * 36 / LENS, v * 36 / LENS, -np.ones_like(u)], -1) @ np.array(LOOK.to_matrix()).T; t = -CAM.y / r[..., 1]; return CAM.x + t * r[..., 0], CAM.z + t * r[..., 2]


def seen(x, z, y=0):
    """Where a place is in the picture, as fractions from the left and from the top."""
    p = LOOK.inverted() @ (Vector((x, y, z)) - CAM); return [round(.5 + p.x / -p.z * LENS / 36, 4), round(.5 - (p.y / -p.z * LENS / 36 - DOWN) * W / H, 4)]


def lip(x, z):
    """How the meat presses against the steel: a low uneven bank on both sides (cm towards the camera), the same for every food, because the probe is cut out with it."""
    a = np.abs(z - needle_z(x)); along = smooth(POINT - .5, POINT + .6, x) * smooth(4.1, 3.2, x); side = np.where(z > needle_z(x), 0., 40.); over = smooth(-.1, .5, fbm([x * 1.1 + side, x * 0 + 5], 2, 303))   # in some places nothing, in others it lies over the steel
    return along * np.clip(.012 + .062 * fbm([x * 1.5 + side, z * .6], 3, 301), 0, .055) * np.exp(-((a - .235 + .045 * over) / .080) ** 2) + smooth(.35, .1, np.hypot(x - POINT + .1, z - needle_z(x))) * .02


# ---- nodes, short ----
class Mat:
    def __init__(o, name): o.m = bpy.data.materials.new(name); o.m.use_nodes = True; o.t = o.m.node_tree; o.b = next(n for n in o.t.nodes if n.type == 'BSDF_PRINCIPLED')
    def n(o, kind, out=0, **k):
        x = o.t.nodes.new('ShaderNode' + kind)
        for a, v in k.items():
            if not a.startswith('i_'): setattr(x, a, v)
        for a, v in k.items():
            if not a.startswith('i_'): continue
            q = x.inputs[int(a[2:])] if a[2:].isdigit() else x.inputs[a[2:]]
            if hasattr(v, 'links'): o.t.links.new(v, q)
            else: q.default_value = v
        return x.outputs[out]
    def math(o, op, a, b=0., c=0.): return o.n('Math', operation=op, i_0=a, i_1=b, i_2=c)
    def mul(o, a, b): return o.math('MULTIPLY', a, b)
    def add(o, a, b): return o.math('ADD', a, b)
    def step(o, v, a, b, x=0., y=1.): return o.n('MapRange', interpolation_type='SMOOTHSTEP', i_0=v, i_1=a, i_2=b, i_3=x, i_4=y)
    def mix(o, f, a, b): return o.n('Mix', 2, data_type='RGBA', i_0=f, i_6=a if hasattr(a, 'links') else (*a[:3], 1), i_7=b if hasattr(b, 'links') else (*b[:3], 1))
    def ramp(o, v, stops):
        x = o.t.nodes.new('ShaderNodeValToRGB'); o.t.links.new(v, x.inputs[0]); e = x.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for q, (a, c) in zip(e, stops): q.position = a; q.color = (*c, 1)
        return x.outputs[0]
    def noise(o, v, scale, detail=4., rough=.55, stretch=None):
        if stretch: v = o.n('Mapping', i_Vector=v, i_Scale=stretch)
        return o.n('TexNoise', i_Vector=v, i_Scale=scale, i_Detail=float(detail), i_Roughness=rough)
    def place(o): return o.n('TexCoord', 3)
    def attr(o, name): return o.n('Attribute', 2, attribute_name=name)
    def bump(o, h, distance, strength=1.): return o.n('Bump', i_Strength=strength, i_Distance=distance, i_Height=h)
    def sheet(o, img):
        """A picture from shapes.Sheet, laid on the cut."""
        p = o.n('SeparateXYZ', i_0=o.place()); x = [q for q in p.node.outputs]; s = Sheet; uv = o.n('CombineXYZ', i_0=o.math('DIVIDE', o.math('SUBTRACT', x[0], s.LEFT), s.RIGHT - s.LEFT), i_1=o.math('DIVIDE', o.math('SUBTRACT', x[2], s.LOW), s.HIGH - s.LOW))
        t = o.t.nodes.new('ShaderNodeTexImage'); t.image = img; t.extension = 'EXTEND'; t.interpolation = 'Cubic'; o.t.links.new(uv, t.inputs[0]); return t.outputs[0]
    def set(o, **k):
        for a, v in k.items():
            q = o.b.inputs[a.replace('_', ' ')]
            if hasattr(v, 'links'): o.t.links.new(v, q)
            else: q.default_value = v if not (isinstance(v, tuple) and len(v) == 3 and q.type == 'RGBA') else (*v, 1)
        return o
    def glow(o, v): o.t.links.new(o.n('Emission', i_0=v), next(n for n in o.t.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0]); return o


def image(name, a):
    a = np.asarray(a, F); a = a if a.ndim == 3 else np.stack([a] * 3, -1); h, w = a.shape[:2]; i = bpy.data.images.new(name, w, h, float_buffer=True); i.colorspace_settings.name = 'Non-Color'
    i.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1), F)], -1)[::-1].ravel()); i.pack(); return i


def mesh(name, v, f, mat, smooth_=True, **attrs):
    m = bpy.data.meshes.new(name); v = np.asarray(v, F); f = np.asarray(f, np.int32); m.vertices.add(len(v)); m.vertices.foreach_set('co', v.ravel()); k = f.shape[1]; m.loops.add(f.size); m.loops.foreach_set('vertex_index', f.ravel()); m.polygons.add(len(f)); m.polygons.foreach_set('loop_start', np.arange(0, f.size, k)); m.polygons.foreach_set('loop_total', np.full(len(f), k))
    m.update(calc_edges=True); m.polygons.foreach_set('use_smooth', [smooth_] * len(f))
    for a, x in attrs.items(): m.attributes.new(a, 'FLOAT', 'POINT').data.foreach_set('value', np.asarray(x, F))
    o = bpy.data.objects.new(name, m); bpy.context.scene.collection.objects.link(o); m.materials.append(mat.m if mat else None); return o


def rows(n, r, closed=True):
    """Faces of r rows with n points each."""
    i, k = np.meshgrid(np.arange(n if closed else n - 1), np.arange(r - 1)); j = (i + 1) % n; return np.stack([k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i], -1).reshape(-1, 4)


def turned(name, pts, mat, at=0., y=0., n=96):
    """A round part along the needle from (place, radius) pairs."""
    a = np.arange(n) * 2 * np.pi / n; v = np.array([[(x, r * math.cos(t), r * math.sin(t)) for t in a] for x, r in pts]).reshape(-1, 3); o = mesh(name, v, rows(n, len(pts)), mat); o.rotation_euler = (0, -math.atan(SLOPE), 0); o.location = (MID, y, 0); return o


def lathe(pts, n=10):
    """Rounds the corners of a profile."""
    P = np.array(pts, float); out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        k = min(np.hypot(*(b - a)), np.hypot(*(c - b))) * .45; p, q = b + (a - b) / np.hypot(*(a - b)) * k, b + (c - b) / np.hypot(*(c - b)) * k; u = np.linspace(0, 1, n)[:, None]; out.extend((1 - u) ** 2 * p + 2 * u * (1 - u) * b + u * u * q)
    return np.array([*out, P[-1]])


# ---- the studio ----
def start(full, wide=W):
    """wide: how many pixels a full picture is wide."""
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'METAL'; p.get_devices()
    for d in p.devices: d.use = d.type == 'METAL'
    c.device = 'GPU'; c.samples = 1024 if full else 96; c.use_adaptive_sampling = True; c.adaptive_threshold = .008 if full else .03; c.use_denoising = True; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; c.denoising_prefilter = 'ACCURATE'; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = True; c.max_bounces = 8; c.sample_clamp_indirect = 6; c.caustics_reflective = c.caustics_refractive = False
    r = s.render; r.resolution_x, r.resolution_y = W, H; r.resolution_percentage = round(100 * wide / W) if full else 50; r.threads_mode = 'FIXED'; r.threads = 8; s.view_settings.view_transform = 'Raw'; r.use_persistent_data = True
    i = r.image_settings; i.media_type = 'IMAGE'; i.file_format = 'OPEN_EXR'; i.color_mode = 'RGBA'; i.color_depth = '16'
    k = bpy.data.cameras.new('c'); k.lens = LENS; o = bpy.data.objects.new('c', k); s.collection.objects.link(o); o.location = CAM; o.rotation_euler = LOOK.to_euler(); s.camera = o; k.dof.use_dof = True; k.dof.focus_distance = 40.0; k.dof.aperture_fstop = .110; k.shift_y = DOWN; k.clip_end = 1000
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.8, .9, 1, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .035; w.cycles_visibility.camera = False
    return s


def light(at, size, power, color=(1, 1, 1), to=(-1, 0, 0), name='l'):
    l = bpy.data.lights.new(name, 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = size; l.energy = power; l.color = color; o = bpy.data.objects.new(name, l); bpy.context.scene.collection.objects.link(o); o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); return o


def lights():
    """A large window at the upper left, slightly in front, which rakes over the cut; one behind for the edge of the crust; a card in front."""
    light((-17, -11, 14), (10, 8), 6000, (1, .95, .88), (-3, 0, 0), 'key'); light((1, 19, 20), (22, 2.5), 420, (1, .87, .74), (-1, 3, 1.5), 'rim'); light((-5, -24, 6), (12, 4), 420, (1, .97, .93), (-2, 0, 0), 'card')


def board(z, wet=None, bright=False, juice=(.034, .0042, .0026)):
    """Dark walnut, oiled. wet: how thick the juice stands (0 to 1), as a function of the place (numpy), or nothing. Far behind the food a faint glow, so that its outline stands out."""
    g = Mat('board'); p = g.place(); at = g.n('SeparateXYZ', i_0=p).node.outputs; bent = g.n('CombineXYZ', i_0=at[0], i_1=g.add(at[1], g.mul(g.noise(p, .16, 2), 2.4)), i_2=at[2])
    w = g.noise(bent, .9, 10, .68, (.07, 1.5, 1.)); ring = g.noise(bent, 1., 2, .5, (.02, 1.1, 1.)); pore = g.noise(p, 9., 5, .72, (.075, .75, 1.)); fine = g.noise(p, 1.6, 6); hole = g.step(pore, .60, .70)
    col = g.ramp(g.add(g.mul(w, .55), g.mul(ring, .45)), [(.36, (.009, .0045, .0025)), (.47, (.024, .0122, .0066)), (.53, (.036, .0188, .0102)), (.64, (.060, .033, .0180))]); col = g.mix(g.mul(hole, .75), col, (.006, .003, .002));
    lines = g.noise(bent, 5., 4, .62, (.022, 1., 1.)); k = g.step(lines, .34, .64, .40, 1.35); col = g.n('Mix', 2, data_type='RGBA', blend_type='MULTIPLY', i_0=1., i_6=col, i_7=g.n('CombineColor', i_0=k, i_1=k, i_2=k))   # the fine grain, which keeps its edge even at this flat angle
    # old marks of the knife: thin straight lines in a few directions, broken off
    marks = 0.
    for k, (turn, gap) in enumerate(((74, .55), (101, .40), (58, .33))):
        a = math.radians(turn); line = g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', g.add(g.mul(g.add(g.mul(at[0], math.sin(a)), g.mul(at[1], -math.cos(a))), gap), g.mul(g.noise(p, .25, 1), .5))), .5)); there = g.step(g.noise(p, .55, 2, .5, (1., 1., 1. + k)), .55, .60); marks = g.math('MAXIMUM', marks, g.mul(g.step(line, 0., g.mul(g.noise(p, 1.3, 2), .050 * gap), 1., 0.), there))
    col = g.mix(g.mul(marks, .8), col, (.075, .043, .026)); rough = g.add(g.step(fine, .35, .7, .26, .42), g.step(lines, .35, .62, .16, 0.)); normal = g.bump(g.add(g.add(g.mul(w, .3), g.mul(hole, -1.)), g.mul(marks, -1.2)), .025, .6)
    if wet is not None:
        n = 1600; x = np.linspace(-11, 9, n); y = np.linspace(-6, 3, n // 2); X, Y = [v.astype(F) for v in np.meshgrid(x, y)]; t = wet(X, Y); img = image('wet', np.stack([np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1)), smooth(.01, .10, t), t], -1)[::-1]); uv = g.n('CombineXYZ', i_0=g.math('DIVIDE', g.add(at[0], 11.), 20.), i_1=g.math('DIVIDE', g.add(at[1], 6.), 9.))
        t = g.t.nodes.new('ShaderNodeTexImage'); t.image = img; t.extension = 'EXTEND'; t.interpolation = 'Cubic'; g.t.links.new(uv, t.inputs[0]); j = g.n('SeparateColor', i_0=t.outputs[0]).node.outputs; on = j[1]; col = g.mix(g.mul(on, g.step(j[2], 0., .95, .16, .86)), col, juice); rough = g.n('Mix', 0, data_type='FLOAT', i_0=on, i_2=rough, i_3=.035)
        normal = g.n('Bump', i_Strength=1., i_Distance=.075, i_Height=j[0], i_Normal=g.n('Mix', 1, data_type='VECTOR', i_0=on, i_4=normal, i_5=g.n('NewGeometry', 1)))
    if bright: k = g.step(g.add(g.mul(w, .55), g.mul(ring, .45)), .38, .60, .35, 1.7); col = g.n('Mix', 2, data_type='RGBA', blend_type='MULTIPLY', i_0=1., i_6=g.mix(.45, col, (.10, .048, .024)), i_7=g.n('CombineColor', i_0=k, i_1=k, i_2=k))
    reach = g.add(g.mul(g.noise(p, .30, 3), .5), -.25); far = g.n('VectorMath', 1, operation='LENGTH', i_0=g.n('CombineXYZ', i_0=g.math('DIVIDE', g.add(at[0], 1. if bright else 3.5), 12. if bright else 13.), i_1=g.math('DIVIDE', g.add(at[1], -1.2 if bright else -.5), 9. if bright else 8.5)))
    lit = g.step(g.add(far, reach), .0 if bright else .15, 1.0 if bright else 1.05, 1. if bright else .72, .02 if bright else .03)   # the window reaches only a part of the board: it falls off to the right and to the front
    near = g.step(at[1], 2., 34. if bright else 14., 1., 0.)   # the kitchen behind is dark
    if not bright: d = g.n('VectorMath', 1, operation='LENGTH', i_0=g.n('CombineXYZ', i_0=g.math('DIVIDE', g.add(at[0], 1.), 13.), i_1=g.math('DIVIDE', g.add(at[1], -17.), 15.))); g.set(Emission_Color=(.0105, .0088, .0078), Emission_Strength=g.step(d, .1, 1.05, 1., 0.))
    g.set(Base_Color=g.mix(g.mul(near, lit), (0, 0, 0), col), Roughness=rough, Normal=normal, Specular_IOR_Level=g.mul(g.mul(near, .36), g.add(g.mul(lit, 1. if bright else .8), 0. if bright else .2))); o = mesh('board', [(-90, -60, z), (90, -60, z), (90, 90, z), (-90, 90, z)], [(0, 1, 2, 3)], g, False)
    # the light behind is for the crust alone: on the board it would be a white patch
    for l in bpy.context.scene.objects:
        if l.name.startswith('rim'):
            c = bpy.data.collections.new('not the rim'); c.objects.link(o); l.light_linking.receiver_collection = c; c.collection_objects[0].light_linking.link_state = 'EXCLUDE'


def marks():
    """Fine engraved lines at 0.5, 1, 1.5 and 2 inches from the point, and a black band at 2.5: so deep it has to go in. Measured in the maker's side view."""
    return [(POINT + i * INCH / 2, .011) for i in (1, 2, 3, 4)], (POINT + 2.5 * INCH, .060)


def needle(color=None, camera=True):
    """The probe. Without a colour it is only there for its shadow."""
    st = Mat('steel'); p = st.place(); st.set(Base_Color=(.78, .765, .74), Metallic=1., Roughness=st.step(st.noise(p, 3., 3, .5, (.5, 30., 30.)), .3, .7, .13, .22), Normal=st.bump(st.noise(p, 30., 2, .5, (30., 1., 1.)), .004, .25))
    ce = Mat('ceramic'); ce.set(Base_Color=color or (.02, .02, .02), Roughness=.34, Coat_Weight=.55, Coat_Roughness=.07, Specular_IOR_Level=.5, Normal=ce.bump(ce.noise(ce.place(), 3.), .01, .2))
    x = lambda v: v - MID; r = RADIUS; y = SUNK
    along = st.n('SeparateXYZ', i_0=p).node.outputs[0]; near = lambda at, half, soft: st.step(st.math('ABSOLUTE', st.add(along, -x(at))), half, half + soft, 1., 0.); lines, (band, wide) = marks()
    line = near(*lines[0], .008)
    for one in lines[1:]: line = st.math('MAXIMUM', line, near(*one, .008))
    ring = near(band, wide, .006); steel = next(n for n in st.t.nodes if n.type == 'BSDF_PRINCIPLED').inputs; rough = steel['Roughness'].links[0].from_socket
    st.set(Base_Color=st.mix(ring, st.mix(st.mul(line, .93), (.78, .765, .74), (.03, .028, .026)), (.012, .012, .013)), Metallic=st.add(1., st.mul(ring, -1.)), Roughness=st.add(rough, st.add(st.mul(line, .30), st.mul(ring, .22))))
    parts = [turned('needle', np.r_[lathe([(x(POINT), 0), (x(POINT) + .03, r * .16), (x(POINT) + .30, r * .78), (x(POINT) + .75, r), (x(4.3), r)]), [(x(4.5), r)]], st, y=y),
             turned('collar', lathe([(x(4.30), r), (x(4.32), .27), (x(4.36), .30), (x(4.54), .30), (x(4.58), .28), (x(4.60), .25), (x(4.62), .25)], 6), st, y=y),
             turned('end', lathe([(x(4.60), .24), (x(4.61), .285), (x(4.66), .295), (x(5.25), .285), (x(5.75), .30), (x(6.15), .345), (x(6.50), .385), (x(6.80), .40), (x(7.60), .40), (x(7.70), .392), (x(7.745), .35), (x(7.755), .30), (x(7.756), 0)]), ce, y=y)]
    for o in parts: o.visible_camera = camera
    return parts


def shot(path, seen_by=None):
    s = bpy.context.scene; s.render.filepath = path; t = time.time(); bpy.ops.render.render(write_still=True); print('INFO', path.split('/')[-1], round(time.time() - t, 1), 's', flush=True)


def flat(on):
    """For masks: no light, no blur by the denoiser, few samples."""
    s = bpy.context.scene; s.cycles.use_denoising = not on; s.cycles.samples = 48 if on else s.cycles.samples; s.world.node_tree.nodes['Background'].inputs[1].default_value = 0 if on else .035
    for o in s.objects:
        if o.type == 'LIGHT': o.hide_render = on
