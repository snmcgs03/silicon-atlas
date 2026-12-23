// GET /api/health : which parts of the back end are configured (no secrets shown). Useful after setup.
import { json, gateOn } from '../../server/lib.js';
export async function onRequestGet({ env }) {
  let db = false, tables = [];
  if (env.DB) { try { const r = await env.DB.prepare("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").all(); tables = (r.results || []).map((x) => x.name); db = true; } catch (e) { db = false; } }
  const need = ['activity', 'job_files', 'jobs', 'progress', 'sessions', 'users'];
  return json({ database: db, schema: need.every((t) => tables.includes(t)), missingTables: need.filter((t) => !tables.includes(t)),
    googleLogin: !!(env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET), ownerSet: !!env.ADMIN_EMAILS, signInRequired: gateOn(env),
    layoutJobs: !!(env.GH_DISPATCH_TOKEN && env.RUNNER_SECRET), repo: env.GDS_REPO || 'snmcgs03/silicon-atlas' });
}
