import { once } from 'node:events';
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { extname } from 'node:path';
import { pathToFileURL } from 'node:url';

const root = new URL('../../', import.meta.url);
const assets = /^\/(?:apps\/admin-preview\/(?:app\.mjs|views\.mjs|copy\.mjs|model\.mjs|admin\.css)|design\/preview\/(?:locale|data|demo|records)\.mjs|design\/preview\/miniapp\.css|packages\/(?:branding|motion|ui)\/[a-z0-9.-]+)$/;
const types = { '.html': 'text/html', '.mjs': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' };
const csp = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; worker-src 'self'; connect-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'";

export async function startAdminPreview({ port = 3000 } = {}) {
  const server = createServer(async (request, response) => {
    const pathname = new URL(request.url, 'http://127.0.0.1').pathname;
    const path = pathname === '/' ? '/apps/admin-preview/index.html' : pathname;
    const type = types[extname(path)];
    if (!['GET', 'HEAD'].includes(request.method) || !type || (pathname !== '/' && !assets.test(path))) {
      response.writeHead(404).end();
      return;
    }
    try {
      const content = await readFile(new URL(`.${path}`, root));
      response.writeHead(200, {
        'Content-Type': type + '; charset=utf-8',
        'Content-Length': content.length,
        'Content-Security-Policy': csp,
        'X-Content-Type-Options': 'nosniff',
        'Cache-Control': 'no-store',
      }).end(request.method === 'HEAD' ? undefined : content);
    } catch {
      response.writeHead(404).end();
    }
  });
  server.listen(port, '127.0.0.1');
  await once(server, 'listening');
  return server;
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  const server = await startAdminPreview({ port: Number(process.env.PORT || 3000) });
  console.log(`ParallelVPN Admin demo · http://127.0.0.1:${server.address().port}/`);
}
