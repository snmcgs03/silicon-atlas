// POST /api/profile {name, designation, consent} : the one-screen profile after the first sign-in.
import { requireUser, json, fail, now } from '../../server/lib.js';
export const DESIGNATIONS = ['student', 'fresher', 'engineer', 'lead', 'manager', 'teacher', 'other'];
export async function onRequestPost({ request, env }) {
  const { user, error } = await requireUser(env, request, true); if (error) return error;
  let b; try { b = await request.json(); } catch (e) { return fail(400, 'Not JSON.'); }
  const name = typeof b.name === 'string' ? b.name.replace(/\s+/g, ' ').trim().slice(0, 80) : '';
  if (name.length < 2) return fail(400, 'Please enter your name.');
  const des = b.designation ? String(b.designation) : null;
  if (des !== null && !DESIGNATIONS.includes(des)) return fail(400, 'Unknown designation.');
  if (b.consent !== true && !user.consent) return fail(400, 'Please accept the privacy notice to continue.');
  await env.DB.prepare('UPDATE users SET name = ?, designation = ?, consent = COALESCE(consent, ?) WHERE id = ?').bind(name, des, now(), user.id).run();
  return json({ ok: true });
}
