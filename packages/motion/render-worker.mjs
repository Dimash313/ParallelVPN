import { createRenderer } from './geometry.mjs';

let renderer;
self.addEventListener('message', ({ data }) => {
  if (data.type === 'init') renderer = createRenderer(data.surface, data.options);
  if (data.type === 'resize') renderer.resize(data.size);
  if (data.type === 'appearance') renderer.update(data.appearance);
});
