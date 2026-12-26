"""The two probes, alone and cut out, for all foods the same; and both lying on the board, for the page without a cook."""
from studio import *
from mathutils import Matrix
import body

COLORS = {'black': (.018, .018, .020), 'yellow': (.86, .47, .022)}   # yellow is #f2c230 as it looks in this light


def photograph(out, full, only=None):
    if not only or 'idle' in only: idle(out, full)
    for name, color in COLORS.items():
        if only and name not in only: continue
        s = start(full); s.render.film_transparent = True; lights(); parts = needle(color)
        # What the steel sees: the dark kitchen, a white card that runs along above it and the cut. The cut is black here and hides what lies in it, as far as the collar
        x = np.linspace(-8, 4.31, 900); z = np.linspace(-2.4, 2.6, 500); X, Z = np.meshgrid(x, z); black = plain('cut', (0, 0, 0), 1.); cut = mesh('cut', np.stack([X, -lip(X, Z), Z], -1).reshape(-1, 3), rows(900, 500, False), black); cut.is_holdout = True
        table = mesh('table', [(-40, -40, -2.45), (40, -40, -2.45), (40, 30, -2.45), (-40, 30, -2.45)], [(0, 1, 2, 3)], plain('table', (.02, .012, .008), .4)); table.visible_camera = False
        light((0, -9, 13), (34, 3.2), 1500, (1, .985, .96), (0, 0, 0), 'long card'); light((0, 12, 9), (30, 2), 700, (1, .93, .86), (3, 0, 0), 'edge')
        shot(f'{out}/{name}.exr')
        # and how much of the cut it shows, as grey: the page gives it the colour the meat has at that moment. A little juice is smeared on the point
        for o in list(s.objects):
            if o.type == 'LIGHT': bpy.data.objects.remove(o)
        s.world.node_tree.nodes['Background'].inputs[1].default_value = 0; g = Mat('shine'); q = g.step(g.noise(g.place(), 2.2, 6, .7, (1., .2, 2.2)), .3, .7, .35, 1.65); g.glow(g.n('CombineColor', i_0=q, i_1=q, i_2=q)); cut.data.materials[0] = g.m; table.hide_render = True
        steel = parts[0].data.materials[0].node_tree; m = Mat('smear'); m.m = parts[0].data.materials[0]; m.t = steel; p = m.place(); on = m.mul(m.step(m.noise(p, 1.5, 6, .72, (1., 2.5, 2.5)), .50, .66), m.step(m.n('SeparateXYZ', i_0=p).node.outputs[0], POINT - MID + .2, POINT - MID + 3.2, 1., 0.)); bs = next(n for n in steel.nodes if n.type == 'BSDF_PRINCIPLED'); bs.inputs['Emission Color'].default_value = (1, 1, 1, 1); steel.links.new(m.mul(on, .30), bs.inputs['Emission Strength'])
        shot(f'{out}/{name}-cut.exr')


def idle(out, full):
    """Both on the board, 1 behind and 2 in front, with a few peppercorns: the light comes low from behind and draws the wood."""
    s = start(full); z = -1.25; g = board(z, None, True); s.camera.data.dof.aperture_fstop = .075; s.camera.location = Vector((0, 0, .1)) + (CAM - Vector((0, 0, .42))) * 1.17; s.camera.data.dof.focus_distance = 47
    light((-13, 5, 14), (10, 6), 3000, (1, .93, .84), (-1, 0, -1), 'window'); light((-14, -14, 13), (9, 7), 1500, (1, .96, .91), (0, 0, -1), 'key'); light((10, 9, 15), (8, 4), 900, (1, .86, .72), (3, 0, -1), 'warm'); light((0, -16, 9), (30, 3), 420, (1, .98, .95), (0, 0, -1), 'card')
    for color, (x, y, turn) in (('black', (.35, 2.3, 7)), ('yellow', (-.45, -1.0, -5))):
        parts = needle(COLORS[color]); lie = math.atan((.40 - RADIUS * .3) / 11.2); m = Matrix.Translation((x, y, z + .405)) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Translation((4.9, 0, 0)) @ Matrix.Rotation(-lie, 4, 'Y') @ Matrix.Translation((-4.9 - .4, 0, 0))
        for o in parts: o.matrix_world = m
    r = np.random.default_rng(8); n = 60; at = np.stack([r.normal(-4.2, 2.6, n), r.normal(.6, 1.5, n), np.full(n, z + .05)], 1); body.scatter(at, 40, .042, body.plain('pepper', (.016, .010, .007), .5), 3); body.scatter(at + [.6, -.3, -.02], 70, .028, body.plain('salt', (.75, .72, .68), .25, Transmission_Weight=.5), 4)
    shot(f'{out}/idle.exr')


def plain(name, color, rough): g = Mat(name); g.set(Base_Color=color, Roughness=rough); return g
