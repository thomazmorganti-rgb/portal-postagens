// Autenticação do Portal de conteúdo (Cloudflare Pages Functions).
// Usuários no KV "USUARIOS" (chave "u:<email>"); sessão em cookie assinado com HMAC (SESSAO_SEGREDO).
// O administrador é o e-mail em ADMIN_EMAIL; a primeira senha dele vem de ADMIN_SENHA_INICIAL.
const enc = new TextEncoder();
const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const deB64u = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((s.length + 3) % 4)), c => c.charCodeAt(0));
export const DURACAO = 30 * 24 * 3600;   // sessão de 30 dias

export const normEmail = e => String(e || '').trim().toLowerCase();
export const emailValido = e => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e);

export function json(obj, status = 200, extra = {}) {
  return new Response(JSON.stringify(obj), { status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...extra } });
}

async function hmac(segredo, dados) {
  const k = await crypto.subtle.importKey('raw', enc.encode(segredo), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return b64u(await crypto.subtle.sign('HMAC', k, enc.encode(dados)));
}
function igual(a, b) {   // comparação em tempo constante
  if (a.length !== b.length) return false;
  let r = 0; for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

export async function hashSenha(senha, saltB64) {
  const salt = saltB64 ? deB64u(saltB64) : crypto.getRandomValues(new Uint8Array(16));
  const k = await crypto.subtle.importKey('raw', enc.encode(senha), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: 100000 }, k, 256);
  return { hash: b64u(bits), salt: b64u(salt) };
}
export async function confereSenha(senha, u) {
  if (!u || !u.hash || !u.salt) return false;
  const { hash } = await hashSenha(senha, u.salt);
  return igual(hash, u.hash);
}

export async function lerUsuario(env, email) {
  const u = await env.USUARIOS.get('u:' + normEmail(email), 'json');
  return u || null;
}
export async function gravarUsuario(env, u) {
  await env.USUARIOS.put('u:' + normEmail(u.email), JSON.stringify(u));
}
export const ehAdmin = (env, email) => normEmail(email) === normEmail(env.ADMIN_EMAIL);

export async function criarSessao(env, u) {
  const corpo = b64u(enc.encode(JSON.stringify({ e: normEmail(u.email), v: u.versao || 1, exp: Math.floor(Date.now() / 1000) + DURACAO })));
  const tok = corpo + '.' + await hmac(env.SESSAO_SEGREDO, corpo);
  return `sessao=${tok}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${DURACAO}`;
}
export const apagarSessao = () => 'sessao=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0';

export async function usuarioDaSessao(request, env) {
  if (!env.SESSAO_SEGREDO || !env.USUARIOS) return null;
  const m = (request.headers.get('cookie') || '').match(/(?:^|;\s*)sessao=([^;]+)/);
  if (!m) return null;
  const [corpo, assin] = m[1].split('.');
  if (!corpo || !assin || !igual(assin, await hmac(env.SESSAO_SEGREDO, corpo))) return null;
  let s; try { s = JSON.parse(new TextDecoder().decode(deB64u(corpo))); } catch { return null; }
  if (!s.exp || s.exp < Date.now() / 1000) return null;
  const u = await lerUsuario(env, s.e);
  if (!u || u.ativo === false || (u.versao || 1) !== s.v) return null;   // senha trocada ou acesso removido derruba a sessão
  return { email: u.email, nome: u.nome || '', admin: ehAdmin(env, u.email), trocar: !!u.trocar };
}

// Limite de tentativas: 8 por 15 minutos por e-mail
export async function tentativas(env, email, somar) {
  const k = 't:' + normEmail(email), n = Number(await env.USUARIOS.get(k) || 0);
  if (somar) await env.USUARIOS.put(k, String(n + 1), { expirationTtl: 900 });
  return n;
}
export const zerarTentativas = (env, email) => env.USUARIOS.delete('t:' + normEmail(email));

export const senhaBoa = s => typeof s === 'string' && s.length >= 8 && s.length <= 200;
