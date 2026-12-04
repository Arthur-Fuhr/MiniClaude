"""Procura partes que precisariam de suporte nos STL (ja na posicao de impressao).

uso: python checar_suporte.py stl/miniclaude-capa.stl [angulo=45]

Marca todo triangulo virado pra baixo com mais de `angulo` graus a partir da
vertical que nao esteja na mesa, junta os vizinhos em regioes e lista cada
regiao com o tamanho e a altura. Regioes pequenas (< 1 mm2) e pontes curtas
costumam imprimir sem suporte; o resto precisa de atencao.
"""
import sys
import struct
import math
import collections
import numpy as np


def load(path):
    d = open(path, "rb").read()
    n = struct.unpack("<I", d[80:84])[0]
    a = np.frombuffer(d[84:84 + n * 50], dtype=np.dtype([("n", "<3f4"), ("v", "<9f4"), ("x", "<u2")]))
    return a["v"].reshape(-1, 3, 3).astype(np.float64)


def main():
    tris = load(sys.argv[1])
    ang = float(sys.argv[2]) if len(sys.argv) > 2 else 45.0
    nrm = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    area = np.linalg.norm(nrm, axis=1) / 2
    nz = nrm[:, 2] / np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)
    zmin = tris[:, :, 2].min(axis=1)
    bad = (nz < -math.sin(math.radians(ang))) & (zmin > 0.05) & (area > 1e-6)
    idx = np.nonzero(bad)[0]
    # junta triangulos que dividem vertice
    key = np.round(tris[idx].reshape(-1, 3), 3)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1, 3)
    parent = list(range(len(idx)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    by_v = collections.defaultdict(list)
    for t, vs in enumerate(inv):
        for v in vs:
            by_v[v].append(t)
    for ts in by_v.values():
        for t in ts[1:]:
            a, b = find(ts[0]), find(t)
            if a != b:
                parent[a] = b
    groups = collections.defaultdict(list)
    for t in range(len(idx)):
        groups[find(t)].append(idx[t])
    rows = []
    for g in groups.values():
        p = tris[g].reshape(-1, 3)
        rows.append((area[g].sum(), p.min(0), p.max(0), nz[g].min()))
    rows.sort(key=lambda r: -r[0])
    print("%s: %d regioes com balanco > %.0f graus" % (sys.argv[1], len(rows), ang))
    for ar, mn, mx, worst in rows:
        if ar < 0.05:
            continue
        print("  area %6.2f mm2  x %6.1f..%6.1f  y %6.1f..%6.1f  z %5.1f..%5.1f  pior %3.0f graus" % (
            ar, mn[0], mx[0], mn[1], mx[1], mn[2], mx[2], math.degrees(math.asin(min(1, -worst)))))


main()
