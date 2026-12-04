# Gera a caixa do MiniClaude no Rhino 8 (RhinoCommon). Tudo em milimetros.
#
# Versao 3:
#   - ESP32 de pinos pra cima (placa virada, chips pra baixo), deitado no
#     fundo, USB saindo por tras. Espaco por cima para os jumpers DuPont.
#   - Tela acima do ESP32, na frente inclinada (ANG graus). Entra deslizando
#     num trilho por baixo e bate num batente em cima; o ESP32 segura embaixo.
#   - Botao na lateral direita, bem perto da tela: entra num bolso por
#     dentro e trava com clique; o pino sai pela parede e leva a capinha.
#   - LED no teto, atras de uma parede fina. Buzzer solto nos fios, o som
#     sai pelas fendas da lateral esquerda.
#
# Pecas impressas:
#   Capa  - a caixa (frente, laterais, fundo e teto), aberta embaixo.
#   Base  - o piso com os apoios do ESP32. Fecha a capa com um clique.
#   Tecla - capinha do botao, encaixa por pressao no pino da tecla 12x12.
#
# Eixos: X = largura (direita = +X), Y = profundidade (frente em Y=0,
# fundo em +Y), Z = altura. Para ajustar uma medida, mude as constantes e
# rode de novo: o script apaga e recria os objetos das camadas dele.
import math
import System
import Rhino
import Rhino.Geometry as G
import scriptcontext as sc
from System.Collections.Generic import List

TOL = 0.01

# ---------------- pecas (medidas) ----------------
ESP_W, ESP_L, ESP_PCB = 28.5, 51.8, 1.6       # ESP32 DevKit (medido)
ESP_EMB = 3.4                                  # o que fica embaixo da placa virada (modulo/USB)
HDR_H, PIN_H, DUP_H = 2.5, 8.5, 14.0           # plastico da barra, pino, conector DuPont
OLED_W, OLED_H = 25.0, 27.0                    # placa da tela (medido)
OLED_PCB, OLED_GLASS = 1.2, 1.7
OLED_FURO = 2.0                                # centro dos furos a 2 mm das bordas
WIN_W, WIN_H, WIN_DV = 23.0, 13.0, 2.5         # janela da tela e deslocamento p/ cima
SW = 12.0                                      # tecla tatil 12x12
SW_TOT = 7.3                                   # altura total (corpo + pino)
SW_BODY = 4.0                                  # altura so do corpo
STEM_D = 7.0                                   # diametro do pino redondo da tecla
CAP_D = 10.0                                   # diametro da capinha da tecla
BUZ_D, BUZ_H = 12.0, 8.5
LED_D, LED_FL_D, LED_TOT = 5.0, 5.8, 8.6       # LED 5 mm: corpo, aba, altura total

# ---------------- caixa ----------------
ANG = 12.0                 # inclinacao da frente (graus)
T = 2.0                    # parede
LID = 2.0                  # espessura do piso (base)
CLR = 0.3                  # folga base <-> capa
R_EDGE = 3.5               # arredondamento das quinas
WIN_LED_T = 0.6            # parede fina por cima do LED
IW = 34.0                  # largura interna (ESP32 + jumpers + botao)

A = math.radians(ANG)
sA, cA, tA = math.sin(A), math.cos(A), math.tan(A)
W = IW + 2 * T
XR_IN, XR = IW / 2.0, W / 2.0

# ESP32: encostado na esquerda, pra sobrar espaco pro botao na direita
ESP_X = -XR_IN + ESP_W / 2 + 0.25
ESP_PB = LID + 5.0                              # face de baixo da placa
esp_top = ESP_PB + ESP_PCB
usb_z = ESP_PB - 1.4
ESP_Y0 = T / cA + esp_top * tA + 0.4            # ponta da antena logo atras da frente
ESP_Y1 = ESP_Y0 + ESP_L
USB_OUT = 0.5
Y_IN_B = ESP_Y1 + USB_OUT + 0.2
D = Y_IN_B + T
ROW = ESP_W / 2 - 1.55                          # fileiras de pinos (a partir do centro)
PIN_Y0, PIN_Y1 = ESP_Y0 + 7.0, ESP_Y0 + 45.0
dup_top = esp_top + HDR_H + DUP_H

