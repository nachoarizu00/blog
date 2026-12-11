"""Biblioteca gráfica editorial de CUALQUIERA.

Toma las ilustraciones originales (tools/originales/editorial/), quita el papel blanco conservando
toda la textura de la pintura (color → transparencia), recorta al contenido y guarda WebP con
transparencia en public/images/editorial/. Además extrae piezas sueltas de las hojas grandes
(trazos negros, salpicadura, estrella, puntos) para poder usarlas con otras escalas y composiciones.

Uso: python3 tools/editorial.py      (requiere pillow, numpy)
"""
import json, os
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIGEN = os.path.join(AQUI, 'originales', 'editorial')
SALIDA = os.path.join(AQUI, '..', 'public', 'images', 'editorial')
os.makedirs(SALIDA, exist_ok=True)
PAPEL = 254.0


def color_a_alfa(a: np.ndarray, piso: float = 0.03) -> np.ndarray:
    """Tinta sobre papel blanco → RGBA. El alfa es cuánto más oscuro que el papel; el color, la tinta pura."""
    f = a.astype(np.float64)
    alfa = np.clip((PAPEL - f) / PAPEL, 0, 1).max(axis=2)
    alfa = np.where(alfa < piso, 0.0, alfa)
    s = np.maximum(alfa, 1e-6)[..., None]
    color = np.clip(PAPEL - (PAPEL - f) / s, 0, 255)
    return np.clip(np.dstack([color, alfa * 255]) + 0.5, 0, 255).astype(np.uint8)


def solo_negro(a: np.ndarray, piso: float = 0.24) -> np.ndarray:
    """Solo la tinta negra: el celeste siempre tiene algún canal al máximo (≈255); el negro, ninguno."""
    f = a.astype(np.float64)
    alfa = np.clip((PAPEL - f.max(axis=2)) / PAPEL, 0, 1)
    alfa = np.where(alfa < piso, 0.0, np.clip((alfa - piso) / (1 - piso), 0, 1))
    negro = np.zeros_like(f)
    negro[...] = (17, 17, 18)
    return np.clip(np.dstack([negro, alfa * 255]) + 0.5, 0, 255).astype(np.uint8)


def solo_celeste(a: np.ndarray) -> np.ndarray:
    """Quita todo lo que no sea celeste (por ejemplo, el borde de un trazo negro que cae dentro del recorte)."""
    rgba = color_a_alfa(a)
    f = a.astype(np.float64)
    gris = (f[..., 2] - f[..., 0]) < 40       # el celeste tiene mucho más azul que rojo
    rgba[..., 3] = np.where(gris, 0, rgba[..., 3])
    return rgba


def guardar(rgba: np.ndarray, nombre: str, caja_alfa: int = 6) -> tuple:
    al = rgba[..., 3] > caja_alfa
    ys, xs = np.where(al)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    # las piezas que tocan el borde del original se conservan tocando el borde (pensadas para quedar cortadas)
    h, w = al.shape
    y0, x0 = (0 if y0 < 3 else max(0, y0 - 2)), (0 if x0 < 3 else max(0, x0 - 2))
    y1, x1 = (h if y1 > h - 3 else min(h, y1 + 2)), (w if x1 > w - 3 else min(w, x1 + 2))
    rec = rgba[y0:y1, x0:x1]
    ruta = os.path.join(SALIDA, f'{nombre}.webp')
    Image.fromarray(rec, 'RGBA').save(ruta, 'WEBP', quality=92, alpha_quality=100, method=6)
    print(f'{nombre:<22} {rec.shape[1]}x{rec.shape[0]:<5} {os.path.getsize(ruta) // 1024:>4} KB')
    return rec.shape[1], rec.shape[0]


CHICO = 720   # las piezas más anchas tienen además una versión liviana para pantallas chicas


def guardar_chico(nombre: str, ancho: int, alto: int):
    if ancho <= CHICO + 40:
        return
    im = Image.open(os.path.join(SALIDA, f'{nombre}.webp')).convert('RGBA')
    h = round(alto * CHICO / ancho)
    ch = im.resize((CHICO, h), Image.LANCZOS)
    ruta = os.path.join(SALIDA, f'{nombre}-s.webp')
    ch.save(ruta, 'WEBP', quality=90, alpha_quality=100, method=6)
    print(f'{nombre + "-s":<22} {CHICO}x{h:<5} {os.path.getsize(ruta) // 1024:>4} KB')


