import { json, normEmail, lerUsuario, gravarUsuario, confereSenha, hashSenha, criarSessao, ehAdmin, tentativas, zerarTentativas } from '../../lib/auth.js';

export async function onRequestPost({ request, env }) {
  if (!env.USUARIOS || !env.SESSAO_SEGREDO || !env.ADMIN_EMAIL) return json({ erro: 'config' }, 500);
  let b; try { b = await request.json(); } catch { return json({ erro: 'dados' }, 400); }
  const email = normEmail(b.email), senha = String(b.senha || '');
  if (!email || !senha) return json({ erro: 'dados' }, 400);
  if (await tentativas(env, email) >= 8) return json({ erro: 'tentativas' }, 429);
  let u = await lerUsuario(env, email);
  // Primeiro acesso do administrador: senha inicial definida no Cloudflare, trocada logo em seguida
  if (!u && ehAdmin(env, email) && env.ADMIN_SENHA_INICIAL && senha === env.ADMIN_SENHA_INICIAL) {
    u = { email, nome: 'Administrador', ...(await hashSenha(senha)), trocar: true, versao: 1, ativo: true, criado: new Date().toISOString() };
    await gravarUsuario(env, u);
  }
  if (!u || u.ativo === false || !(await confereSenha(senha, u))) {
    await tentativas(env, email, true);
    return json({ erro: 'senha' }, 401);
  }
  await zerarTentativas(env, email);
  u.ultimoAcesso = new Date().toISOString(); await gravarUsuario(env, u);
  return json({ ok: true, trocar: !!u.trocar }, 200, { 'set-cookie': await criarSessao(env, u) });
}
