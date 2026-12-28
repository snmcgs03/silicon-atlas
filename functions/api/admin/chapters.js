// GET /api/admin/chapters : what readers read, per lesson; ratings and reports per chapter (owner only).
import { requireUser, isAdmin, json, fail } from '../../../server/lib.js';
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  if (!isAdmin(env, user)) return fail(403, 'Only the site owner can see this.');
  const all = async (sql) => ((await env.DB.prepare(sql).all().catch(() => ({ results: [] }))).results || []);
  return json({
    reads: await all(`SELECT j.key AS k, COUNT(*) AS n FROM progress p, json_each(p.data, '$."atlas.read"') j GROUP BY j.key`),
    ratings: await all('SELECT page, anchor, SUM(value = 1) AS up, SUM(value = -1) AS down FROM ratings GROUP BY page, anchor'),
    reports: await all("SELECT page, anchor, COUNT(*) AS n FROM reports WHERE status = 'open' GROUP BY page, anchor"),
    readers: (await all('SELECT COUNT(*) AS n FROM progress'))[0]?.n || 0,
  });
}
