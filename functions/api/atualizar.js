import { json } from '../../lib/auth.js';
// Atualização avulsa: dispara a tarefa do Claude pelo gatilho de API. O token fica só no Cloudflare (ROUTINE_TOKEN).
const ESPERA = 10 * 60 * 1000;

export async function onRequestGet({ env }) {
  return json({ ok: true, ultimo: Number(await env.USUARIOS.get('sys:ultima_atualizacao') || 0), ativo: !!(env.ROUTINE_URL && env.ROUTINE_TOKEN) });
}

export async function onRequestPost({ env, data }) {
  if (!env.ROUTINE_URL || !env.ROUTINE_TOKEN) return json({ erro: 'config' }, 500);
  const ultimo = Number(await env.USUARIOS.get('sys:ultima_atualizacao') || 0);
  if (Date.now() - ultimo < ESPERA) return json({ ok: false, motivo: 'recente', ultimo });
  await env.USUARIOS.put('sys:ultima_atualizacao', String(Date.now()));
  let r;
  try {
    r = await fetch(env.ROUTINE_URL, {
    method: 'POST',
    headers: { Authorization: 'Bearer ' + env.ROUTINE_TOKEN, 'anthropic-version': '2026-10-21', 'content-type': 'application/json' },
    body: JSON.stringify({ text: `Atualização avulsa pedida no Portal de conteúdo por ${data.usuario.email}.` })
    });
  } catch { r = { ok: false, status: 0 }; }
  if (r.ok) return json({ ok: true, ultimo: Date.now() });
  await env.USUARIOS.put('sys:ultima_atualizacao', String(ultimo));
  return json({ ok: false, motivo: r.status === 429 ? 'limite' : 'erro', codigo: r.status });
}
