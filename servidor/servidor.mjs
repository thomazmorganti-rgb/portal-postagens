// Servidor do Portal de conteúdo para VPS (Node 20+, sem dependências).
// Serve o site da pasta do repositório e roda as mesmas rotas de login de functions/ (escritas para o Cloudflare),
// trocando o KV do Cloudflare por um arquivo JSON local.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DADOS = process.env.PORTAL_DADOS || '/var/lib/portal-conteudo/usuarios.json';
const PORTA = Number(process.env.PORTA || 8787);
const HOST = process.env.HOST || '127.0.0.1';

// ---------- KV em arquivo (get/put/delete/list, com expiração) ----------
let mem = {};
try { mem = JSON.parse(fs.readFileSync(DADOS, 'utf8')); } catch {}
let gravando = Promise.resolve();
function salvar() {
  const tmp = DADOS + '.tmp', txt = JSON.stringify(mem);
  gravando = gravando.then(() => fs.promises.mkdir(path.dirname(DADOS), { recursive: true }))
    .then(() => fs.promises.writeFile(tmp, txt, { mode: 0o600 })).then(() => fs.promises.rename(tmp, DADOS))
    .catch(e => console.error('Erro ao gravar usuários:', e));
  return gravando;
}
const vivo = k => { const r = mem[k]; if (!r) return null; if (r.exp && r.exp < Date.now()) { delete mem[k]; return null; } return r; };
const KV = {
  async get(k, tipo) { const r = vivo(k); if (!r) return null; return tipo === 'json' ? JSON.parse(r.v) : r.v; },
  async put(k, v, o = {}) { mem[k] = { v: String(v), exp: o.expirationTtl ? Date.now() + o.expirationTtl * 1000 : 0 }; await salvar(); },
  async delete(k) { delete mem[k]; await salvar(); },
  async list({ prefix = '' } = {}) { return { keys: Object.keys(mem).filter(k => k.startsWith(prefix) && vivo(k)).map(name => ({ name })), list_complete: true }; }
};
const env = { ...process.env, USUARIOS: KV };

// ---------- Rotas ----------
const middleware = (await import(pathToFileURL(path.join(RAIZ, 'functions/_middleware.js')))).onRequest;
const rotas = {};
for (const f of fs.readdirSync(path.join(RAIZ, 'functions/api')).filter(f => f.endsWith('.js')))
  rotas['/api/' + f.slice(0, -3)] = await import(pathToFileURL(path.join(RAIZ, 'functions/api', f)));

const TIPOS = { '.html': 'text/html; charset=utf-8', '.json': 'application/json; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.webp': 'image/webp', '.ico': 'image/x-icon', '.txt': 'text/plain; charset=utf-8' };
const ESCONDIDO = /^\/(servidor|node_modules|\.git)(\/|$)|^\/package(-lock)?\.json$|^\/README\.md$/;

async function estatico(p) {
  let rel = decodeURIComponent(p);
  if (rel.endsWith('/')) rel += 'index.html';
  let arq = path.join(RAIZ, path.normalize(rel));
  if (!arq.startsWith(RAIZ + path.sep)) return new Response('Não encontrado', { status: 404 });
  try { if (!path.extname(arq) && fs.statSync(arq + '.html').isFile()) arq += '.html'; } catch {}
  try {
    const st = await fs.promises.stat(arq); if (!st.isFile()) throw 0;
    return new Response(fs.readFileSync(arq), { headers: { 'content-type': TIPOS[path.extname(arq).toLowerCase()] || 'application/octet-stream' } });
  } catch { return new Response('Não encontrado', { status: 404 }); }
}

async function atender(request) {
  const url = new URL(request.url), p = url.pathname;
  if (ESCONDIDO.test(p)) return new Response('Não encontrado', { status: 404 });
  const ctx = { request, env, data: {}, params: {},
    next: async () => {
      const m = rotas[p];
      if (m) {
        const fn = m['onRequest' + request.method[0] + request.method.slice(1).toLowerCase()] || m.onRequest;
        return fn ? fn(ctx) : new Response('Método não permitido', { status: 405 });
      }
      if (p.startsWith('/api/')) return new Response('Não encontrado', { status: 404 });
      if (request.method !== 'GET' && request.method !== 'HEAD') return new Response('Método não permitido', { status: 405 });
      return estatico(p);
    } };
  return middleware(ctx);
}

http.createServer(async (req, res) => {
  try {
    const proto = req.headers['x-forwarded-proto'] || 'http', host = req.headers['x-forwarded-host'] || req.headers.host || 'localhost';
    const corpo = ['GET', 'HEAD'].includes(req.method) ? undefined : await new Promise((ok, erro) => {
      const partes = []; let n = 0;
      req.on('data', c => { n += c.length; if (n > 1e6) { erro(new Error('grande')); req.destroy(); } else partes.push(c); });
      req.on('end', () => ok(Buffer.concat(partes))); req.on('error', erro);
    });
    const headers = new Headers();
    for (const [k, v] of Object.entries(req.headers)) if (v != null) headers.set(k, Array.isArray(v) ? v.join(', ') : v);
    const r = await atender(new Request(proto + '://' + host + req.url, { method: req.method, headers, body: corpo }));
    const h = {};
    r.headers.forEach((v, k) => { h[k] = v; });
    const sc = r.headers.getSetCookie?.(); if (sc && sc.length) h['set-cookie'] = sc;
    res.writeHead(r.status, h);
    res.end(req.method === 'HEAD' ? undefined : Buffer.from(await r.arrayBuffer()));
  } catch (e) {
    console.error(e); if (!res.headersSent) res.writeHead(500, { 'content-type': 'text/plain; charset=utf-8' }); res.end('Erro no servidor');
  }
}).listen(PORTA, HOST, () => console.log(`Portal de conteúdo em http://${HOST}:${PORTA} (dados de usuários em ${DADOS})`));
