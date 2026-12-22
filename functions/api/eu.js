import { json } from '../../lib/auth.js';
export const onRequestGet = ({ data }) => json({ ok: true, ...data.usuario });
