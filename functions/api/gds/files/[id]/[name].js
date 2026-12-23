// GET /api/gds/files/<id>/<name> : download a result file (owner only).
import { requireUser, fail } from '../../../../../server/lib.js';
export async function onRequestGet({ request, env, params }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  const f = await env.DB.prepare('SELECT f.name, f.type, f.data FROM job_files f JOIN jobs j ON j.id = f.job_id WHERE f.job_id = ? AND f.name = ? AND j.user_id = ?')
    .bind(params.id, params.name, user.id).first();
  if (!f) return fail(404, 'No such file.');
  const inline = f.type === 'image/png' || f.type === 'text/plain';
  const body = f.data instanceof ArrayBuffer ? f.data : new Uint8Array(f.data);
  return new Response(body, { headers: { 'content-type': f.type, 'cache-control': 'private, max-age=3600', 'x-content-type-options': 'nosniff',
    'content-disposition': `${inline ? 'inline' : 'attachment'}; filename="${params.id}-${f.name}"` } });
}
