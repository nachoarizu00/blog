"""Manchas de pintura arrastrada con espátula, al estilo de los cuadros abstractos de Richter.
Simula capas de pintura húmeda (celeste, coral, negro, blanco) y una espátula que las arrastra:
el color se estira en vetas, se corta de golpe donde la espátula se levanta y se deshilacha al final.

Genera public/arte/nosotros/richter-*.webp (con transparencia, pegadas al borde de la pantalla).
Uso: python3 tools/richter.py      (requiere pillow, numpy, scipy)
"""
import os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, '..', 'public', 'arte', 'nosotros')
os.makedirs(SALIDA, exist_ok=True)

# paleta del sitio (con sus tonos hermanos para que haya profundidad)
CELESTE = (91, 188, 250)
CEL_CLARO = (160, 218, 253)
CEL_PROF = (28, 128, 214)
CORAL = (242, 95, 76)
CORAL_CLARO = (248, 150, 134)
NEGRO = (14, 14, 16)
BLANCO = (252, 252, 250)


def ruido1d(n, escala, rng, amp=1.0):
    k = max(3, int(n / escala) + 3)
    base = rng.normal(0, 1, k)
    return np.interp(np.linspace(0, k - 3, n), np.arange(k), base) * amp


def franja(campo, rng, color, yc, alto, x0, x1, irregular=0.35):
    """Capa de pintura espesa: una franja de borde duro e irregular (como la deja una brocha ancha)."""
    H, W, _ = campo.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    n_alto = ruido1d(W, 38, rng, 1.0) + ruido1d(W, 9, rng, 0.45)
    n_ini = ruido1d(H, 10, rng, 1.0)
    arriba = yc - alto / 2 + n_alto[None, :] * alto * irregular * 0.5
    abajo = yc + alto / 2 + (ruido1d(W, 31, rng, 1.0) + ruido1d(W, 8, rng, 0.4))[None, :] * alto * irregular * 0.5
    m = (yy > arriba) & (yy < abajo) & (xx > x0 + n_ini[:, None] * 22) & (xx < x1 + n_ini[:, None] * 22)
    a = ndi.gaussian_filter(m.astype(float), 0.7)
    campo[:] = campo * (1 - a[..., None]) + np.array(color, float) * a[..., None]


def arrastrar(src, rng, largo=(0.02, 0.28), cortes=0.9, grano=1.6, eje=1):
    """Arrastra la espátula: el color de cada fila se contagia hacia delante.
    largo: constante de arrastre (más chica = veta más larga). cortes: probabilidad de que la espátula se levante."""
    if eje == 0:
        return arrastrar(src.transpose(1, 0, 2), rng, largo, cortes, grano, 1).transpose(1, 0, 2)
    H, W, _ = src.shape
    # cada fila tiene su propia "pegajosidad": vetas largas y cortas, con grano fino entre filas vecinas
    k_fila = np.clip(ndi.gaussian_filter(rng.random(H), 5) * 0 + ruido1d(H, 22, rng, 0.5) + 0.5 + rng.normal(0, 0.16 * grano / 1.6, H), 0, 1)
    k_fila = largo[0] + (largo[1] - largo[0]) * k_fila
    # momentos en que la espátula se levanta: bloques de filas vecinas cortan juntas
    reinicio = np.zeros((H, W), bool)
    y = 0
    while y < H:
        alto = int(rng.integers(5, 46))
        n = rng.poisson(cortes * W / 520)
        for xc in rng.integers(0, W, n):
            ancho = int(rng.integers(1, 3))
            jit = rng.integers(-14, 15, alto)
            for dy in range(alto):
                if y + dy < H:
                    xx = int(np.clip(xc + jit[dy], 0, W - 1))
                    reinicio[y + dy, xx:xx + ancho] = True
        y += alto
    out = np.zeros_like(src, float)
    c = src[:, 0, :].astype(float).copy()
    for x in range(W):
        s = src[:, x, :].astype(float)
        k = np.where(reinicio[:, x], 0.85, k_fila)[:, None]
        c = c * (1 - k) + s * k
        out[:, x, :] = c
    return out


