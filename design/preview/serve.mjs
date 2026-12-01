import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../../', import.meta.url));
const types = {
  '.html': 'text/html; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.webp': 'image/webp',
};
const publicFiles = /^\/(?:design\/preview\/(?:index\.html|app\.mjs|locale\.mjs|demo\.mjs|preferences\.mjs)|packages\/(?:ui|motion|branding)\/[a-z0-9.-]+)$/;

createServer(async (request, response) => {
  const { pathname } = new URL(request.url, 'http://localhost');
  if (pathname === '/' || pathname === '/design/preview') {
    response.writeHead(302, { Location: '/design/preview/' }).end();
    return;
  }
  const path = pathname === '/design/preview/' ? pathname + 'index.html' : pathname;
  const type = types[extname(path)];
  if (!publicFiles.test(path) || !type) {
    response.writeHead(404).end('Not found');
    return;
  }
  const file = resolve(root, '.' + path);
  if (!file.startsWith(resolve(root) + sep)) {
    response.writeHead(404).end('Not found');
    return;
  }
  try {
    const content = await readFile(file);
    response.writeHead(200, { 'Content-Type': type, 'X-Content-Type-Options': 'nosniff' });
    response.end(content);
  } catch {
    response.writeHead(404).end('Not found');
  }
}).listen(Number(process.env.PORT || 3000), '0.0.0.0');
