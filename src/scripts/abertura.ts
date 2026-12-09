// Apertura de la portada: «cualquiera» aparece solo y un pincelazo de pintura le tira las manchas.
// Las capas y el guion salen de tools/abertura.py (public/arte/abertura).

type Pieza = {
  tipo: 'gota' | 'chorreo' | 'aro' | 'marca';
  s: [number, number, number, number];   // posición y tamaño en el atlas
  d: [number, number];                   // dónde queda al final
  t: number;
  dur: number;
  o?: [number, number];                  // de dónde sale (gotas)
  arco?: number;
  c?: [number, number];                  // centro (aros)
  R?: number;
  a0?: number;
  modo?: 'traza' | 'punto';
};
type Guion = {
  w: number; h: number; total: number;
  texto: { t: number; dur: number; escalonado: number; x0: number; x1: number };
  pincel: { t0: number; t1: number; x0: number; x1: number };
  piezas: Pieza[];
};

const BASE = '/arte/abertura/';
const PASO = 3;           // alto de cada cerda del pincel, en px de la imagen
const CRUCE = 520;        // duración del fundido final hacia la imagen definitiva

const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const outCubic = (p: number) => 1 - (1 - p) ** 3;
const inOutSine = (p: number) => 0.5 - 0.5 * Math.cos(Math.PI * p);
const backOut = (p: number) => 1 + 2.4 * (p - 1) ** 3 + 1.4 * (p - 1) ** 2;
const pincelEase = (p: number) => (p < 1 ? 1 - (1 - p) ** 2.2 : 1);

function cargar(src: string): Promise<HTMLImageElement> {
  return new Promise((ok, mal) => {
    const im = new Image();
    im.onload = () => ok(im);
    im.onerror = mal;
    im.src = src;
  });
}

// ruido determinista: el pincel tiene cerdas, el borde de la pintura no es una línea recta
function hacerCerdas(filas: number, alto: number): Float32Array {
  let semilla = 7;
  const azar = () => ((semilla = (semilla * 1664525 + 1013904223) >>> 0) / 4294967296);
  const olas = Array.from({ length: 9 }, (_, i) => ({ f: 0.006 + i * 0.011, a: 70 / (1 + i * 0.7), p: azar() * 6.28 }));
  const fino = Array.from({ length: 4 }, (_, i) => ({ f: 0.09 + i * 0.13, a: 20 / (1 + i), p: azar() * 6.28 }));
  const out = new Float32Array(filas);
  let jitter = 0;
  for (let i = 0; i < filas; i++) {
    const y = i * PASO;
    let o = (y - alto / 2) * 0.22;                       // el frente del pincel va inclinado
    for (const w of olas) o += Math.sin(y * w.f + w.p) * w.a;
    for (const w of fino) o += Math.sin(y * w.f + w.p) * w.a;
    jitter = jitter * 0.55 + (azar() - 0.5) * 38;        // cada cerda deja su huella
    out[i] = o + jitter;
  }
  return out;
}

