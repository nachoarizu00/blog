"""Separa public/arte/encabezado.webp en capas para la animación de apertura de la portada.

Capas (public/arte/abertura/):
  texto.webp     las letras de «cualquiera» (negro)
  cuerpo.webp    la masa de pintura celeste (el pincelazo)
  rocio.webp     las motas finas que rodean el pincelazo
  sprites.webp   gotas, chorreos, aros y garabatos sueltos, empaquetados en un atlas
  guion.json     posiciones, tiempos y trayectorias de cada pieza

Uso: python3 tools/abertura.py      (requiere pillow, numpy, scipy)
"""
import json, math, os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.join(AQUI, '..')
ORIGEN = os.path.join(RAIZ, 'public', 'arte', 'encabezado.webp')
SALIDA = os.path.join(RAIZ, 'public', 'arte', 'abertura')
os.makedirs(SALIDA, exist_ok=True)

rng = np.random.default_rng(11)

# ───────── 1. separar negro y celeste ─────────
im = np.array(Image.open(ORIGEN).convert('RGB')).astype(float)
H, W, _ = im.shape
r, g, b = im[..., 0], im[..., 1], im[..., 2]

# negro: oscurece el canal azul (el papel y la pintura tienen el azul casi al máximo)
B_FONDO = 251.0
a_negro = np.clip((1 - b / B_FONDO - 0.035) / 0.965, 0, 1)

# celeste: lo que queda al quitar el negro; color-a-alfa respecto del blanco
den = np.maximum(1 - a_negro, 0.05)
r_fondo = np.clip(r / den, 0, 255)
CEL = np.array([62.0, 172.0, 248.0])          # el celeste más cargado de la pintura
a_cel = np.clip((255 - r_fondo) / (255 - CEL[0]), 0, 1)
a_cel[a_negro > 0.55] = np.nan                # bajo el negro no se sabe: se rellena

# rellenar lo desconocido con el promedio de alrededor (convolución normalizada)
conocido = ~np.isnan(a_cel)
v = np.where(conocido, a_cel, 0)
num = ndi.gaussian_filter(v, 9)
dnm = ndi.gaussian_filter(conocido.astype(float), 9)
relleno = np.where(dnm > 0.02, num / np.maximum(dnm, 1e-6), 0)
a_cel = np.where(conocido, a_cel, relleno)
a_cel[a_cel < 0.04] = 0

# aros dibujados a mano: elipses (cx, cy, rx, ry, ángulo) vistas sobre el original
yy, xx = np.mgrid[0:H, 0:W].astype(float)
ANILLOS = [(380, 230, 77, 90, -12), (1480, 235, 73, 69, -10)]
def radio_norm(cx, cy, rx, ry, th):
    t = math.radians(th); c, s_ = math.cos(t), math.sin(t)
    u = (xx - cx) * c + (yy - cy) * s_; v = -(xx - cx) * s_ + (yy - cy) * c
    return np.sqrt((u / rx) ** 2 + (v / ry) ** 2)
banda = np.zeros((H, W), bool)
for an in ANILLOS:
    rn = radio_norm(*an)
    banda |= (rn > 0.72) & (rn < 1.28)
# la pintura que hay debajo del trazo del aro (el trazo es más fino que la ventana)
base = np.zeros((H, W))
for (cx, cy, rx, ry, th) in ANILLOS:
    R = int(max(rx, ry) * 1.5)
    x0, y0, x1, y1 = max(0, int(cx - R)), max(0, int(cy - R)), min(W, int(cx + R)), min(H, int(cy + R))
    base[y0:y1, x0:x1] = ndi.percentile_filter(a_cel[y0:y1, x0:x1], 38, size=29)
base = np.minimum(ndi.gaussian_filter(base, 4), a_cel)
a_aro = np.where(banda, np.clip((a_cel - base) / np.maximum(1 - base, 0.05), 0, 1), 0)
a_cel = np.where(banda, base, a_cel)
a_aro[a_aro < 0.04] = 0


def rgba(color, alfa):
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = np.array(color, np.uint8)
    out[..., 3] = np.clip(alfa * 255 + 0.5, 0, 255).astype(np.uint8)
    return out