# tela no painel da frente: u = X, s = subindo pela face inclinada,
# z local = para fora (face de fora em 0, de dentro em -T)
ZG = -T                                         # vidro encostado por dentro
ZP0 = ZG - OLED_GLASS                           # frente da placa
ZP1 = ZP0 - OLED_PCB                            # costas da placa
S0 = (esp_top + 0.4 - ZP1 * sA) / cA            # borda de baixo da tela: logo acima do ESP32
S1 = S0 + OLED_H
SC = (S0 + S1) / 2
OLED_TOPO = 7.0                                 # espaco acima da tela p/ os pinos e fios dela
Z_IN_TOP = S1 * cA + ZG * sA + OLED_TOPO        # face de dentro do teto
H = Z_IN_TOP + T

# botao na lateral direita, na altura do meio da tela, logo atras dela
BTN_Z = SC * cA + ZG * sA
y_tela_atras = SC * sA - (ZP1 - 0.6) * cA      # costas da moldura da tela
bh = SW / 2 + 0.2
BTN_Y = y_tela_atras + 1.2 + bh + 0.6
X_SW0 = XR_IN - SW_BODY                         # costas do corpo da tecla

LED_X, LED_Y = ESP_X + 4.0, D - 16.0
z_led_top = H - WIN_LED_T
z_led_bot = z_led_top - LED_TOT
BUZ_X, BUZ_Y, BUZ_Z = ESP_X, ESP_Y0 + 33.0, dup_top + 1.0   # so referencia: fica solto


def L(items):
    l = List[G.Brep]()
    for b in items:
        l.Add(b)
    return l


def box(x0, x1, y0, y1, z0, z1):
    return G.Box(G.BoundingBox(G.Point3d(min(x0, x1), min(y0, y1), min(z0, z1)),
                               G.Point3d(max(x0, x1), max(y0, y1), max(z0, z1)))).ToBrep()


def cyl(x, y, z0, z1, r):
    pl = G.Plane(G.Point3d(x, y, z0), G.Vector3d(0, 0, 1))
    return G.Cylinder(G.Circle(pl, r), z1 - z0).ToBrep(True, True)


def cyl_x(y, z, x0, x1, r):
    pl = G.Plane(G.Point3d(x0, y, z), G.Vector3d(1, 0, 0))
    return G.Cylinder(G.Circle(pl, r), x1 - x0).ToBrep(True, True)


def cyl_y(x, z, y0, y1, r):
    pl = G.Plane(G.Point3d(x, y0, z), G.Vector3d(0, 1, 0))
    return G.Cylinder(G.Circle(pl, r), y1 - y0).ToBrep(True, True)


def prism_yz(pts_yz, x0, x1):
    pts = List[G.Point3d]()
    for (y, z) in pts_yz + [pts_yz[0]]:
        pts.Add(G.Point3d(0, y, z))
    ext = G.Extrusion.Create(G.PolylineCurve(pts), x1 - x0, True)
    b = ext.ToBrep(True)
    bb = b.GetBoundingBox(True)
    b.Translate(G.Vector3d(x0 - bb.Min.X, 0, 0))
    return b


PANEL = G.Plane(G.Point3d(0, 0, 0), G.Vector3d(1, 0, 0), G.Vector3d(0, sA, cA))
XF = G.Transform.PlaneToPlane(G.Plane.WorldXY, PANEL)


def loc(b):
    b.Transform(XF)
    return b


def lbox(u0, u1, s0, s1, z0, z1):
    return loc(box(u0, u1, s0, s1, z0, z1))


def lcyl(u, s, z0, z1, r):
    return loc(cyl(u, s, min(z0, z1), max(z0, z1), r))


def biggest(breps):
    breps = [b for b in breps if b is not None]
    if not breps:
        raise Exception("boolean vazio")
    breps.sort(key=lambda b: -abs(b.GetVolume()))
    return breps[0]


def union(items, name="?"):
    r = G.Brep.CreateBooleanUnion(L(items), TOL)
    if not r:
        raise Exception("uniao falhou: " + name)
    return biggest(list(r))


