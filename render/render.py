"""blender -b --factory-startup -P render.py -- <food|probes> [final] [out=folder] [only=base,light,...]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
a = sys.argv[sys.argv.index('--') + 1:]; opt = dict(x.split('=') for x in a if '=' in x); out = opt.get('out', '/tmp/cook-render') + '/' + a[0]; only = opt.get('only', '').split(',') if 'only' in opt else None

# where the camera sees the cut and the needle, for pack.py
import json, numpy as np, studio as st
os.makedirs(os.path.dirname(out), exist_ok=True); X, Z = st.rays(); np.savez_compressed(os.path.dirname(out) + '/view.npz', X=X.astype('f'), Z=Z.astype('f')); spot = lambda x: dict(at=[st.seen(x, st.needle_z(x), st.SUNK - st.RADIUS)[0], round(st.seen(x, st.needle_z(x), st.SUNK - st.RADIUS)[1] - .004, 4)], px=[st.seen(x, st.needle_z(x))[0] * st.W, st.seen(x, st.needle_z(x))[1] * st.H])
json.dump(dict(tips=[spot(x) for x in st.SENSORS], felt=[spot(x) for x in st.FELT], air=spot(st.AIR)), open(os.path.dirname(out) + '/view.json', 'w'))
if a[0] == 'probes': import probes; probes.photograph(out, 'final' in a, only)
else: import body; body.photograph(a[0], out, 'final' in a, only)
