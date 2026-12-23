import http from 'http';
const log = [];
http.createServer(async (req, res) => {
  let body = ''; for await (const c of req) body += c;
  log.push(req.method + ' ' + req.url + ' ' + body.slice(0, 200));
  res.setHeader('content-type', 'application/json');
  if (req.url.startsWith('/login/oauth/access_token')) return res.end(JSON.stringify({ access_token: 'gho_test' }));
  if (req.url === '/user') return res.end(JSON.stringify({ id: 156205050, login: 'snmcgs03', name: 'Shashank', avatar_url: 'https://avatars.githubusercontent.com/u/156205050' }));
  if (req.url.includes('/dispatches')) { res.statusCode = 204; return res.end(); }
  if (req.url === '/_log') return res.end(JSON.stringify(log));
  res.statusCode = 404; res.end('{}');
}).listen(8790);
