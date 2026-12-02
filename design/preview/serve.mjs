import { once } from 'node:events';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const defaultRoot = fileURLToPath(new URL('../../', import.meta.url));
const types = {
  '.html': 'text/html; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
};
const publicFiles = /^\/(?:design\/preview\/(?:index\.html|app\.mjs|locale\.mjs|demo\.mjs|preferences\.mjs|data\.mjs|records\.mjs|miniapp\.css)|packages\/(?:ui|motion|branding)\/[a-z0-9.-]+)$/;

export async function startPreview({ port = 3000, lan = false, development = false, source = defaultRoot } = {}) {
  const root = resolve(source);
  const server = createServer(async (request, response) => {
    const { pathname, searchParams } = new URL(request.url, 'http://localhost');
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
    if (!file.startsWith(root + sep)) {
      response.writeHead(404).end('Not found');
      return;
    }
    try {
      let content = await readFile(file);
      if (development && path === '/design/preview/index.html' && searchParams.get('mode') === 'development') {
        content = Buffer.from(content.toString('utf8').replace('<html ', '<html data-preview="development" '));
      }
      response.setHeader('Content-Length', content.length);
      response.writeHead(200, { 'Content-Type': type, 'X-Content-Type-Options': 'nosniff' });
      response.end(content);
    } catch {
      response.writeHead(404).end('Not found');
    }
  });

  server.listen(port, lan ? '0.0.0.0' : '127.0.0.1');
  await once(server, 'listening');
  return server;
}

export function previewUrl(server) {
  return `http://127.0.0.1:${server.address().port}/design/preview/`;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const flags = process.argv.slice(2);
  if (flags.some(flag => !['--lan', '--dev-scenarios'].includes(flag))) {
    throw new Error('Usage: node serve.mjs [--lan] [--dev-scenarios]');
  }
  const server = await startPreview({
    lan: flags.includes('--lan'), development: flags.includes('--dev-scenarios'),
    port: Number(process.env.PORT || 3000),
  });
  console.log(`Development preview: ${previewUrl(server)} (bound to ${server.address().address})`);
}