def leer(nombre: str) -> np.ndarray:
    return np.array(Image.open(os.path.join(ORIGEN, f'{nombre}.webp')).convert('RGB'))


catalogo = {}

# ── composiciones completas ──
for archivo, nombre in [('trazo-b', 'subrayado'), ('rincon-c', 'rincon'), ('vertical-d', 'vertical'), ('diagonal-e', 'diagonal')]:
    catalogo[nombre] = guardar(color_a_alfa(leer(archivo)), nombre)

# ── piezas sueltas de la hoja grande (x0, y0, x1, y1 sobre el original) ──
hoja = leer('hoja-a')   # la hoja entera no se publica: solo sus piezas
recortes_negros = {
    'trazo-arco':     (195, 80, 800, 410),     # el arco negro de arriba a la izquierda
    'trazo-ola':      (990, 355, 1536, 580),   # la onda negra de la derecha
    'trazo-curva':    (320, 610, 1070, 1000),  # la curva negra de abajo
    'estrella':       (55, 720, 200, 935),
    'puntos-negros':  (1175, 115, 1385, 345),
}
for nombre, (x0, y0, x1, y1) in recortes_negros.items():
    catalogo[nombre] = guardar(solo_negro(hoja[y0:y1, x0:x1]), nombre)
catalogo['salpicadura'] = guardar(solo_celeste(hoja[40:440, 20:270]), 'salpicadura')
# la pincelada del subrayado, separada en celeste y en negro
sub = leer('trazo-b')
catalogo['subrayado-negro'] = guardar(solo_negro(sub), 'subrayado-negro')

for n, (w, h) in catalogo.items():
    guardar_chico(n, w, h)

with open(os.path.join(SALIDA, 'catalogo.json'), 'w') as f:
    json.dump({k: {'ancho': v[0], 'alto': v[1], 'chico': v[0] > CHICO + 40} for k, v in catalogo.items()}, f, indent=1)


# ── pincel para el hover de los títulos: la franja celeste del rincón, enderezada y con el arranque difuminado ──
def pincel():
    rinc = solo_celeste(leer('rincon-c'))
    im = Image.fromarray(rinc, 'RGBA').crop((0, 130, 980, 620)).rotate(-14, expand=True, resample=Image.BICUBIC)
    a = np.array(im)
    a = a[225:545, 40:1040]
    # fuera cualquier resto de tinta negra (su borde queda azulado oscuro)
    from PIL import ImageFilter
    negro = Image.fromarray(((a[..., 1] < 110) & (a[..., 3] > 160)).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(7))
    a[..., 3] = np.where(np.array(negro) > 0, 0, a[..., 3])
    ramp = np.clip(np.arange(a.shape[1]) / 110.0, 0, 1) ** 1.3
    borde = np.clip(np.minimum(np.arange(a.shape[0]), a.shape[0] - 1 - np.arange(a.shape[0])) / 36.0, 0, 1)
    a[..., 3] = (a[..., 3] * ramp[None, :] * borde[:, None]).astype(np.uint8)
    guardar(a, 'pincel')
    # versión suelta para la portada: solo la estela de la derecha (chispotazos y vetas finas)
    b = a[110:310, 590:].copy()
    r2 = np.clip(np.arange(b.shape[1]) / 90.0, 0, 1) ** 1.2 * 0.85
    bv = np.clip(np.minimum(np.arange(b.shape[0]), b.shape[0] - 1 - np.arange(b.shape[0])) / 45.0, 0, 1)
    b[..., 3] = (b[..., 3] * r2[None, :] * bv[:, None]).astype(np.uint8)
    guardar(b, 'pincel-suelto')


pincel()


# ── redondel celeste para el hover de los títulos de la portada ──
_r = Image.open(os.path.join(ORIGEN, 'redondel-f.webp')).convert('RGBA')
_fondo = Image.new('RGBA', _r.size, (255, 255, 255, 255))
_fondo.alpha_composite(_r)
guardar(color_a_alfa(np.array(_fondo.convert('RGB')), 0.04), 'redondel')