def diff(a, cutters, name="?"):
    r = G.Brep.CreateBooleanDifference(L([a]), L(cutters), TOL)
    if not r:
        raise Exception("diferenca falhou: " + name)
    return biggest(list(r))


def inter(a, b, name="?"):
    r = G.Brep.CreateBooleanIntersection(a, b, TOL)
    if not r:
        raise Exception("intersecao falhou: " + name)
    return biggest(list(r))


def fillet_upper(b, r):
    idx = List[System.Int32]()
    rad = List[System.Double]()
    for i in range(b.Edges.Count):
        e = b.Edges[i]
        if e.PointAtStart.Z < 0.01 and e.PointAtEnd.Z < 0.01:
            continue
        idx.Add(i)
        rad.Add(r)
    res = G.Brep.CreateFilletEdges(b, idx, rad, rad, G.BlendType.Fillet, G.RailType.RollingBall, TOL)
    if res and len(res) > 0:
        return res[0]
    raise Exception("arredondamento falhou")


def outer_solid(off):
    t = off
    return prism_yz([(t / cA - 5 * tA, -5), (D - t, -5), (D - t, H - t), (t / cA + (H - t) * tA, H - t)],
                    -XR + t, XR - t)


def cavity(off):
    """Espaco interno da capa, encolhido 'off' a mais (para a base)."""
    t = T + off
    return prism_yz([(t / cA - 1 * tA, -1), (D - t, -1), (D - t, H - t), (t / cA + (H - t) * tA, H - t)],
                    -XR + t, XR - t)


outer = fillet_upper(prism_yz([(0, 0), (D, 0), (D, H), (H * tA, H)], -XR, XR), R_EDGE)
below = box(-100, 100, -100, 200, -5, 0)

# ================= CAPA =================
capa = diff(outer, [cavity(0.0), below], "casca")
ca = [capa]
# --- tela: trilho dos dois lados. A tela entra deslizando por baixo, subindo
#     pela frente inclinada, ate bater no batente de cima. Embaixo, quem segura
#     e o proprio ESP32 quando a caixa fecha.
ou = OLED_W / 2 + 0.2                           # folga de 0,2 de cada lado
ZL = ZP1 - 0.25                                 # face da aba de tras (folga 0,25)
for su in (-1, 1):
    ca.append(lbox(su * ou, su * (ou + 1.4), S0, S1 + 1.6, ZG + 0.1, ZL - 0.8))                  # lateral
    ca.append(lbox(su * (OLED_W / 2 - 1.2), su * (ou + 0.1), S0 + 1.5, S1 + 1.6, ZL, ZL - 0.8))  # aba de tras
    ca.append(lbox(su * (OLED_W / 2 - 2.5), su * (ou + 0.1), S1 + 0.3, S1 + 1.6, ZG + 0.1, ZL - 0.8))  # batente
    # entrada chanfrada na aba de tras, pra placa entrar facil
    ca.append(loc(prism_yz([(S0, ZL - 0.8), (S0 + 1.5, ZL - 0.8), (S0 + 1.5, ZL)],
                           min(su * (OLED_W / 2 - 1.2), su * (ou + 0.1)), max(su * (OLED_W / 2 - 1.2), su * (ou + 0.1)))))
# --- botao: bolso com moldura e travinhas de clique em cima e embaixo
ca.append(box(X_SW0, XR_IN + 0.1, BTN_Y - bh - 1.2, BTN_Y + bh + 1.2, BTN_Z - bh - 1.2, BTN_Z + bh + 1.2))
# --- LED: colar pendurado no teto (a aba do LED apoia embaixo dele)
ca.append(cyl(LED_X, LED_Y, z_led_bot + 1.1, Z_IN_TOP + 0.1, LED_FL_D / 2 + 1.1))
capa = union(ca, "capa+")
capa = inter(capa, outer, "capa x fora")