# ───────── 2. componentes ─────────
# negro
mn = a_negro > 0.35
lab_n, nn = ndi.label(mn, structure=np.ones((3, 3)))
obj_n = ndi.find_objects(lab_n)
area_n = ndi.sum(mn, lab_n, index=np.arange(1, nn + 1))

# zona de las letras
TX0, TX1, TY0, TY1 = 410, 1600, 170, 530
es_texto = np.zeros(nn + 1, bool)
for i in range(nn):
    sy, sx = obj_n[i]
    cx, cy = (sx.start + sx.stop) / 2, (sy.start + sy.stop) / 2
    if area_n[i] > 500 and TX0 < cx < TX1 and TY0 < cy < TY1:
        es_texto[i + 1] = True
mascara_texto = es_texto[lab_n]
# incluir el borde antialias cercano
dil_texto = ndi.binary_dilation(mascara_texto, iterations=3)
a_texto = np.where(dil_texto, a_negro, 0)
a_marcas = np.where(~dil_texto, a_negro, 0)

# celeste
mc = a_cel > 0.28
lab_c, nc = ndi.label(mc, structure=np.ones((3, 3)))
obj_c = ndi.find_objects(lab_c)
area_c = ndi.sum(mc, lab_c, index=np.arange(1, nc + 1))
print(f'{nn} componentes negros ({int(es_texto.sum())} de texto), {nc} celestes')

cuerpo_id = int(np.argmax(area_c)) + 1
aros = []

# ───────── 3. cuerpo, chorreos y rocío ─────────
cuerpo = (lab_c == cuerpo_id)
# los chorreos: estructuras finas y verticales que cuelgan: lo que desaparece al abrir horizontalmente
abierto = ndi.binary_opening(cuerpo, structure=np.ones((1, 15)))
chorreo_px = cuerpo & ~abierto
# solo los largos y que cuelgan por debajo de la masa
lab_ch, nch = ndi.label(chorreo_px, structure=np.ones((3, 3)))
chorreos_mask = np.zeros_like(cuerpo)
for i, sl in enumerate(ndi.find_objects(lab_ch)):
    sy, sx = sl
    alto, ancho = sy.stop - sy.start, sx.stop - sx.start
    if alto >= 28 and alto > 2.2 * ancho and sy.stop > 470:
        chorreos_mask |= (lab_ch == i + 1)
chorreos_mask = ndi.binary_dilation(chorreos_mask, iterations=2) & cuerpo
cuerpo_sin = cuerpo & ~chorreos_mask

# suavizar el límite entre cuerpo y chorreos usando alfa real
def capa(mask, extra=2):
    m = ndi.binary_dilation(mask, iterations=extra)
    return np.where(m, a_cel, 0)

a_cuerpo = capa(cuerpo_sin, 2)
a_chorreos = np.where(chorreos_mask, a_cel, 0)

# resto del celeste: aros y gotas / rocío
usado = np.zeros(nc + 1, bool)
usado[cuerpo_id] = True
gotas, rocio = [], np.zeros((H, W))
for i in range(nc):
    k = i + 1
    if k == cuerpo_id:
        continue
    sy, sx = obj_c[i]
    mask = (lab_c[sy, sx] == k)
    alfa = np.where(ndi.binary_dilation(mask, iterations=1), a_cel[sy, sx], 0)
    if k in aros:
        continue
    if area_c[i] >= 26:
        gotas.append(('cel', sx.start, sy.start, alfa))
    else:
        rocio[sy, sx] = np.maximum(rocio[sy, sx], alfa)
# el celeste que no pasó el umbral (bordes suaves de la masa) también va al rocío
resto = a_cel.copy()
resto[ndi.binary_dilation(cuerpo, iterations=3)] = 0
for i, sl in enumerate(obj_c):
    pass
rocio = np.maximum(rocio, np.where((lab_c == 0) & (resto > 0.04), resto, 0))

