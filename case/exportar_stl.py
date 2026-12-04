# Exporta STL binario das pecas do MiniClaude (rodar no Rhino depois do gerar_caixa.py).
# Defina antes de rodar:
#   OUT_DIR = pasta de saida
#   MODE = "print"   -> Capa/Base/Tecla ja deitadas na posicao de impressao
#          "preview" -> todos os objetos na posicao montada (para imagens)
import os
import math
import struct
import Rhino
import Rhino.Geometry as G
import scriptcontext as sc


def mesh_of(brep):
    # malha fina: desvio maximo de 0,005 mm da superficie e no maximo 2 graus
    # entre triangulos, pra curvas e quinas arredondadas sairem lisas
    mp = G.MeshingParameters()
    mp.Tolerance = 0.005
    mp.RelativeTolerance = 0.0
    mp.RefineAngle = math.radians(2.0)
    mp.MinimumEdgeLength = 0.0001
    mp.GridAspectRatio = 0
    mp.RefineGrid = True
    mp.SimplePlanes = True
    mp.JaggedSeams = False
    mp.ClosedObjectPostProcess = True               # costura as emendas: malha fechada
    m = G.Mesh()
    for part in G.Mesh.CreateFromBrep(brep, mp):
        m.Append(part)
    m.Faces.ConvertQuadsToTriangles()
    m.Vertices.CombineIdentical(True, True)
    if not m.IsClosed:
        m.HealNakedEdges(0.02)
    m.Compact()
    m.FaceNormals.ComputeFaceNormals()
    return m


def write_stl(path, m):
    f = open(path, "wb")
    f.write(b"MiniClaude".ljust(80, b" "))
    f.write(struct.pack("<I", m.Faces.Count))
    for i in range(m.Faces.Count):
        fc = m.Faces[i]
        n = m.FaceNormals[i]
        a, b, c = m.Vertices[fc.A], m.Vertices[fc.B], m.Vertices[fc.C]
        f.write(struct.pack("<12fH", n.X, n.Y, n.Z, a.X, a.Y, a.Z, b.X, b.Y, b.Z, c.X, c.Y, c.Z, 0))
    f.close()


def objs_on(path):
    idx = sc.doc.Layers.FindByFullPath(path, -1)
    if idx < 0:
        return []
    return list(sc.doc.Objects.FindByLayer(sc.doc.Layers[idx]) or [])


def flip_to_bed(b, flip):
    b = b.DuplicateBrep()
    if flip:
        b.Transform(G.Transform.Rotation(math.pi, G.Vector3d(1, 0, 0), G.Point3d.Origin))
    bb = b.GetBoundingBox(True)
    c = bb.Center
    b.Translate(G.Vector3d(-c.X, -c.Y, -bb.Min.Z))
    return b


if not os.path.isdir(OUT_DIR):
    os.makedirs(OUT_DIR)
report = {}
if MODE == "print":
    for nm, flip in (("Capa", True), ("Base", False), ("Tecla", False)):
        for o in objs_on("Imprimir::" + nm):
            b = o.Geometry.DuplicateBrep()
            if nm == "Tecla":
                # a tecla aponta pra +X; fica em pe com a ponta arredondada pra cima
                # (o furo do pino fica na mesa)
                b.Transform(G.Transform.Rotation(-math.pi / 2, G.Vector3d(0, 1, 0), G.Point3d.Origin))
            b = flip_to_bed(b, flip)
            m = mesh_of(b)
            p = os.path.join(OUT_DIR, "miniclaude-" + nm.lower() + ".stl")
            write_stl(p, m)
            bb = b.GetBoundingBox(True)
            report[nm] = (m.Faces.Count, m.IsClosed, [round(bb.Max.X - bb.Min.X, 1), round(bb.Max.Y - bb.Min.Y, 1), round(bb.Max.Z - bb.Min.Z, 1)])
else:
    lines = []
    for o in sc.doc.Objects:
        if o.ObjectType != Rhino.DocObjects.ObjectType.Brep:
            continue
        ly = sc.doc.Layers[o.Attributes.LayerIndex]
        col = ly.Color
        fn = (ly.FullPath.replace("::", "_") + "_" + str(o.Id)[:8] + ".stl")
        write_stl(os.path.join(OUT_DIR, fn), mesh_of(o.Geometry))
        lines.append("%s;%s;%d,%d,%d" % (fn, ly.FullPath, col.R, col.G, col.B))
    f = open(os.path.join(OUT_DIR, "index.txt"), "w")
    f.write("\n".join(lines))
    f.close()
    report["arquivos"] = len(lines)
print(report)