cc = []
# janela da tela + rebaixo da moldura (acabamento)
cc.append(lbox(-WIN_W / 2, WIN_W / 2, SC + WIN_DV - WIN_H / 2, SC + WIN_DV + WIN_H / 2, ZG - 0.5, 1))
cc.append(lbox(-WIN_W / 2 - 2.0, WIN_W / 2 + 2.0, SC + WIN_DV - WIN_H / 2 - 2.0, SC + WIN_DV + WIN_H / 2 + 2.0, -0.6, 1))
cc.append(box(X_SW0 - 1, XR_IN + 0.05, BTN_Y - bh, BTN_Y + bh, BTN_Z - bh, BTN_Z + bh))       # bolso da tecla
cc.append(cyl_x(BTN_Y, BTN_Z, XR_IN - 0.5, XR + 1, CAP_D / 2 + 0.3))                         # furo da capinha
cc.append(box(ESP_X - 6, ESP_X + 6, Y_IN_B - 1, D + 1, usb_z - 4, usb_z + 4))                 # USB
cc.append(cyl(LED_X, LED_Y, z_led_bot, z_led_top, LED_D / 2 + 0.15))                         # bolso do LED
for k in range(4):   # fendas do som (lateral esquerda)
    z0 = 15.0 + k * 3.0
    cc.append(box(-XR - 1, -XR_IN + 0.5, D - 30, D - 12, z0, z0 + 1.4))
for sx in (-1, 1):   # canaletas do clique
    cc.append(cyl_y(sx * (XR_IN - 0.3), LID / 2, D / 2 - 12, D / 2 + 12, 0.7))
capa = diff(capa, cc, "capa")
lips = [capa]   # travinhas de clique do botao (em cima e embaixo, nas costas do corpo)
for sz in (-1, 1):
    lips.append(box(X_SW0 - 0.6, X_SW0, BTN_Y - 3, BTN_Y + 3, BTN_Z + sz * (bh + 1.0), BTN_Z + sz * (bh - 0.5)))
    lips.append(box(X_SW0 - 0.6, X_SW0 + 0.5, BTN_Y - 3, BTN_Y + 3, BTN_Z + sz * (bh + 1.0), BTN_Z + sz * (bh + 0.1)))
capa = union(lips, "travas do botao")

# ================= BASE =================
bf = [box(-100, 100, -100, 200, 0, LID)]          # piso (recortado pela cavidade abaixo)
ex0, ex1 = ESP_X - ESP_W / 2, ESP_X + ESP_W / 2
for (y0, y1) in ((ESP_Y0, ESP_Y0 + 6.0), (ESP_Y1 - 5.5, ESP_Y1)):
    for (x0, x1) in ((ex0, ESP_X - 9.5), (ESP_X + 9.5, ex1)):
        bf.append(box(x0, x1, y0, y1, LID - 0.1, ESP_PB))       # apoios nas quinas
    bf.append(box(ex1 + 0.2, ex1 + 1.4, y0, y1, LID - 0.1, esp_top))   # guia do lado direito
base = union(bf, "base")
base = inter(base, cavity(CLR), "base x cavidade")
base = diff(base, [below], "base")
bumps = [base]
for sx in (-1, 1):   # calombos do clique
    bumps.append(cyl_y(sx * (XR_IN - CLR - 0.1), LID / 2, D / 2 - 10, D / 2 + 10, 0.6))
base = union(bumps, "calombos")

# ================= TECLA =================
x_cap0 = XR_IN + 0.5
x_stem1 = XR_IN + (SW_TOT - SW_BODY)
tecla = cyl_x(BTN_Y, BTN_Z, x_cap0, XR + 2.5, CAP_D / 2)
tecla = diff(tecla, [cyl_x(BTN_Y, BTN_Z, x_cap0 - 0.1, x_stem1, STEM_D / 2 + 0.05)], "tecla")

# ================= REFERENCIA =================
ref = {}
ref["ESP32"] = [
    box(ex0, ex1, ESP_Y0, ESP_Y1, ESP_PB, esp_top),
    box(ESP_X - 9, ESP_X + 9, ESP_Y0, ESP_Y0 + 25.5, ESP_PB - 3.1, ESP_PB),                 # modulo (embaixo)
    box(ESP_X - 3.75, ESP_X + 3.75, ESP_Y1 - 5.0, ESP_Y1 + USB_OUT, ESP_PB - 2.8, ESP_PB),  # USB (embaixo)
]
for sx in (-1, 1):
    xr = ESP_X + sx * ROW
    ref["ESP32"].append(box(xr - 1.27, xr + 1.27, PIN_Y0, PIN_Y1, esp_top, esp_top + HDR_H))
    ref["ESP32"].append(box(xr - 0.3, xr + 0.3, PIN_Y0, PIN_Y1, ESP_PB - 2.0, ESP_PB))     # pontas de solda