# ───────── 4. atlas de sprites ─────────
sprites = []   # (tipo, x, y, alfa(array), color)
lab_chor, nchor = ndi.label(ndi.binary_dilation(chorreos_mask, iterations=1), structure=np.ones((3, 3)))
for i, sl in enumerate(ndi.find_objects(lab_chor)):
    sy, sx = sl
    sprites.append(('chorreo', sx.start, sy.start, np.where(lab_chor[sy, sx] == i + 1, a_chorreos[sy, sx], 0), CEL))
for tipo, x, y, a in gotas:
    sprites.append(('gota', x, y, a, CEL))
info_aros = []
for (cx, cy, rx, ry, th) in ANILLOS:
    R = int(max(rx, ry) * 1.3)
    x0, y0 = int(cx - R), int(cy - R)
    sprites.append(('aro', x0, y0, a_aro[y0:y0 + 2 * R, x0:x0 + 2 * R].copy(), CEL))
    info_aros.append((cx, cy, R))
for i in range(nn):
    k = i + 1
    if es_texto[k]:
        continue
    sy, sx = obj_n[i]
    mask = ndi.binary_dilation(lab_n[sy, sx] == k, iterations=2)
    sprites.append(('marca', sx.start, sy.start, np.where(mask, a_marcas[sy, sx], 0), np.array([10., 10., 11.])))
print('sprites:', len(sprites))

# empaquetado en estantes
anchoA = 1024
x = y = fila = 0
pos = []
for s in sorted(range(len(sprites)), key=lambda j: -sprites[j][3].shape[0]):
    h, w = sprites[s][3].shape
    if x + w + 2 > anchoA:
        x, y, fila = 0, y + fila + 2, 0
    pos.append((s, x, y))
    x += w + 2
    fila = max(fila, h)
altoA = y + fila + 2
atlas = np.zeros((altoA, anchoA, 4), np.uint8)
for s, ax, ay in pos:
    tipo, sx, sy, a, col = sprites[s]
    h, w = a.shape
    atlas[ay:ay + h, ax:ax + w, :3] = np.array(col, np.uint8)
    atlas[ay:ay + h, ax:ax + w, 3] = np.clip(a * 255 + .5, 0, 255).astype(np.uint8)
posd = {s: (ax, ay) for s, ax, ay in pos}

# ───────── 5. guion de la animación ─────────
# el pincel entra de izquierda a derecha por la línea central de la pintura
ys, xs = np.nonzero(cuerpo)
centro_y = {}
for xc in range(0, W, 20):
    col = np.nonzero(cuerpo[:, max(0, min(W - 1, xc))])[0]
    centro_y[xc] = float(col.mean()) if len(col) else float(H * 0.55)
