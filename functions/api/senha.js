import { json, lerUsuario, gravarUsuario, confereSenha, hashSenha, criarSessao, senhaBoa } from '../../lib/auth.js';

export async function onRequestPost({ request, env, data }) {
  let b; try { b = await request.json(); } catch { return json({ erro: 'dados' }, 400); }
  const u = await lerUsuario(env, data.usuario.email);
  if (!u || !(await confereSenha(String(b.atual || ''), u))) return json({ erro: 'senha_atual' }, 401);
  if (!senhaBoa(b.nova)) return json({ erro: 'senha_curta' }, 400);
  if (b.nova === b.atual) return json({ erro: 'senha_igual' }, 400);
  Object.assign(u, await hashSenha(b.nova), { trocar: false, versao: (u.versao || 1) + 1 });
  await gravarUsuario(env, u);
  return json({ ok: true }, 200, { 'set-cookie': await criarSessao(env, u) });
}
