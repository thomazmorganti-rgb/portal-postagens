import { json, normEmail, emailValido, lerUsuario, gravarUsuario, hashSenha, senhaBoa, ehAdmin } from '../../lib/auth.js';
// Só o administrador chega aqui (o _middleware barra os demais).

export async function onRequestGet({ env }) {
  const l = [];
  let cursor;
  do {
    const r = await env.USUARIOS.list({ prefix: 'u:', cursor });
    for (const k of r.keys) { const u = await env.USUARIOS.get(k.name, 'json'); if (u) l.push({ email: u.email, nome: u.nome || '', ativo: u.ativo !== false, trocar: !!u.trocar, criado: u.criado || '', ultimoAcesso: u.ultimoAcesso || '', admin: ehAdmin(env, u.email) }); }
    cursor = r.list_complete ? null : r.cursor;
  } while (cursor);
  l.sort((a, b) => (b.admin - a.admin) || a.email.localeCompare(b.email));
  return json({ ok: true, usuarios: l });
}

// acao: "criar" (email, nome, senha), "senha" (email, senha: nova senha provisória), "ativo" (email, ativo: true/false), "excluir" (email)
export async function onRequestPost({ request, env }) {
  let b; try { b = await request.json(); } catch { return json({ erro: 'dados' }, 400); }
  const email = normEmail(b.email);
  if (!emailValido(email)) return json({ erro: 'email' }, 400);
  if (ehAdmin(env, email) && b.acao !== 'criar') return json({ erro: 'admin' }, 400);
  const u = await lerUsuario(env, email);
  if (b.acao === 'criar') {
    if (u) return json({ erro: 'existe' }, 409);
    if (!senhaBoa(b.senha)) return json({ erro: 'senha_curta' }, 400);
    await gravarUsuario(env, { email, nome: String(b.nome || '').slice(0, 80), ...(await hashSenha(b.senha)), trocar: true, versao: 1, ativo: true, criado: new Date().toISOString() });
    return json({ ok: true });
  }
  if (!u) return json({ erro: 'nao_existe' }, 404);
  if (b.acao === 'senha') {
    if (!senhaBoa(b.senha)) return json({ erro: 'senha_curta' }, 400);
    Object.assign(u, await hashSenha(b.senha), { trocar: true, versao: (u.versao || 1) + 1 });
  } else if (b.acao === 'ativo') {
    u.ativo = !!b.ativo; u.versao = (u.versao || 1) + 1;
  } else if (b.acao === 'excluir') {
    await env.USUARIOS.delete('u:' + email); return json({ ok: true });
  } else return json({ erro: 'acao' }, 400);
  await gravarUsuario(env, u);
  return json({ ok: true });
}