def linea(xq):
    k = max(0, min(W - 20, int(xq) // 20 * 20))
    return centro_y.get(k, H * 0.55)

T_PINCEL0, T_PINCEL1 = 1300, 3100      # cuándo cruza el pincel
X_INI, X_FIN = -160.0, 2160.0
def ease_pincel(p):
    # arranca decidido y frena al final, como un brazo
    return 1 - (1 - p) ** 2.2 if p < 1 else 1.0
def tiempo_en_x(xq):
    p = (xq - X_INI) / (X_FIN - X_INI)
    p = min(max(p, 0), 1)
    # inversa numérica de ease_pincel
    lo, hi = 0.0, 1.0
    for _ in range(30):
        m = (lo + hi) / 2
        if ease_pincel(m) < p: lo = m
        else: hi = m
    return T_PINCEL0 + (T_PINCEL1 - T_PINCEL0) * lo

piezas = []
for s, (tipo, sx, sy, a, col) in enumerate(sprites):
    h, w = a.shape
    ax, ay = posd[s]
    cx, cy = sx + w / 2, sy + h / 2
    p = dict(tipo=tipo, s=[ax, ay, w, h], d=[sx, sy])
    if tipo == 'gota':
        # sale del pincel cuando éste pasa por debajo de ella y vuela hasta donde cae
        t0 = tiempo_en_x(cx - 60) + float(rng.uniform(0, 160))
        lc = linea(cx)
        k = float(rng.uniform(0.55, 0.97))
        oy = lc + (cy - lc) * (1 - k)
        ox = cx - float(rng.uniform(40, 170))
        p.update(t=round(t0), dur=round(float(rng.uniform(380, 720))), o=[round(ox - w / 2, 1), round(oy - h / 2, 1)], arco=round(float(rng.uniform(-26, 26)), 1))
    elif tipo == 'aro':
        n = len([q for q in piezas if q['tipo'] == 'aro'])
        cxa, cya, Ra = info_aros[n]
        # el aro se dibuja apenas el pincel pasa por debajo
        p.update(t=round(tiempo_en_x(cxa) - 120), dur=640, c=[cxa, cya], R=Ra, a0=round(float(rng.uniform(-2.6, -1.4)), 2))
    elif tipo == 'chorreo':
        t0 = tiempo_en_x(cx) + 260 + float(rng.uniform(0, 240))
        p.update(t=round(t0), dur=round(800 + h * 9))
    else:
        p.update(t=0, dur=0)
    piezas.append(p)

# marcas negras: aparecen al final, en orden de izquierda a derecha
marcas = sorted([p for p in piezas if p['tipo'] == 'marca'], key=lambda p: p['d'][0])
garabatos = [p for p in marcas if p['s'][2] * p['s'][3] > 3000]
puntos = [p for p in marcas if p['s'][2] * p['s'][3] <= 3000]
for i, p in enumerate(garabatos):          # se trazan, de izquierda a derecha
    p.update(modo='traza', t=3050 + i * 170, dur=560)
for p in puntos:                            # saltan en orden aleatorio, repartidos
    p.update(modo='punto', t=int(rng.uniform(2850, 3950)), dur=280)

guion = dict(
    w=W, h=H, atlas=[anchoA, altoA],
    texto=dict(t=200, dur=480, escalonado=520, x0=410, x1=1600),
    pincel=dict(t0=T_PINCEL0, t1=T_PINCEL1, x0=X_INI, x1=X_FIN),
    total=4200,
    piezas=piezas,
)
with open(os.path.join(SALIDA, 'guion.json'), 'w') as f:
    json.dump(guion, f, separators=(',', ':'))

# ───────── 6. guardar ─────────
def guardar(nombre, arr, q=92, lossless=False):
    ruta = os.path.join(SALIDA, nombre)
    Image.fromarray(arr, 'RGBA').save(ruta, 'WEBP', quality=q, lossless=lossless, method=6)
    print(nombre, os.path.getsize(ruta) // 1024, 'KB')

guardar('texto.webp', rgba([10, 10, 11], a_texto))
guardar('cuerpo.webp', rgba(CEL, a_cuerpo))
guardar('rocio.webp', rgba(CEL, np.clip(rocio, 0, 1)))
guardar('sprites.webp', atlas)

# ───────── 7. comprobación: ¿las capas vuelven a dar el original? ─────────
def sobre(base, color, alfa):
    return base * (1 - alfa[..., None]) + np.array(color) * alfa[..., None]
blanco = np.ones((H, W, 3)) * 255
c = sobre(blanco, CEL, np.clip(a_cuerpo + rocio, 0, 1))
for tipo, sx, sy, a, col in sprites:
    h, w = a.shape
    if tipo == 'marca':
        continue
    sub = c[sy:sy + h, sx:sx + w]
    c[sy:sy + h, sx:sx + w] = sub * (1 - a[..., None]) + np.array(col) * a[..., None]
c = sobre(c, [10, 10, 11], a_texto)
for tipo, sx, sy, a, col in sprites:
    h, w = a.shape
    if tipo != 'marca':
        continue
    sub = c[sy:sy + h, sx:sx + w]
    c[sy:sy + h, sx:sx + w] = sub * (1 - a[..., None]) + np.array(col) * a[..., None]
err = np.abs(c - im).mean(axis=2)
print('error medio', round(float(err.mean()), 2), '| p99', round(float(np.percentile(err, 99)), 1))
if os.environ.get('DEPURAR'):
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(os.path.join(os.environ['DEPURAR'], '_rearmado.png'))
