// GET /api/admin/stats : totals for the site owner (e-mail listed in ADMIN_EMAILS). Counts only.
import { requireUser, isAdmin, json, fail } from '../../../server/lib.js';
export async function onRequestGet({ request, env }) {
  const { user, error } = await requireUser(env, request); if (error) return error;
  if (!isAdmin(env, user)) return fail(403, 'Only the site owner can see this.');
  const day = (d) => new Date(Date.now() - d * 86400000).toISOString().slice(0, 10);
  const one = (sql, ...a) => env.DB.prepare(sql).bind(...a).first();
  const all = (sql, ...a) => env.DB.prepare(sql).bind(...a).all().then((r) => r.results || []);
  const t30 = Math.floor(Date.now() / 1000) - 30 * 86400;
  return json({
    users: (await one('SELECT COUNT(*) AS n FROM users WHERE consent IS NOT NULL')).n,
    newLast30: (await one('SELECT COUNT(*) AS n FROM users WHERE consent IS NOT NULL AND created > ?', t30)).n,
    activeToday: (await one('SELECT COUNT(*) AS n FROM activity WHERE day = ?', day(0))).n,
    active7: (await one('SELECT COUNT(DISTINCT user_id) AS n FROM activity WHERE day >= ?', day(6))).n,
    active30: (await one('SELECT COUNT(DISTINCT user_id) AS n FROM activity WHERE day >= ?', day(29))).n,
    byDesignation: await all("SELECT COALESCE(designation, 'not given') AS k, COUNT(*) AS n FROM users WHERE consent IS NOT NULL GROUP BY k ORDER BY n DESC"),
    byProvider: await all('SELECT provider AS k, COUNT(*) AS n FROM users WHERE consent IS NOT NULL GROUP BY k ORDER BY n DESC'),
    activePerDay: await all('SELECT day AS k, COUNT(*) AS n FROM activity WHERE day >= ? GROUP BY day ORDER BY day', day(29)),
    signupsPerDay: await all("SELECT date(created, 'unixepoch') AS k, COUNT(*) AS n FROM users WHERE created > ? GROUP BY k ORDER BY k", t30),
    layouts: (await one('SELECT COUNT(*) AS n FROM jobs')).n,
  });
}
