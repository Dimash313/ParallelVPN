const tau = Math.PI * 2;

function trace(ctx, steps, point) {
  ctx.beginPath();
  for (let step = 0; step <= steps; step++) {
    const [x, y] = point(step / steps);
    if (step === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
}

function flow(ctx, w, h, ink) {
  ctx.lineWidth = 0.7;
  for (let line = 0; line < 78; line++) {
    const t = line / 77 - .5;
    const shine = .19 + .44 * Math.pow(Math.cos(t * Math.PI), 3);
    ctx.strokeStyle = ink(shine);
    trace(ctx, 110, p => {
      const phase = p * 6.05 - 1.1;
      const envelope = Math.sin(Math.PI * (.12 + p * .81));
      const curl = t * (.32 + envelope * .93);
      const twist = Math.sin(phase) * .58 + Math.cos(phase * .62) * .32;
      return [
        w * (-.12 + p * 1.27 + curl * .17 * Math.cos(phase + t * .9)),
        h * (.76 - p * .46 + .19 * Math.sin(phase + .2) + curl * twist * 1.6),
      ];
    });
  }
}

function core(ctx, w, h, ink) {
  for (let line = 0; line < 33; line++) {
    const tilt = -1 + line / 16;
    const angle = -.52;
    ctx.strokeStyle = ink(.18 + .28 * (1 - Math.abs(tilt)));
    trace(ctx, 96, p => {
      const phase = p * tau;
      const x = Math.cos(phase) * w * (.28 + line * .002);
      const y = Math.sin(phase) * h * tilt * .43;
      return [w * .58 + x * Math.cos(angle) - y * Math.sin(angle),
        h * .51 + x * Math.sin(angle) + y * Math.cos(angle)];
    });
  }
}

function mesh(ctx, w, h, ink) {
  const project = (u, v) => [
    w * (.04 + u * .92 + .12 * Math.sin(v * 3 - .75)),
    h * (.04 + v * .88 + .12 * Math.sin(u * 8 + v * 3) * Math.sin(Math.PI * v)),
  ];
  for (let line = 0; line <= 25; line++) {
    const q = line / 25;
    ctx.strokeStyle = ink(.17 + .26 * Math.sin(Math.PI * q));
    trace(ctx, 70, p => project(p, q));
    trace(ctx, 70, p => project(q, p));
  }
}

function particles(ctx, w, h, ink) {
  for (let i = 0; i < 410; i++) {
    const t = i / 410;
    const scatter = Math.sin(i * 127.1) * Math.cos(i * 47.3);
    const band = i % 2 ? .12 : -.12;
    const x = w * (.06 + .94 * t + .05 * scatter);
    const y = h * (.68 - .49 * t + band + .19 * Math.sin(t * 8) + .35 * scatter);
    ctx.fillStyle = ink(.18 + .52 * Math.abs(Math.sin(i * 97.9)));
    ctx.beginPath();
    ctx.arc(x, y, .65 + .75 * Math.abs(scatter), 0, tau);
    ctx.fill();
  }
}

const scenes = { flow, core, mesh, particles };

// Rasterize geometry on size or theme changes. The ambient loop animates only
// the resulting layer. It has no frame callback or continuous canvas writes.
export function mountGeometry(canvas, family, isLight) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return () => {};
  const draw = () => {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (!w || !h) return;
    const scale = Math.min(devicePixelRatio || 1, 1.5, 1350 / w);
    canvas.width = Math.round(w * scale);
    canvas.height = Math.round(h * scale);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.lineWidth = .75;
    const rgb = isLight ? '36 36 40' : '216 218 225';
    scenes[family](ctx, w, h, alpha => `rgb(${rgb} / ${alpha * (isLight ? .62 : 1)})`);
  };
  const observer = new ResizeObserver(draw);
  observer.observe(canvas);
  return () => observer.disconnect();
}
