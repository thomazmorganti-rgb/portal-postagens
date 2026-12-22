import { usuarioDaSessao, json } from '../lib/auth.js';

// Tudo no site exige login, menos a tela de entrar e a API de login.
const LIVRE = new Set(['/login', '/login.html', '/api/login', '/favicon.ico']);
const SO_ADMIN = ['/usuarios', '/usuarios.html', '/api/usuarios'];
const BLOQ = /^\/(lib|functions|tools|servidor)\//;   // código-fonte nunca é servido

export async function onRequest(ctx) {
  const { request, env } = ctx, url = new URL(request.url), p = url.pathname;
  if (BLOQ.test(p) || p.startsWith('/.')) return new Response('Não encontrado', { status: 404 });
  if (LIVRE.has(p)) return seguro(await ctx.next());
  const u = await usuarioDaSessao(request, env);
  if (!u) {
    if (p.startsWith('/api/') || /\.(json|jpg|png|svg)$/.test(p)) return json({ erro: 'login' }, 401);
    return Response.redirect(url.origin + '/login?volta=' + encodeURIComponent(p + url.search), 302);
  }
  ctx.data.usuario = u;
  if (u.trocar && !['/conta', '/conta.html', '/api/senha', '/api/eu', '/api/logout'].includes(p) && !p.startsWith('/thumbs/'))
    return p.startsWith('/api/') ? json({ erro: 'trocar_senha' }, 403) : Response.redirect(url.origin + '/conta', 302);
  if (SO_ADMIN.includes(p) && !u.admin) return p.startsWith('/api/') ? json({ erro: 'proibido' }, 403) : Response.redirect(url.origin + '/', 302);
  return seguro(await ctx.next(), true);
}

function seguro(resp, privado) {
  const r = new Response(resp.body, resp);
  r.headers.set('X-Frame-Options', 'DENY');
  r.headers.set('X-Content-Type-Options', 'nosniff');
  r.headers.set('Referrer-Policy', 'same-origin');
  if (privado) r.headers.set('Cache-Control', 'private, no-store');
  return r;
}
