# Gera a caixa do MiniClaude no Rhino 8 (RhinoCommon). Tudo em milimetros.
#
# Versao 3:
#   - ESP32 de pinos pra cima (placa virada, chips pra baixo), deitado no
#     fundo, USB saindo por tras. Espaco por cima para os jumpers DuPont.
#   - Tela acima do ESP32, na frente inclinada (ANG graus). Entra deslizando
#     num trilho por baixo e bate num batente em cima; embaixo ela fica
#     apoiada no suporte do LED, que sobe junto com a base.
#   - LED na frente, embaixo da tela, com a cabecinha 1,5 mm pra fora. Fica
#     num suporte da base e passa por uma fenda da frente aberta embaixo.
#   - Botao na lateral direita, bem perto da tela: entra num bolso por
#     dentro e trava com clique; o pino preto sai pela parede e leva uma
#     capinha redonda impressa.
#   - Buzzer solto nos fios, o som sai pelas fendas da lateral esquerda.
#
# Pecas impressas:
#   Capa  - a caixa (frente, laterais, fundo e teto), aberta embaixo.
#   Base  - o piso com os apoios do ESP32 e o suporte do LED. Fecha a capa
#           com um clique.
#   Tecla - capinha redonda do botao, encaixa por pressao no pino preto.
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
WIN_W, WIN_H, WIN_DV = 23.0, 13.0, 2.5         # janela da tela e deslocamento p/ cima
SW = 12.0                                      # tecla tatil 12x12
SW_BODY = 3.8                                  # altura do corpo quadrado (medido)
STEM_D = 3.4                                   # grossura do pino preto (medido)
STEM_H = 3.7                                   # quanto o pino sobe acima do corpo (medido)
CAP_D = 8.0                                    # capinha redonda impressa, por cima do pino
CAP_REB = 1.2                                  # rebaixo redondo na parede em volta da capinha
BUZ_D, BUZ_H = 12.0, 8.5
LED_D, LED_FL_D = 4.8, 5.6                     # LED: corpo (medido) e aba de baixo
LED_TOT, LED_FL_H = 8.8, 1.0                   # altura total (medido) e da aba
LED_OUT = 1.5                                  # quanto a cabecinha fica pra fora

# ---------------- caixa ----------------
ANG = 12.0                 # inclinacao da frente (graus)
T = 2.0                    # parede
LID = 2.0                  # espessura do piso (base)
CLR = 0.3                  # folga base <-> capa
R_EDGE = 3.5               # arredondamento das quinas em pe
R_TOP = 1.0                # arredondamento das quinas do teto (pequeno: a capa
                           # imprime de cabeca pra baixo e essas quinas ficam na mesa)
IW = 34.0                  # largura interna (ESP32 + jumpers + botao)

A = math.radians(ANG)
sA, cA, tA = math.sin(A), math.cos(A), math.tan(A)
W = IW + 2 * T
XR_IN, XR = IW / 2.0, W / 2.0

# ESP32: encostado na esquerda, pra sobrar espaco pro botao na direita
ESP_FOLGA = 0.2                                 # folga de cada lado do ESP32 (0,4 no total da largura)
ESP_X = -XR_IN + ESP_W / 2 + ESP_FOLGA
ESP_PB = LID + 5.0                              # face de baixo da placa
esp_top = ESP_PB + ESP_PCB
usb_z = ESP_PB - 1.4

# tela no painel da frente: u = X, s = subindo pela face inclinada,
# z local = para fora (face de fora em 0, de dentro em -T)
ZG = -T                                         # vidro encostado por dentro
ZP0 = ZG - OLED_GLASS                           # frente da placa
ZP1 = ZP0 - OLED_PCB                            # costas da placa
S0 = (esp_top + 0.4 - ZP1 * sA) / cA            # borda de baixo da tela
S1 = S0 + OLED_H
SC = (S0 + S1) / 2
OLED_TOPO = 7.0                                 # espaco acima da tela p/ os pinos e fios dela

# LED na frente, embaixo da tela, com a cabecinha LED_OUT pra fora.
# O suporte dele sai do piso e tambem e o apoio de baixo da tela.
S_LED = S0 - 0.3 - (LED_D / 2 + 0.1) - 1.2      # centro do LED (subindo pela frente)
ZL_TOP = LED_OUT                                # ponta do LED (z local)
ZL_FL1 = LED_OUT - LED_TOT + LED_FL_H           # face de cima da aba
ZL_BOT = LED_OUT - LED_TOT                      # fim do LED (saem as perninhas)
y_led_fim = (S_LED + LED_FL_D / 2) * sA - ZL_BOT * cA

