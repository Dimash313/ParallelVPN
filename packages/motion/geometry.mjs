// Scene geometry is prepared only on resize. Frames stream vertices into a
// few batched paths. Canvas size, scene complexity and refresh rate are bounded.
export const loopMs = 18_000;
const tau = Math.PI * 2;
const tones = [.14, .22, .33, .44, .56, .68];
const palettes = {
  dark: tones.map(alpha => `rgb(224 226 232 / ${alpha})`),
  light: tones.map(alpha => `rgb(34 36 42 / ${alpha * .61})`),
};

function strokeStrands(ctx, colors, count, steps, group, vertex) {
  for (let tone = 0; tone < colors.length; tone++) {
    ctx.beginPath();
    for (let index = 0; index < count; index++) {
      if (group(index) !== tone) continue;
      const offset = index * (steps + 1);
      vertex(offset, true);
      for (let step = 1; step <= steps; step++) vertex(offset + step, false);
    }
    ctx.strokeStyle = colors[tone];
    ctx.stroke();
  }
}

function flow(width, height, compact, fallback) {
  const count = fallback ? 36 : compact ? 48 : 67;
  const steps = fallback ? 29 : compact ? 37 : 55;
  const vertices = new Float32Array(count * (steps + 1) * 6);
  for (let line = 0; line < count; line++) {
    const strand = line / (count - 1) - .5;
    for (let step = 0; step <= steps; step++) {
      const u = step / steps;
      const phase = 6.15 * u - 1.22;
      const envelope = Math.sin(Math.PI * (.10 + .83 * u));
      const curl = strand * (.34 + .96 * envelope);
      const travel = 9.3 * u + strand * 1.9;
      const swell = .015 + envelope * .075;
      const twist = .58 * Math.sin(phase) + .32 * Math.cos(phase * .62);
      const j = (line * (steps + 1) + step) * 6;
      vertices[j] = width * (-.14 + u * 1.27 + curl * .17 * Math.cos(phase + strand * .9));
      vertices[j + 1] = height * (.74 - .46 * u + .188 * Math.sin(phase + .2) + curl * twist * 1.6);
      vertices[j + 2] = width * .052 * envelope * Math.cos(travel) * (strand + .31);
      vertices[j + 3] = width * .052 * envelope * Math.sin(travel) * (strand + .31);
      vertices[j + 4] = height * swell * Math.sin(travel) * (.72 + strand * .84);
      vertices[j + 5] = height * swell * Math.cos(travel) * (.72 + strand * .84);
    }
  }
  const group = line => 1 + Math.floor((1 - Math.abs(2 * line / (count - 1) - 1)) * 4.99);
  return (ctx, phase, colors) => {
    const c = Math.cos(phase);
    const s = Math.sin(phase);
    ctx.lineWidth = .67;
    strokeStrands(ctx, colors, count, steps, group, (index, start) => {
      const j = index * 6;
      const x = vertices[j] + c * vertices[j + 2] + s * vertices[j + 3];
      const y = vertices[j + 1] + c * vertices[j + 4] - s * vertices[j + 5];
      if (start) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
  };
}

function core(width, height, compact, fallback) {
  const count = fallback ? 14 : compact ? 17 : 23;
  const steps = fallback ? 34 : compact ? 42 : 60;
  const radius = Math.min(width * .46, height * .42);
  const centerX = width * .65;
  const centerY = height * .51;
  const vertices = new Float32Array(count * (steps + 1) * 3);
  for (let orbit = 0; orbit < count; orbit++) {
    const incline = -.77 + orbit / (count - 1) * 1.54;
    const r = 1 - .18 * Math.abs(incline);
    for (let step = 0; step <= steps; step++) {
      const angle = tau * step / steps;
      const along = Math.cos(angle) * r;
      const across = Math.sin(angle) * r;
      const j = (orbit * (steps + 1) + step) * 3;
      vertices[j] = along;
      vertices[j + 1] = across * Math.cos(incline);
      vertices[j + 2] = across * Math.sin(incline);
    }
  }
  const group = orbit => orbit === 0 || orbit === count - 1 ? 4 : (orbit % 3 ? 1 : 2);
  return (ctx, phase, colors) => {
    const yaw = phase + .56;
    const pitch = -.31 + Math.sin(phase) * .18;
    const sy = Math.sin(yaw);
    const cy = Math.cos(yaw);
    const sp = Math.sin(pitch);
    const cp = Math.cos(pitch);
    ctx.lineWidth = .8;
    strokeStrands(ctx, colors, count, steps, group, (index, start) => {
      const j = index * 3;
      const x = vertices[j] * cy + vertices[j + 2] * sy;
      const z = vertices[j + 2] * cy - vertices[j] * sy;
      const y = vertices[j + 1] * cp - z * sp;
      const perspective = 1 / (1.28 - .36 * (z * cp + vertices[j + 1] * sp));
      const px = centerX + (x + y * .29) * radius * perspective;
      const py = centerY + (y - x * .29) * radius * perspective;
      if (start) ctx.moveTo(px, py);
      else ctx.lineTo(px, py);
    });
  };
}

function mesh(width, height, compact, fallback) {
  const across = fallback ? 12 : compact ? 14 : 19;
  const count = across * 2;
  const steps = fallback ? 22 : compact ? 25 : 38;
  const vertices = new Float32Array(count * (steps + 1) * 5);
  for (let line = 0; line < count; line++) {
    for (let step = 0; step <= steps; step++) {
      const q = (line % across) / (across - 1);
      const p = step / steps;
      const [u, v] = line < across ? [p, q] : [q, p];
      const phase = u * 8.1 + v * 6.2;
      const j = (line * (steps + 1) + step) * 5;
      const shape = Math.sin(Math.PI * v) * (.68 + .32 * u);
      vertices[j] = width * (.04 + u * (.73 + .22 * v) + .12 * (1 - v));
      vertices[j + 1] = height * (.22 + .62 * v - .17 * u);
      vertices[j + 2] = shape * Math.sin(phase);
      vertices[j + 3] = shape * Math.cos(phase);
      vertices[j + 4] = Math.sin(5.5 * u - 8.4 * v) * shape * .046;
    }
  }
  const group = line => line % 5 === 0 ? 2 : 1;
  return (ctx, phase, colors) => {
    const c = Math.cos(phase);
    const s = Math.sin(phase);
    ctx.lineWidth = .72;
    strokeStrands(ctx, colors, count, steps, group, (index, start) => {
      const j = index * 5;
      const depth = .15 * (vertices[j + 2] * c + vertices[j + 3] * s) + vertices[j + 4];
      const x = vertices[j] + depth * width * .13;
      const y = vertices[j + 1] - depth * height;
      if (start) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
  };
}

function particles(width, height, compact, fallback) {
  const count = fallback ? 84 : compact ? 142 : 242;
  const groups = [[], [], [], [], [], []];
  for (let index = 0; index < count; index++) {
    const t = index / count;
    const scatter = Math.sin(index * 127.1) * Math.cos(index * 47.3);
    const band = index % 2 ? .102 : -.102;
    const phase = index * 2.399963;
    groups[1 + index % 5].push({
      x: width * (.06 + .91 * t + .061 * scatter),
      y: height * (.72 - .49 * t + band + .12 * Math.sin(t * 7.4) + .25 * scatter),
      dx: width * (.019 + .028 * Math.abs(scatter)),
      dy: height * (.032 + .057 * Math.abs(Math.sin(index * 14.4))),
      c: Math.cos(phase),
      s: Math.sin(phase),
      radius: .55 + Math.abs(scatter) * 1.05,
      harmonic: index % 3 === 0,
    });
  }
  return (ctx, phase, colors) => {
    const c = Math.cos(phase);
    const s = Math.sin(phase);
    const c2 = c * c - s * s;
    const s2 = 2 * s * c;
    for (let tone = 1; tone < colors.length; tone++) {
      ctx.beginPath();
      for (const particle of groups[tone]) {
        const cos = particle.harmonic ? c2 : c;
        const sin = particle.harmonic ? s2 : s;
        const x = particle.x + particle.dx * (particle.c * cos - particle.s * sin);
        const y = particle.y + particle.dy * (particle.s * cos + particle.c * sin);
        ctx.moveTo(x + particle.radius, y);
        ctx.arc(x, y, particle.radius, 0, tau);
      }
      ctx.fillStyle = colors[tone];
      ctx.fill();
    }
  };
}

const scenes = { flow, core, mesh, particles };

export function createGeometry(family, width, height, { fallback = false } = {}) {
  const effect = scenes[family](width, height, width < 525, fallback);
  return (ctx, phase, theme) => effect(ctx, phase, palettes[theme]);
}

export function createRenderer(canvas, { family, mirror, theme, fallback = false }) {
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Canvas 2D is unavailable');
  const frameMs = 1000 / (fallback ? (family === 'particles' ? 10 : 12) : 30);
  const maxPixels = fallback ? 72_000 : 320_000;
  const maxPixelRatio = fallback ? .62 : 1.15;
  // The low-rate Canvas 2D renderer wakes only for a paint.
  const useTimer = fallback || !globalThis.requestAnimationFrame;
  const requestFrame = useTimer
    ? callback => setTimeout(() => callback(performance.now()), frameMs)
    : globalThis.requestAnimationFrame.bind(globalThis);
  const cancelFrame = useTimer ? clearTimeout : globalThis.cancelAnimationFrame.bind(globalThis);
  let effect;
  let enabled = false;
  let phaseTime = 0;
  let previous;
  let frame;
  let width = 0;
  let height = 0;
  let currentTheme = theme;

  const draw = () => {
    if (!effect) return;
    ctx.clearRect(0, 0, width, height);
    effect(ctx, phaseTime / loopMs * tau, currentTheme);
  };

  function tick(now) {
    previous ??= now;
    const elapsed = now - previous;
    if (useTimer || elapsed >= frameMs - 1) {
      phaseTime = (phaseTime + Math.min(elapsed, 120)) % loopMs;
      previous = now;
      draw();
    }
    frame = requestFrame(tick);
  }

  function schedule() {
    if (enabled && effect) {
      if (frame === undefined) {
        if (useTimer) previous = performance.now();
        frame = requestFrame(tick);
      }
    } else if (frame !== undefined) {
      cancelFrame(frame);
      frame = undefined;
      previous = undefined;
    }
  }

  return {
    resize(size) {
      ({ width, height } = size);
      if (!width || !height) {
        effect = undefined;
        schedule();
        return;
      }
      const scale = Math.min(size.pixelRatio, maxPixelRatio, Math.sqrt(maxPixels / (width * height)));
      canvas.width = Math.max(1, Math.floor(width * scale));
      canvas.height = Math.max(1, Math.floor(height * scale));
      const x = canvas.width / width;
      ctx.setTransform(mirror ? -x : x, 0, 0, canvas.height / height, mirror ? canvas.width : 0, 0);
      effect = createGeometry(family, width, height, { fallback });
      draw();
      schedule();
    },
    update({ mode, theme: nextTheme }) {
      const repaint = nextTheme !== currentTheme || (mode === 'off' && phaseTime !== 0);
      currentTheme = nextTheme;
      enabled = mode === 'on';
      if (mode === 'off') phaseTime = 0;
      if (repaint) draw();
      schedule();
    },
    dispose() {
      enabled = false;
      schedule();
    },
  };
}

function workerRenderer(canvas, options, fallback) {
  if (typeof Worker !== 'function' || !canvas.transferControlToOffscreen) return null;
  const worker = new Worker(new URL('./render-worker.mjs', import.meta.url), { type: 'module' });
  try {
    const surface = canvas.transferControlToOffscreen();
    worker.addEventListener('error', event => {
      event.preventDefault();
      fallback();
    }, { once: true });
    worker.postMessage({ type: 'init', surface, options }, [surface]);
  } catch (error) {
    worker.terminate();
    throw error;
  }
  return {
    resize: size => worker.postMessage({ type: 'resize', size }),
    update: appearance => worker.postMessage({ type: 'appearance', appearance }),
    dispose: () => worker.terminate(),
  };
}

export function mountGeometry(canvas, options) {
  let target = canvas;
  let renderer;
  let appearance = { mode: 'off', theme: options.theme };
  let visible = true;
  let size;
  let disposed = false;

  const sync = () => renderer?.update({
    theme: appearance.theme,
    mode: !visible && appearance.mode === 'on' ? 'paused' : appearance.mode,
  });

  function useMainThread() {
    try {
      renderer = createRenderer(target, { ...options, fallback: true });
    } catch {
      // The card's CSS background remains available without a canvas context.
      renderer = undefined;
    }
  }

  function fallback() {
    if (disposed) return;
    renderer?.dispose();
    const replacement = target.cloneNode();
    resize.unobserve(target);
    target.replaceWith(replacement);
    target = replacement;
    useMainThread();
    if (size) renderer?.resize(size);
    sync();
    resize.observe(target);
  }

  const resize = new ResizeObserver(([entry]) => {
    const { width, height } = entry.contentRect;
    size = { width, height, pixelRatio: devicePixelRatio || 1 };
    renderer?.resize(size);
  });

  try {
    renderer = workerRenderer(canvas, options, fallback);
    if (!renderer) useMainThread();
  } catch {
    fallback();
  }
  resize.observe(target);
  const intersection = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  });
  intersection.observe(target.parentElement);

  return {
    update(next) {
      if (next.mode === appearance.mode && next.theme === appearance.theme) return;
      appearance = next;
      sync();
    },
    dispose() {
      disposed = true;
      resize.disconnect();
      intersection.disconnect();
      renderer?.dispose();
    },
  };
}