def pieza(nombre, W, H, semilla, base, paleta, ancla='izq', largo=(0.012, 0.2), alcance=0.82, n_franjas=18, vertical=0.0):
    """paleta: lista de (color, peso) para repartir las franjas. base: color de fondo."""
    rng = np.random.default_rng(semilla)
    campo = np.zeros((H, W, 3), float)
    campo[:] = np.array(base, float)
    colores = [c for c, _ in paleta]
    pesos = np.array([w for _, w in paleta], float); pesos /= pesos.sum()
    for _ in range(n_franjas):
        c = colores[int(rng.choice(len(colores), p=pesos))]
        alto = float(np.exp(rng.normal(np.log(H * 0.07), 0.7)))
        yc = float(rng.uniform(0, H))
        x0 = float(rng.uniform(-0.1, 0.5) * W)
        x1 = float(x0 + rng.uniform(0.25, 0.9) * W)
        franja(campo, rng, c, yc, alto, x0, x1)
    # primera pasada: la espátula arrastra todo en horizontal
    a = arrastrar(campo, rng, largo=largo, cortes=1.4, grano=1.8, eje=1)
    # segunda pasada, más corta y por ventanas: bloques donde el color se vuelve a mover
    for _ in range(3):
        y0 = int(rng.uniform(0, H * 0.8)); y1 = int(y0 + rng.uniform(0.08, 0.3) * H)
        sub = a[y0:y1].copy()
        mov = arrastrar(sub, rng, largo=(0.04, 0.35), cortes=1.8, grano=2.2, eje=1)
        m = np.zeros((H, W)); m[y0:y1, int(W * rng.uniform(0.1, 0.5)):] = 1
        m = ndi.gaussian_filter(m, 1.5)[..., None]
        full = a.copy(); full[y0:y1] = mov
        a = a * (1 - m) + full * m
    if vertical > 0:
        v = arrastrar(a, rng, largo=(0.05, 0.4), cortes=0.7, grano=1.2, eje=0)
        x0 = int(W * rng.uniform(0.25, 0.55)); x1 = x0 + int(W * vertical)
        m = np.zeros((H, W)); m[:, x0:x1] = 1; m = ndi.gaussian_filter(m, 3)[..., None]
        a = a * (1 - m) + v * m
    # la pintura no es lisa: zonas más cargadas y más ralas, siempre alargadas en el sentido del arrastre
    carga = ndi.gaussian_filter(rng.normal(0, 1, (H, W)), (3.5, 46))
    carga = carga / np.abs(carga).max()
    a = a * (1 + 0.13 * carga[..., None])
    # rayones claros y oscuros que deja el borde de la espátula
    for _ in range(int(H / 7)):
        yy_ = int(rng.integers(0, H)); x0_ = int(rng.integers(0, W)); ln = int(rng.integers(30, 330))
        gr = int(rng.integers(1, 3))
        f = float(rng.choice([-0.22, -0.12, 0.14, 0.26]))
        t = np.linspace(0, 1, min(ln, W - x0_))
        pesos = np.sin(np.pi * t) ** 0.7
        a[yy_:yy_ + gr, x0_:x0_ + len(t)] = np.clip(a[yy_:yy_ + gr, x0_:x0_ + len(t)] * (1 + f * pesos)[None, :, None], 0, 255)
    # surcos de espátula (siguen el arrastre) y grano de óleo
    surco = ruido1d(H, 1.4, rng, 1) * 0.55 + ruido1d(H, 4.5, rng, 1) * 0.45
    a = np.clip(a * (1 + 0.06 * surco[:, None, None]), 0, 255)
    a += ndi.gaussian_filter(rng.normal(0, 1, (H, W)), 0.7)[..., None] * 4.0
    a = np.clip(a, 0, 255)

    # cobertura: espesor de la pintura que queda, con vetas largas que se van adelgazando hacia el final
    llega = alcance + ruido1d(H, 44, rng, 0.08) + ruido1d(H, 14, rng, 0.04)
    llega = np.clip(llega, 0.2, 1.0) * W
    x = np.arange(W)[None, :]
    v1 = ndi.gaussian_filter(rng.normal(0, 1, (H, W)), (2.6, 34))
    v2 = ndi.gaussian_filter(rng.normal(0, 1, (H, W)), (9, 70))
    v3 = ndi.gaussian_filter(rng.normal(0, 1, (H, W)), (0.8, 16))
    veta = v1 / np.abs(v1).max() * 0.55 + v2 / np.abs(v2).max() * 0.55 + v3 / np.abs(v3).max() * 0.18
    espesor = (llega[:, None] - x) / (0.22 * W) + veta * 1.05
    alfa = np.clip(espesor * 2.2, 0, 1)
    # el borde de arriba y de abajo: irregular, nunca una recta
    y = np.arange(H)
    borde = np.minimum(y, H - 1 - y)[:, None].astype(float)
    ruido_b = np.abs(ndi.gaussian_filter(rng.normal(0, 1, (H, W)), (4, 18))) * 90
    alfa *= np.clip(borde / np.maximum(ruido_b, 6), 0, 1)

    rgba = np.dstack([a, np.clip(alfa, 0, 1) * 255]).astype(np.uint8)
    img = Image.fromarray(rgba, 'RGBA')
    if ancla == 'der':
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    ruta = os.path.join(SALIDA, nombre)
    img.save(ruta, 'WEBP', quality=88, method=6)
    print(nombre, img.size, os.path.getsize(ruta) // 1024, 'KB')
    return img


if __name__ == '__main__':
    # A: esquina superior derecha: celestes con tajos de coral, negro y blanco
    pieza('richter-a.webp', 760, 440, 3, CELESTE,
          [(CELESTE, 3), (CEL_PROF, 3), (CEL_CLARO, 3), (BLANCO, 1.6), (CORAL, 1.1), (NEGRO, 0.9)],
          ancla='der', largo=(0.01, 0.16), alcance=0.86, n_franjas=20, vertical=0.2)
    # B: borde izquierdo a media altura: coral y celeste
    pieza('richter-b.webp', 520, 360, 8, CORAL,
          [(CORAL, 3), (CORAL_CLARO, 2), (CELESTE, 2), (CEL_PROF, 1), (BLANCO, 1.2), (NEGRO, 0.7)],
          ancla='izq', largo=(0.012, 0.2), alcance=0.8, n_franjas=16, vertical=0.0)
    # C: borde izquierdo, más abajo: celeste profundo con blanco rasgado y un golpe de coral
    pieza('richter-c.webp', 600, 520, 14, CEL_PROF,
          [(CEL_PROF, 3), (CELESTE, 3), (CEL_CLARO, 2), (BLANCO, 1.4), (CORAL, 0.9), (NEGRO, 0.8)],
          ancla='izq', largo=(0.01, 0.17), alcance=0.85, n_franjas=22, vertical=0.18)
    # D: borde derecho, chico: negro y celeste
    pieza('richter-d.webp', 360, 300, 21, CELESTE,
          [(CELESTE, 3), (NEGRO, 1.8), (CEL_CLARO, 2), (BLANCO, 1.2), (CORAL, 0.8)],
          ancla='der', largo=(0.014, 0.22), alcance=0.8, n_franjas=12)
