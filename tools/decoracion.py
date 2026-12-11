"""Prepara la decoración de las secciones (Nosotros, Contacto, Archivo) a partir de las ilustraciones
originales en tools/originales/: quita el color de papel de fondo (color→transparencia) conservando
todo el detalle, y guarda WebP con transparencia en public/arte/deco/.

Uso: python3 tools/decoracion.py      (requiere pillow, numpy)
"""
import os
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIGEN = os.path.join(AQUI, 'originales')
SALIDA = os.path.join(AQUI, '..', 'public', 'arte', 'deco')
os.makedirs(SALIDA, exist_ok=True)


def fondo_de(a: np.ndarray) -> np.ndarray:
    """El color de papel: el más frecuente entre los píxeles claros de los bordes."""
    h, w, _ = a.shape
    borde = np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)])
    claros = borde[borde.min(axis=1) > 200]
    return np.median(claros, axis=0)


def color_a_alfa(a: np.ndarray, bg: np.ndarray, piso: float = 0.02) -> np.ndarray:
    """Cada píxel es «tinta sobre papel»: se calcula cuánta tinta hay (alfa) y de qué color es."""
    f = a.astype(np.float64)
    delta = np.clip((bg - f) / bg, 0, 1)             # cuánto más oscuro que el papel, por canal
    alfa = delta.max(axis=2)
    alfa = np.where(alfa < piso, 0.0, alfa)           # el grano del papel no es tinta
    s = np.maximum(alfa, 1e-6)[..., None]
    color = np.clip(bg - (bg - f) / s, 0, 255)        # la tinta sin el papel
    out = np.dstack([color, alfa * 255])
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


for nombre in ('margen', 'rincon'):
    im = Image.open(os.path.join(ORIGEN, f'deco-{nombre}.webp')).convert('RGB')
    a = np.array(im)
    bg = fondo_de(a)
    rgba = color_a_alfa(a, bg)
    ruta = os.path.join(SALIDA, f'{nombre}.webp')
    Image.fromarray(rgba, 'RGBA').save(ruta, 'WEBP', quality=94, alpha_quality=100, method=6)
    cubierto = (rgba[..., 3] > 8).mean() * 100
    print(f'{nombre}: {im.size}, papel {bg.round().astype(int).tolist()}, {cubierto:.1f}% con tinta, {os.path.getsize(ruta) // 1024} KB')
