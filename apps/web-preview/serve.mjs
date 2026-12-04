import { once } from 'node:events';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { extname } from 'node:path';
import { pathToFileURL } from 'node:url';

const root = new URL('../../', import.meta.url);
const routes = new Set(['/', '/cabinet/', '/connect/']);
const files = /^\/(?:apps\/web-preview\/(?:app\.mjs|copy\.mjs|web\.css)|design\/preview\/(?:locale|data|demo|records)\.mjs|design\/preview\/miniapp\.css|packages\/(?:branding|motion|ui)\/[a-z0-9.-]+)$/;
const types = { '.html': 'text/html', '.mjs': 'text/javascript', '.css': 'text/css',
  '.svg': 'image/svg+xml', '.png': 'image/png' };
const policy = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; worker-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'";

export async function startWebPreview({ port = 3000, host = '127.0.0.1' } = {}) {
  const server = createServer(async (request, response) => {
    const { pathname } = new URL(request.url, 'http://localhost');
    if (request.method !== 'GET' && request.method !== 'HEAD') {
      response.writeHead(404).end();
      return;
    }
    if (!pathname.endsWith('/') && routes.has(pathname + '/')) {
      response.writeHead(308, { Location: pathname + '/' }).end();
      return;
    }
    const path = routes.has(pathname) ? '/apps/web-preview/index.html' : pathname;
    const type = types[extname(path)];
    if ((!routes.has(pathname) && !files.test(path)) || !type) {
      response.writeHead(404).end();
      return;
    }
    try {
      const content = await readFile(new URL(path.slice(1), root));
      response.writeHead(200, {
        'Content-Type': type + (type.startsWith('image/') ? '' : '; charset=utf-8'),
        'Content-Length': content.length, 'X-Content-Type-Options': 'nosniff',
        'Content-Security-Policy': policy,
      }).end(request.method === 'HEAD' ? undefined : content);
    } catch {
      response.writeHead(404).end();
    }
  });
  server.listen(port, host);
  await once(server, 'listening');
  return server;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const host = process.env.HOST || '127.0.0.1';
  const server = await startWebPreview({ port: Number(process.env.PORT || 3000), host });
  console.log(`ParallelVPN web preview · http://${host}:${server.address().port}/`);
}