ESP_Y0 = y_led_fim + 3.0                        # 3 mm pra dobrar as perninhas do LED
ESP_Y1 = ESP_Y0 + ESP_L
USB_OUT = 0.5
Y_IN_B = ESP_Y1 + USB_OUT + ESP_FOLGA
D = Y_IN_B + T
ROW = ESP_W / 2 - 1.55                          # fileiras de pinos (a partir do centro)
PIN_Y0, PIN_Y1 = ESP_Y0 + 7.0, ESP_Y0 + 45.0
dup_top = esp_top + HDR_H + DUP_H

Z_IN_TOP = S1 * cA + ZG * sA + OLED_TOPO        # face de dentro do teto
H = Z_IN_TOP + T

# botao na lateral direita, na altura do meio da tela, logo atras dela
BTN_Z = SC * cA + ZG * sA
y_tela_atras = SC * sA - (ZP1 - 0.6) * cA      # costas do trilho da tela
bh = SW / 2 + 0.2
BTN_Y = y_tela_atras + 1.2 + bh + 0.6
X_SW0 = XR_IN - SW_BODY                         # costas do corpo da tecla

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


def prism_xz(pts_xz, y0, y1):
    pts = List[G.Point3d]()
    for (x, z) in pts_xz + [pts_xz[0]]:
        pts.Add(G.Point3d(x, 0, z))
    ext = G.Extrusion.Create(G.PolylineCurve(pts), y1 - y0, True)
    b = ext.ToBrep(True)
    bb = b.GetBoundingBox(True)
    b.Translate(G.Vector3d(0, y0 - bb.Min.Y, 0))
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


def fillet_upper(b, r_pe, r_teto):
    """Arredonda as quinas em pe com r_pe e as do teto com r_teto (as de baixo ficam retas)."""
    idx = List[System.Int32]()
    rad = List[System.Double]()
    for i in range(b.Edges.Count):
        e = b.Edges[i]
        z0, z1 = e.PointAtStart.Z, e.PointAtEnd.Z
        if z0 < 0.01 and z1 < 0.01:
            continue
        idx.Add(i)
        rad.Add(r_pe if abs(z1 - z0) > 1.0 else r_teto)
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


outer = fillet_upper(prism_yz([(0, 0), (D, 0), (D, H), (H * tA, H)], -XR, XR), R_EDGE, R_TOP)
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
    # rampa em cima do trilho ate a parede: a capa imprime de cabeca pra baixo e
    # sem isso a ponta do trilho ficaria pendurada no ar
    dep = (ZG + 0.1) - (ZL - 0.8)
    ca.append(loc(prism_yz([(S1 + 1.6, ZL - 0.8), (S1 + 1.6, ZG + 0.1), (S1 + 1.6 + dep * 1.3, ZG + 0.1)],
                           min(su * (OLED_W / 2 - 2.5), su * (ou + 1.4)), max(su * (OLED_W / 2 - 2.5), su * (ou + 1.4)))))
# --- botao: bolso com moldura e travinhas de clique em cima e embaixo
ca.append(box(X_SW0, XR_IN + 0.1, BTN_Y - bh - 1.2, BTN_Y + bh + 1.2, BTN_Z - bh - 1.2, BTN_Z + bh + 1.2))
# rampa de 45 graus em cima da moldura ate a parede (mesmo motivo)
z_fr = BTN_Z + bh + 1.2
w_fr = XR_IN + 0.1 - X_SW0
ca.append(prism_xz([(X_SW0, z_fr), (XR_IN + 0.1, z_fr), (XR_IN + 0.1, z_fr + w_fr)],
                   BTN_Y - bh - 1.2, BTN_Y + bh + 1.2))
capa = union(ca, "capa+")
capa = inter(capa, outer, "capa x fora")