ref["Jumpers"] = []
for sx in (-1, 1):
    xr = ESP_X + sx * ROW
    ref["Jumpers"].append(box(xr - 1.27, xr + 1.27, PIN_Y0, PIN_Y1, esp_top + HDR_H, dup_top))
ref["Tela"] = [
    lbox(-OLED_W / 2, OLED_W / 2, S0, S1, ZP1, ZP0),
    lbox(-OLED_W / 2 + 0.3, OLED_W / 2 - 0.3, S0 + 4.5, S1 - 4.5, ZP0, ZG - 0.05),
    lbox(-5.1, 5.1, S1 - 2.5, S1 + 6.0, ZP0 - 0.3, ZP0 - 1.5),   # pinos pra cima (como na foto)
]
ref["Botao"] = [
    box(X_SW0, XR_IN, BTN_Y - SW / 2, BTN_Y + SW / 2, BTN_Z - SW / 2, BTN_Z + SW / 2),
    cyl_x(BTN_Y, BTN_Z, XR_IN, x_stem1, STEM_D / 2),
]
ref["Buzzer"] = [cyl(BUZ_X, BUZ_Y, BUZ_Z, BUZ_Z + BUZ_H, BUZ_D / 2)]
ref["LED"] = [cyl(LED_X, LED_Y, z_led_bot, z_led_bot + 1.0, LED_FL_D / 2),
              cyl(LED_X, LED_Y, z_led_bot + 1.0, z_led_top, LED_D / 2)]
ref["Cabo_USB"] = [box(ESP_X - 5.25, ESP_X + 5.25, D - 1.5, D + 18, usb_z - 3.75, usb_z + 3.75)]


# ---------------- camadas e objetos ----------------
def layer(name, rgb, parent=None):
    full = name if parent is None else parent + "::" + name
    idx = sc.doc.Layers.FindByFullPath(full, -1)
    if idx < 0:
        ly = Rhino.DocObjects.Layer()
        ly.Name = name
        ly.Color = System.Drawing.Color.FromArgb(rgb[0], rgb[1], rgb[2])
        if parent is not None:
            ly.ParentLayerId = sc.doc.Layers[sc.doc.Layers.FindByFullPath(parent, -1)].Id
        idx = sc.doc.Layers.Add(ly)
    else:
        for o in sc.doc.Objects.FindByLayer(sc.doc.Layers[idx]) or []:
            sc.doc.Objects.Delete(o, True)
    return idx


def add(b, li, name):
    at = Rhino.DocObjects.ObjectAttributes()
    at.LayerIndex = li
    at.Name = name
    return sc.doc.Objects.AddBrep(b, at)


layer("Imprimir", (60, 60, 60))
li_c = layer("Capa", (70, 110, 200), "Imprimir")
li_b = layer("Base", (90, 160, 120), "Imprimir")
li_k = layer("Tecla", (230, 120, 60), "Imprimir")
layer("Referencia", (60, 60, 60))
cores = {"ESP32": (40, 40, 40), "Jumpers": (150, 60, 160), "Tela": (240, 200, 40), "Botao": (200, 60, 60),
         "Buzzer": (30, 30, 30), "LED": (240, 240, 240), "Cabo_USB": (120, 120, 120)}
out = {"tamanho": [round(W, 1), round(D, 1), round(H, 1)],
       "tela_z": [round(S0 * cA, 1), round(S1 * cA, 1)], "botao": [round(BTN_Y, 1), round(BTN_Z, 1)],
       "espaco_jumpers": round(Z_IN_TOP - dup_top, 1)}
for nm, b, li in (("Capa", capa, li_c), ("Base", base, li_b), ("Tecla", tecla, li_k)):
    out[nm] = (str(add(b, li, nm)), b.IsSolid, round(b.GetVolume(), 1))
for k, parts in ref.items():
    li = layer(k, cores[k], "Referencia")
    for i, b in enumerate(parts):
        add(b, li, k + "_" + str(i))
sc.doc.Views.Redraw()
print(out)