export async function iniciarAbertura(canvas: HTMLCanvasElement, imagen: HTMLImageElement) {
  const guion: Guion = await (await fetch(BASE + 'guion.json')).json();
  const [texto, cuerpo, rocio, atlas] = await Promise.all(
    ['texto', 'cuerpo', 'rocio', 'sprites'].map((n) => cargar(`${BASE}${n}.webp`)),
  );
  const { w: W, h: H } = guion;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d')!;
  const filas = Math.ceil(H / PASO);
  const cerdas = hacerCerdas(filas, H);
  const { pincel, texto: tx } = guion;

  const frente = (t: number) => {
    if (t < pincel.t0) return -1e9;
    const p = clamp((t - pincel.t0) / (pincel.t1 - pincel.t0));
    return pincel.x0 + (pincel.x1 - pincel.x0) * pincelEase(p);
  };

  function dibujar(t: number) {
    ctx.clearRect(0, 0, W, H);
    ctx.globalAlpha = 1;
    const fx = frente(t);

    // 1) la pintura: el pincel la arrastra de izquierda a derecha, cerda por cerda
    if (fx > -1e8) {
      for (let i = 0; i < filas; i++) {
        const y = i * PASO;
        const xr = Math.min(W, fx + cerdas[i] + 190);        // el rocío sale despedido adelante
        if (xr > 0) ctx.drawImage(rocio, 0, y, xr, PASO, 0, y, xr, PASO);
      }
      for (let i = 0; i < filas; i++) {
        const y = i * PASO;
        const xc = Math.min(W, fx + cerdas[i]);
        if (xc > 0) ctx.drawImage(cuerpo, 0, y, xc, PASO, 0, y, xc, PASO);
      }
    }

    // 2) piezas sueltas (chorreos, gotas, aros), en orden de aparición
    for (const pz of guion.piezas) {
      if (pz.tipo === 'marca' || t < pz.t) continue;
      const [sx, sy, sw, sh] = pz.s;
      const p = clamp((t - pz.t) / pz.dur);
      if (pz.tipo === 'gota') {
        const e = outCubic(p);
        const [ox, oy] = pz.o!;
        const [dx, dy] = pz.d;
        let x = ox + (dx - ox) * e;
        let y = oy + (dy - oy) * e;
        const vx = dx - ox, vy = dy - oy, len = Math.hypot(vx, vy) || 1;
        const arco = (pz.arco ?? 0) * Math.sin(Math.PI * e);
        x += (-vy / len) * arco;
        y += (vx / len) * arco;
        const esc = 0.3 + 0.7 * e;
        ctx.globalAlpha = clamp(p * 5);
        ctx.drawImage(atlas, sx, sy, sw, sh, x + (sw * (1 - esc)) / 2, y + (sh * (1 - esc)) / 2, sw * esc, sh * esc);
        ctx.globalAlpha = 1;
      } else if (pz.tipo === 'chorreo') {
        const q = 1 - (1 - p) ** 2.4;                       // la gota se estira y se frena
        if (q > 0) ctx.drawImage(atlas, sx, sy, sw, sh * q + 1, pz.d[0], pz.d[1], sw, sh * q + 1);
      } else if (pz.tipo === 'aro') {
        const [cx, cy] = pz.c!;
        const e = inOutSine(p);
        ctx.save();
        if (p < 1) {
          ctx.beginPath();
          ctx.moveTo(cx, cy);
          ctx.arc(cx, cy, pz.R! * 1.5, pz.a0!, pz.a0! + Math.PI * 2 * e);
          ctx.closePath();
          ctx.clip();
        }
        ctx.drawImage(atlas, sx, sy, sw, sh, pz.d[0], pz.d[1], sw, sh);
        ctx.restore();
      }
    }

    // 3) las letras suben solas, de izquierda a derecha
    if (t >= tx.t) {
      const ancho = tx.x1 - tx.x0;
      const dur = tx.dur;
      for (let x = tx.x0 - 20; x < tx.x1 + 20; x += 6) {
        const retraso = tx.t + clamp((x - tx.x0) / ancho) * tx.escalonado;
        const p = clamp((t - retraso) / dur);
        if (p <= 0) continue;
        const e = outCubic(p);
        ctx.globalAlpha = e;
        ctx.drawImage(texto, x, 0, 6, H, x, (1 - e) * 22, 6, H);
      }
      ctx.globalAlpha = 1;
    }

    // 4) las marcas negras, al final: los garabatos se trazan y los puntos saltan
    for (const pz of guion.piezas) {
      if (pz.tipo !== 'marca' || t < pz.t) continue;
      const [sx, sy, sw, sh] = pz.s;
      const p = clamp((t - pz.t) / pz.dur);
      if (pz.modo === 'traza') {
        const e = inOutSine(p);
        ctx.drawImage(atlas, sx, sy, Math.max(1, sw * e), sh, pz.d[0], pz.d[1], Math.max(1, sw * e), sh);
      } else {
        const e = backOut(p);
        ctx.globalAlpha = clamp(p * 4);
        ctx.drawImage(atlas, sx, sy, sw, sh, pz.d[0] + (sw * (1 - e)) / 2, pz.d[1] + (sh * (1 - e)) / 2, sw * e, sh * e);
        ctx.globalAlpha = 1;
      }
    }
  }

  // ── reproducción ──
  let inicio = 0;
  let raf = 0;
  let terminada = false;

  function terminar() {
    if (terminada) return;
    terminada = true;
    cancelAnimationFrame(raf);
    dibujar(guion.total + 10);
    canvas.style.transition = `opacity ${CRUCE}ms ease`;
    imagen.style.transition = `opacity ${CRUCE}ms ease`;
    imagen.style.opacity = '1';
    canvas.style.opacity = '0';
    document.documentElement.classList.add('abertura-lista');
    setTimeout(() => canvas.remove(), CRUCE + 80);
  }

  function cuadro(ahora: number) {
    if (!canvas.isConnected) return;
    const t = ahora - inicio;
    dibujar(t);
    if (t >= guion.total) terminar();
    else raf = requestAnimationFrame(cuadro);
  }

  // un toque en el encabezado salta la animación
  canvas.addEventListener('click', terminar, { once: true });

  // para revisar cuadro por cuadro desde las pruebas
  (window as unknown as { __abertura: unknown }).__abertura = {
    total: guion.total,
    dibujar,
    parar: () => { cancelAnimationFrame(raf); terminada = true; },
  };

  dibujar(0);
  canvas.style.opacity = '1';
  inicio = performance.now() + 350;       // un respiro antes de empezar
  raf = requestAnimationFrame(cuadro);
}