cc = []
# janela da tela + rebaixo da moldura (acabamento)
cc.append(lbox(-WIN_W / 2, WIN_W / 2, SC + WIN_DV - WIN_H / 2, SC + WIN_DV + WIN_H / 2, ZG - 0.5, 1))
cc.append(lbox(-WIN_W / 2 - 2.0, WIN_W / 2 + 2.0, SC + WIN_DV - WIN_H / 2 - 2.0, SC + WIN_DV + WIN_H / 2 + 2.0, -0.6, 1))
cc.append(box(X_SW0 - 1, XR_IN + 0.05, BTN_Y - bh, BTN_Y + bh, BTN_Z - bh, BTN_Z + bh))       # bolso da tecla
cc.append(cyl_x(BTN_Y, BTN_Z, XR_IN - 0.5, XR + 1, STEM_D / 2 + 0.3))                        # furo do pino
cc.append(cyl_x(BTN_Y, BTN_Z, XR - CAP_REB, XR + 1, CAP_D / 2 + 0.5))                        # rebaixo da capinha
cc.append(box(ESP_X - 6, ESP_X + 6, Y_IN_B - 1, D + 1, usb_z - 4, usb_z + 4))                 # USB
# fenda do LED na frente, aberta embaixo: o LED desce junto com a base
cc.append(lbox(-LED_D / 2 - 0.2, LED_D / 2 + 0.2, -2, S_LED, ZG - 0.1, 1))
cc.append(lcyl(0, S_LED, ZG - 0.1, 1, LED_D / 2 + 0.2))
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
    bf.append(box(ex1 + ESP_FOLGA, ex1 + ESP_FOLGA + 1.2, y0, y1, LID - 0.1, esp_top))   # guia do lado direito
base = union(bf, "base")
base = inter(base, cavity(CLR), "base x cavidade")
# suporte do LED: sai do piso, segura o LED e apoia a tela por baixo
hold = lbox(-5.0, 5.0, -3, S0 - 0.3, ZG - 0.3, ZL_FL1)
tab = lbox(-LED_D / 2 - 0.05, LED_D / 2 + 0.05, -3, S_LED, ZG - 0.35, 0)   # tampa a fenda embaixo do LED
base = union([base, hold, tab], "base+LED")
base = diff(base, [below, lcyl(0, S_LED, ZL_FL1 - 0.5, 1, LED_D / 2 + 0.1),
                   lcyl(0, S_LED, ZL_BOT - 1.0, ZL_FL1 - 0.02, LED_FL_D / 2 + 0.3)], "base")   # + rebaixo da aba
bumps = [base]
for sx in (-1, 1):   # calombos do clique
    bumps.append(cyl_y(sx * (XR_IN - CLR - 0.1), LID / 2, D / 2 - 10, D / 2 + 10, 0.6))
base = union(bumps, "calombos")

# ================= TECLA =================
x_cap0 = XR - CAP_REB + 0.4                    # 0,4 de folga no fundo do rebaixo
x_stem1 = XR_IN + STEM_H                        # ponta do pino preto
CAP_TOPO = 2.0                                  # topo da capinha acima da ponta do pino
CAP_R = 2.0                                     # arredondamento da ponta da capinha
tecla = cyl_x(BTN_Y, BTN_Z, x_cap0, x_stem1 + CAP_TOPO, CAP_D / 2)
_ie = List[System.Int32]()
_ir = List[System.Double]()
for _i in range(tecla.Edges.Count):              # so a borda da ponta (a de fora)
    if tecla.Edges[_i].PointAtStart.X > x_stem1 + CAP_TOPO - 0.01:
        _ie.Add(_i)
        _ir.Add(CAP_R)
_f = G.Brep.CreateFilletEdges(tecla, _ie, _ir, _ir, G.BlendType.Fillet, G.RailType.RollingBall, TOL)
if not _f:
    raise Exception("arredondar capinha falhou")
tecla = _f[0]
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
ref["LED"] = [lcyl(0, S_LED, ZL_BOT, ZL_FL1, LED_FL_D / 2),
              lcyl(0, S_LED, ZL_FL1, ZL_TOP, LED_D / 2)]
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
       "tela_z": [round(S0 * cA, 1), round(S1 * cA, 1)], "led_z": round(S_LED * cA, 1), "botao": [round(BTN_Y, 1), round(BTN_Z, 1)],
       "espaco_jumpers": round(Z_IN_TOP - dup_top, 1)}
for nm, b, li in (("Capa", capa, li_c), ("Base", base, li_b), ("Tecla", tecla, li_k)):
    out[nm] = (str(add(b, li, nm)), b.IsSolid, round(b.GetVolume(), 1))
for k, parts in ref.items():
    li = layer(k, cores[k], "Referencia")
    for i, b in enumerate(parts):
        add(b, li, k + "_" + str(i))
sc.doc.Views.Redraw()
print(out)
