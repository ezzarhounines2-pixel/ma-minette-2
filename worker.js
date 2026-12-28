/**
 * Ma Minette — Relais communauté (Cloudflare Worker, fichier unique)
 * ------------------------------------------------------------------
 * Rôles :
 *  - Réceptionner les messages + liens vidéo déposés par les visiteuses (publique)
 *  - Les garder EN ATTENTE jusqu'à validation de la propriétaire (/admin)
 *  - Publier les éléments validés vers le site (commentaires + "Autres liens")
 *  - Tester chaque lien publié tous les jours (cron) et masquer les liens morts
 *  - Envoyer le résumé hebdomadaire des messages aux chaînes (adresses vérifiées)
 *
 * Déploiement (voir GUIDE-BRANCHEMENT.md) :
 *  - Binding KV nommé : DB
 *  - Secrets : ADMIN_PASSWORD (mot de passe de la page privée), OWNER_EMAIL,
 *              RESEND_API_KEY (optionnel, pour les e-mails), EMAIL_FROM (optionnel),
 *              MM_SECRET (optionnel, sinon ADMIN_PASSWORD est utilisé)
 *  - Cron : "12 5 * * *" (contrôle quotidien) et "0 9 * * 1" (résumé hebdo du lundi)
 */

const CRON_DAILY = '12 5 * * *';
const CRON_WEEKLY = '0 9 * * 1';
const MAX_PER_HOUR = 5;

// Adresses officielles "spectateurs" VÉRIFIÉES le 28/12/2026.
// Pour les autres chaînes : le résumé est envoyé à la propriétaire, à coller
// dans le formulaire officiel de la chaîne.
const CHANNEL_EMAILS = {
  'kanal d': 'izleyicitemsilcisi@kanald.com.tr',
  'show tv': 'izleyicitemsilcisi@showtv.com.tr',
};

const RESERVED_PSEUDO = /(ma\s*minette|admin|administrat|mod[ée]ration|mod[ée]rateur|support|service\s*client)/i;

/* ---------------- utilitaires ---------------- */

function json(obj, status = 200, extra = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', ...extra },
  });
}

function cors(extra = {}) {
  return {
    'Access-Control-Allow-Origin': '*',
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '86400',
    ...extra,
  };
}

function esc(s) {
  return String(s == null ? '' : s)
    .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
}

async function sha256hex(text) {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(String(text)));
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('');
}

function uid() {
  return (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2, 10));
}

function dateFR(ts) {
  try {
    return new Date(ts).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' });
  } catch { return ''; }
}

function detectLink(urlStr) {
  let u;
  try { u = new URL(urlStr); } catch { return { type: 'invalid', ref: '' }; }
  const host = u.hostname.replace(/^www\./, '').toLowerCase();
  const path = u.pathname;
  let m;
  if (host === 'youtube.com' || host === 'm.youtube.com') {
    const id = u.searchParams.get('v') || (path.match(/^\/(shorts|embed|live)\/([\w-]{6,})/) || [])[2] || '';
    if (id) return { type: 'youtube', ref: id };
  }
  if (host === 'youtu.be') {
    const id = path.replace('/', '').split('/')[0];
    if (id) return { type: 'youtube', ref: id };
  }
  if (host === 'vimeo.com') {
    m = path.match(/\/(\d{6,})/);
    if (m) return { type: 'vimeo', ref: m[1] };
  }
  if (host === 'player.vimeo.com') {
    m = path.match(/video\/(\d{6,})/);
    if (m) return { type: 'vimeo', ref: m[1] };
  }
  const clean = path.toLowerCase();
  if (clean.endsWith('.m3u8')) return { type: 'hls', ref: '' };
  if (/\.(mp4|webm|mov|m4v)$/.test(clean)) return { type: 'mp4', ref: '' };
  if (/\.(mkv|avi|wmv|flv)$/.test(clean)) return { type: 'external', ref: '' };
  if (host === 'drive.google.com' || host === 'dropbox.com' || host === 'mega.nz' || host === 'mediafire.com') {
    return { type: 'external', ref: '' };
  }
  return { type: 'unknown', ref: '' };
}

function normalizeUrl(urlStr) {
  try {
    const u = new URL(urlStr);
    u.hash = '';
    u.hostname = u.hostname.toLowerCase();
    let p = u.pathname;
    if (p.length > 1 && p.endsWith('/')) p = p.slice(0, -1);
    return u.protocol.toLowerCase() + '//' + u.host.toLowerCase() + p + u.search;
  } catch { return String(urlStr).trim().toLowerCase(); }
}

/* ---------------- stockage (KV) ---------------- */

async function listIds(env) {
  try {
    const v = await env.DB.get('idx:all', 'json');
    return Array.isArray(v) ? v : [];
  } catch { return []; }
}

async function addId(env, id) {
  const ids = await listIds(env);
  if (!ids.includes(id)) {
    ids.push(id);
    await env.DB.put('idx:all', JSON.stringify(ids));
  }
}

async function removeId(env, id) {
  const ids = (await listIds(env)).filter(x => x !== id);
  await env.DB.put('idx:all', JSON.stringify(ids));
}

async function getItem(env, id) {
  try { return await env.DB.get('item:' + id, 'json'); } catch { return null; }
}

async function putItem(env, item) {
  await env.DB.put('item:' + item.id, JSON.stringify(item));
}

async function allItems(env) {
  const ids = await listIds(env);
  const out = [];
  for (const id of ids) {
    const it = await getItem(env, id);
    if (it) out.push(it);
  }
  return out;
}

/* ---------------- e-mail (Resend, optionnel) ---------------- */

async function sendEmail(env, { to, subject, html, text }) {
  if (!env.RESEND_API_KEY || !to) return false;
  try {
    const r = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: { 'Authorization': 'Bearer ' + env.RESEND_API_KEY, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        from: env.EMAIL_FROM || 'Ma Minette <onboarding@resend.dev>',
        to: Array.isArray(to) ? to : [to],
        subject, html, text,
      }),
    });
    return r.ok;
  } catch { return false; }
}

function publicBase(env, request) {
  if (env.PUBLIC_BASE) return String(env.PUBLIC_BASE).replace(/\/$/, '');
  try { return new URL(request.url).origin; } catch { return ''; }
}

/* ---------------- vérification automatique des liens ---------------- */

async function fetchTimeout(url, opts = {}, ms = 8000) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), ms);
  try {
    return await fetch(url, { ...opts, signal: ctrl.signal, redirect: 'follow' });
  } finally { clearTimeout(t); }
}

/**
 * verdict : 'ok' | 'fail' (compte dans la série d'échecs) | 'uncertain' (bloque les robots, pas un échec)
 */
async function checkLink(item) {
  const url = item.link || '';
  const type = item.linkType || 'unknown';
  const ref = item.linkRef || '';
  const UA = { 'User-Agent': 'Mozilla/5.0 (compatible; MaMinetteBot/1.0)' };
  try {
    if (type === 'youtube' && ref) {
      const r = await fetchTimeout('https://www.youtube.com/oembed?url=' + encodeURIComponent('https://www.youtube.com/watch?v=' + ref) + '&format=json', { headers: UA });
      try { r.body && await r.body.cancel(); } catch {}
      if (r.status === 200) return { verdict: 'ok', detail: 'YouTube répond' };
      if (r.status === 401 || r.status === 404) return { verdict: 'fail', detail: 'vidéo YouTube indisponible (' + r.status + ')' };
      return { verdict: 'uncertain', detail: 'YouTube a répondu ' + r.status };
    }
    if (type === 'vimeo' && ref) {
      const r = await fetchTimeout('https://vimeo.com/api/oembed.json?url=' + encodeURIComponent('https://vimeo.com/' + ref), { headers: UA });
      try { r.body && await r.body.cancel(); } catch {}
      if (r.status === 200) return { verdict: 'ok', detail: 'Vimeo répond' };
      if (r.status === 404 || r.status === 401) return { verdict: 'fail', detail: 'vidéo Vimeo indisponible (' + r.status + ')' };
      return { verdict: 'uncertain', detail: 'Vimeo a répondu ' + r.status };
    }
    if (type === 'external') {
      return { verdict: 'uncertain', detail: 'lien externe (ouvre une autre page)' };
    }
    // Fichiers directs / HLS / inconnus : petite requête GET partielle
    let r = await fetchTimeout(url, { headers: { ...UA, 'Range': 'bytes=0-1023' } });
    if (r.status === 405 || r.status === 501) {
      try { r.body && await r.body.cancel(); } catch {}
      r = await fetchTimeout(url, { headers: UA });
    }
    if (r.status === 200 || r.status === 206) {
      const ctype = (r.headers.get('content-type') || '').toLowerCase();
      if (type === 'hls') {
        let txt = '';
        try { txt = await r.text(); } catch {}
        if (txt.slice(0, 2048).trimStart().startsWith('#EXTM3U') || ctype.includes('mpegurl')) {
          return { verdict: 'ok', detail: 'playlist HLS valide' };
        }
        return { verdict: 'fail', detail: 'la playlist HLS est illisible' };
      }
      try { r.body && await r.body.cancel(); } catch {}
      return { verdict: 'ok', detail: 'le serveur répond (' + r.status + ')' };
    }
    try { r.body && await r.body.cancel(); } catch {}
    if (r.status === 404 || r.status === 410) return { verdict: 'fail', detail: 'fichier introuvable (' + r.status + ')' };
    if (r.status === 401 || r.status === 403) return { verdict: 'uncertain', detail: 'le serveur bloque les robots (403)' };
    if (r.status === 429) return { verdict: 'uncertain', detail: 'serveur surchargé (429)' };
    if (r.status >= 500) return { verdict: 'fail', detail: 'erreur du serveur (' + r.status + ')' };
    return { verdict: 'uncertain', detail: 'réponse ' + r.status };
  } catch (e) {
    const msg = (e && e.name === 'AbortError') ? 'délai dépassé' : 'serveur injoignable';
    return { verdict: 'fail', detail: msg };
  }
}

async function runChecks(env) {
  const items = await allItems(env);
  const summary = { checked: 0, ok: 0, fail: 0, uncertain: 0, hidden: 0, recovered: 0 };
  for (const item of items) {
    if (item.status !== 'published' || !item.link) continue;
    summary.checked++;
    const res = await checkLink(item);
    const wasWarn = (item.failStreak || 0) > 0;
    item.lastCheck = Date.now();
    item.lastError = res.detail;
    if (res.verdict === 'ok') {
      item.failStreak = 0;
      summary.ok++;
      if (wasWarn) {
        summary.recovered++;
        await sendEmail(env, {
          to: env.OWNER_EMAIL,
          subject: `✅ Ma Minette — lien rétabli (${item.sid} ép. ${item.n})`,
          text: `Le lien déposé par ${item.pseudo} pour ${item.sid} épisode ${item.n} répond de nouveau.\n${item.link}`,
          html: `<p>Le lien déposé par <b>${esc(item.pseudo)}</b> pour <b>${esc(item.sid)} épisode ${item.n}</b> répond de nouveau.</p><p>${esc(item.link)}</p>`,
        });
      }
    } else if (res.verdict === 'uncertain') {
      summary.uncertain++;
      item.lastError = 'incertain — ' + res.detail;
    } else {
      item.failStreak = (item.failStreak || 0) + 1;
      summary.fail++;
      if (item.failStreak >= 3) {
        item.status = 'hidden';
        item.hiddenReason = 'Lien mort (auto, 3 échecs)';
        summary.hidden++;
        await sendEmail(env, {
          to: env.OWNER_EMAIL,
          subject: `✕ Ma Minette — lien masqué automatiquement (${item.sid} ép. ${item.n})`,
          text: `Le lien de ${item.pseudo} (${item.sid} épisode ${item.n}) n'a pas répondu 3 jours de suite (${res.detail}). Il a été masqué du site.\n${item.link}\nTu peux le restaurer depuis ta page privée si c'est une erreur.`,
          html: `<p>Le lien de <b>${esc(item.pseudo)}</b> (${esc(item.sid)} épisode ${item.n}) n'a pas répondu 3 jours de suite (${esc(res.detail)}). Il a été <b>masqué automatiquement</b> du site.</p><p>${esc(item.link)}</p><p>Tu peux le restaurer depuis ta page privée si c'est une erreur.</p>`,
        });
      }
    }
    await putItem(env, item);
  }
  return summary;
}

/* ---------------- résumé hebdomadaire aux chaînes ---------------- */

async function runDigest(env, request) {
  const items = await allItems(env);
  const since = Date.now() - 7 * 24 * 3600 * 1000;
  const msgs = items.filter(i => i.status === 'published' && (i.message || '').trim() && i.createdAt >= since);
  const byChannel = new Map();
  for (const it of msgs) {
    const ch = (it.chaine || it.sid || 'Série').trim();
    if (!byChannel.has(ch)) byChannel.set(ch, []);
    byChannel.get(ch).push(it);
  }
  const summary = { messages: msgs.length, channels: [], toCopy: [] };
  const ownerBlocks = [];
  for (const [cha, list] of byChannel) {
    const lines = list.map(i => `- [${i.pseudo}] ${i.message} (${i.sid}, épisode ${i.n})`);
    const subject = `Messages de la communauté francophone — ${cha}`;
    const text = `Bonjour,\nVoici les messages laissés cette semaine par la communauté francophone de Ma Minette (spectatrices des séries turques) au sujet de ${cha} :\n\n` + lines.join('\n') + `\n\nMerci pour vos séries !\n— La communauté Ma Minette`;
    const html = '<p>Bonjour,</p><p>Voici les messages laissés cette semaine par la communauté francophone de Ma Minette au sujet de <b>' + esc(cha) + '</b> :</p><ul>' +
      list.map(i => '<li><b>' + esc(i.pseudo) + '</b> (' + esc(i.sid) + ', épisode ' + esc(i.n) + ') : ' + esc(i.message) + '</li>').join('') +
      '</ul><p>Merci pour vos séries !<br>— La communauté Ma Minette</p>';
    const addr = CHANNEL_EMAILS[cha.toLowerCase()];
    let sent = false;
    if (addr) sent = await sendEmail(env, { to: addr, subject, html, text });
    summary.channels.push({ chaine: cha, count: list.length, email: addr || null, sent });
    if (!sent) {
      summary.toCopy.push(cha);
      ownerBlocks.push('### ' + cha + (addr ? ' (adresse officielle : ' + addr + ' — envoi automatique impossible, à envoyer depuis ta boîte mail)' : ' (pas d\'adresse officielle vérifiée — à coller au formulaire officiel de la chaîne)') + '\n\n' + text);
    }
  }
  const digestText = ownerBlocks.length
    ? 'Résumés à transmettre à la main :\n\n' + ownerBlocks.join('\n\n---\n\n')
    : 'Tous les résumés ont été envoyés automatiquement aux chaînes. 🎉';
  try { await env.DB.put('digest:' + new Date().toISOString().slice(0, 10), digestText); } catch {}
  if (ownerBlocks.length) {
    await sendEmail(env, {
      to: env.OWNER_EMAIL,
      subject: '💌 Ma Minette — résumé hebdo à transmettre aux chaînes',
      text: digestText,
      html: '<p>Résumés à transmettre à la main :</p><pre style="white-space:pre-wrap;font-family:inherit">' + esc(digestText) + '</pre>',
    });
  }
  summary.ownerNotified = ownerBlocks.length > 0;
  return summary;
}

/* ---------------- API publique ---------------- */

async function handleEpisode(env, url) {
  const sid = url.searchParams.get('sid') || '';
  const n = parseInt(url.searchParams.get('n') || '0', 10);
  const items = await allItems(env);
  const pub = items.filter(i => i.status === 'published' && i.sid === sid && i.n === n)
    .sort((a, b) => a.createdAt - b.createdAt);
  const comments = pub.filter(i => (i.message || '').trim() || (i.replies && i.replies.length)).map(i => ({
    id: i.id,
    pseudo: i.pseudo,
    message: i.message || '',
    date: dateFR(i.createdAt),
    hasLink: !!i.link,
    replies: (i.replies || []).map(r => ({ pseudo: r.pseudo, message: r.message, date: dateFR(r.createdAt) })),
  }));
  const links = pub.filter(i => i.link).map(i => ({
    id: i.id,
    pseudo: i.pseudo,
    url: i.link,
    linkType: i.linkType,
    linkRef: i.linkRef || '',
    subs: i.subs || 'inconnu',
    date: dateFR(i.createdAt),
  }));
  return json({ comments, links }, 200, cors());
}

async function handleSubmit(env, request) {
  let body;
  try { body = await request.json(); } catch { return json({ error: 'json' }, 400, cors()); }
  // Piège à robots : champ caché rempli => on fait semblant, on ne stocke rien.
  if ((body.website || '').trim()) return json({ ok: true, pending: true }, 200, cors());

  const pseudo = String(body.pseudo || '').trim().slice(0, 40);
  const message = String(body.message || '').trim().slice(0, 600);
  const linkRaw = String(body.link || '').trim().slice(0, 500);
  const subs = ['oui', 'non', 'inconnu'].includes(body.subs) ? body.subs : 'inconnu';
  const sid = String(body.sid || '').trim();
  const n = parseInt(body.n, 10);
  const chaine = String(body.chaine || '').trim().slice(0, 60);

  if (!/^[a-z0-9-]{1,60}$/.test(sid) || !Number.isInteger(n) || n < 1 || n > 3000) return json({ error: 'episode' }, 400, cors());
  if (pseudo.length < 2) return json({ error: 'pseudo' }, 400, cors());
  if (RESERVED_PSEUDO.test(pseudo)) return json({ error: 'pseudo_reserve' }, 400, cors());
  if (!message && !linkRaw) return json({ error: 'vide' }, 400, cors());

  let detected = { type: '', ref: '' };
  let link = '';
  if (linkRaw) {
    let u;
    try { u = new URL(linkRaw); } catch { return json({ error: 'lien' }, 400, cors()); }
    if (!['http:', 'https:'].includes(u.protocol)) return json({ error: 'lien' }, 400, cors());
    link = u.toString();
    detected = detectLink(link);
    if (detected.type === 'invalid') return json({ error: 'lien' }, 400, cors());
  }

  // Limite anti-spam : 5 envois / heure / IP (IP hachée, jamais stockée en clair)
  const ip = request.headers.get('cf-connecting-ip') || request.headers.get('x-forwarded-for') || 'inconnue';
  const secret = env.MM_SECRET || env.ADMIN_PASSWORD || 'ma-minette';
  const ipHash = (await sha256hex(ip + ':' + secret)).slice(0, 32);
  const hourKey = 'rate:' + ipHash + ':' + new Date().toISOString().slice(0, 13);
  let count = 0;
  try { count = parseInt(await env.DB.get(hourKey) || '0', 10) || 0; } catch {}
  if (count >= MAX_PER_HOUR) return json({ error: 'limite' }, 429, cors());
  try { await env.DB.put(hourKey, String(count + 1), { expirationTtl: 3700 }); } catch {}

  const items = await allItems(env);
  if (link) {
    const norm = normalizeUrl(link);
    const dup = items.some(i => i.link && ['pending', 'published'].includes(i.status) && normalizeUrl(i.link) === norm);
    if (dup) return json({ error: 'doublon' }, 409, cors());
  }

  const item = {
    id: uid(),
    sid, n, chaine, pseudo, message,
    link, linkType: detected.type, linkRef: detected.ref,
    subs: link ? subs : 'inconnu',
    status: 'pending',
    reports: 0, playerErrors: 0, failStreak: 0,
    lastCheck: null, lastError: '', hiddenReason: '',
    replies: [],
    createdAt: Date.now(),
  };
  await putItem(env, item);
  await addId(env, item.id);

  const base = publicBase(env, request);
  const adminUrl = base + '/admin#item-' + item.id;
  await sendEmail(env, {
    to: env.OWNER_EMAIL,
    subject: `💬 Ma Minette — ${chaine || sid} ép. ${n} : nouveau ${link ? 'message + lien' : 'message'} de ${pseudo}`,
    text: `Nouvelle soumission à vérifier :\n\nPseudo : ${pseudo}\nSérie : ${chaine || sid} — épisode ${n}\nMessage : ${message || '—'}\nLien : ${link || '—'}${link ? '\nType détecté : ' + detected.type + ' · Sous-titres FR : ' + subs : ''}\n\nVérifie et publie ici (rien n'est public avant ton clic) :\n${adminUrl}`,
    html: `<p>Nouvelle soumission à vérifier :</p><p><b>Pseudo :</b> ${esc(pseudo)}<br><b>Série :</b> ${esc(chaine || sid)} — épisode ${esc(n)}<br><b>Message :</b> ${esc(message || '—')}${link ? `<br><b>Lien :</b> ${esc(link)}<br><b>Type :</b> ${esc(detected.type)} · <b>Sous-titres FR :</b> ${esc(subs)}` : ''}</p><p><a href="${esc(adminUrl)}">Ouvrir ma page privée pour tester et publier →</a></p><p style="color:#888;font-size:12px">Rien n'est visible sur le site avant ta validation.</p>`,
  });

  return json({ ok: true, pending: true }, 200, cors());
}

async function handleReport(env, request) {
  let body;
  try { body = await request.json(); } catch { return json({ error: 'json' }, 400, cors()); }
  const item = await getItem(env, String(body.id || ''));
  if (!item) return json({ error: 'introuvable' }, 404, cors());
  const reason = String(body.reason || 'signale');
  if (reason === 'player-error') {
    item.playerErrors = (item.playerErrors || 0) + 1;
    item.lastError = 'erreurs de lecture chez les visiteuses (' + item.playerErrors + ')';
  } else {
    item.reports = (item.reports || 0) + 1;
    if (item.reports >= 3 && item.status === 'published') {
      item.status = 'hidden';
      item.hiddenReason = 'Signalements de visiteuses';
      await sendEmail(env, {
        to: env.OWNER_EMAIL,
        subject: `⚠ Ma Minette — lien masqué (${item.sid} ép. ${item.n})`,
        text: `Le lien de ${item.pseudo} a été signalé 3 fois et masqué automatiquement.\n${item.link}\nDétails dans ta page privée.`,
        html: `<p>Le lien de <b>${esc(item.pseudo)}</b> a été signalé 3 fois et <b>masqué automatiquement</b>.</p><p>${esc(item.link)}</p>`,
      });
    }
  }
  await putItem(env, item);
  return json({ ok: true }, 200, cors());
}

/* ---------------- page privée (propriétaire) ---------------- */

async function adminToken(env) {
  return await sha256hex((env.ADMIN_PASSWORD || '') + ':' + (env.MM_SECRET || env.ADMIN_PASSWORD || ''));
}

async function isAdmin(env, request) {
  if (!env.ADMIN_PASSWORD) return false;
  const cookie = request.headers.get('Cookie') || '';
  const m = cookie.match(/mm_admin=([^;]+)/);
  if (!m) return false;
  return m[1] === await adminToken(env);
}

function loginPage(error = '') {
  return '<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ma Minette — page privée</title><style>body{margin:0;padding:40px 16px;background:#08080a;color:#f3f1ec;font-family:-apple-system,"Segoe UI",Inter,Roboto,Helvetica,Arial,sans-serif}form{max-width:340px;margin:60px auto;background:#101014;border:1px solid #26262c;border-radius:18px;padding:22px}h1{font-family:Georgia,serif;font-size:20px;margin:0 0 6px}p{color:#9a958c;font-size:13px;line-height:1.5}input{width:100%;box-sizing:border-box;background:#15151b;border:1px solid #2c2c34;border-radius:12px;color:#f3f1ec;padding:12px;font-size:15px;margin:10px 0}button{width:100%;background:#f3f1ec;color:#141414;border:0;border-radius:12px;padding:12px;font-weight:700;font-size:15px;cursor:pointer}.err{color:#f3f1ec;font-weight:700}</style></head><body><form method="POST" action="/admin/login"><h1>🔒 Page privée</h1><p>Entre ton mot de passe pour voir les messages et liens en attente.</p>' +
    (error ? '<p class="err">' + esc(error) + '</p>' : '') +
    '<input type="password" name="password" placeholder="Mot de passe" autocomplete="current-password"><button type="submit">Entrer</button></form></body></html>';
}

function statusChip(item) {
  if (item.status === 'hidden') return '<span class="etat mort">✕ MASQUÉ AUTO</span>';
  if (item.failStreak >= 1) return '<span class="etat warn">⚠ À SURVEILLER (' + item.failStreak + '/3)</span>';
  if (item.lastCheck) return '<span class="etat ok">✓ ACTIF</span>';
  return '<span class="etat neutre">EN ATTENTE</span>';
}

function adminPage(items) {
  const pending = items.filter(i => i.status === 'pending').sort((a, b) => a.createdAt - b.createdAt);
  const publishedLinks = items.filter(i => ['published', 'hidden'].includes(i.status) && i.link).sort((a, b) => b.createdAt - a.createdAt);
  const publishedMsgs = items.filter(i => i.status === 'published' && ((i.message || '').trim() || (i.replies || []).length)).sort((a, b) => b.createdAt - a.createdAt);
  const data = JSON.stringify(items).replaceAll('<', '\\u003c');

  const cardPending = (i) => `
    <div class="item" id="item-${esc(i.id)}">
      <div class="l1"><span class="pseudo">${esc(i.pseudo)}</span><span class="ctx">${esc(i.chaine || i.sid)} · épisode ${esc(i.n)}</span>${statusChip(i)}</div>
      ${i.message ? '<p>' + esc(i.message) + '</p>' : ''}
      ${i.link ? `<p class="lien">🔗 <b>${esc(i.linkType || 'lien')}</b> · FR : <b>${esc(i.subs || 'inconnu')}</b><br><span class="url">${esc(i.link)}</span></p>
      <button type="button" class="btn-test" onclick="testLien('${esc(i.id)}')">▶ Tester le lien</button>
      <div class="player" id="player-${esc(i.id)}" style="display:none"></div>
      <div class="verdict" id="verdict-${esc(i.id)}"></div>` : ''}
      <div class="btns">
        <button type="button" class="btn-pub" onclick="act('${esc(i.id)}','publish')">✓ Publier</button>
        <button type="button" class="btn-del" onclick="act('${esc(i.id)}','delete')">✕ Supprimer</button>
      </div>
    </div>`;

  const cardLink = (i) => `
    <div class="item" id="item-${esc(i.id)}">
      <div class="l1"><span class="pseudo">${esc(i.pseudo)}</span><span class="ctx">${esc(i.chaine || i.sid)} · épisode ${esc(i.n)}</span>${statusChip(i)}</div>
      <p class="meta">Format <b>${esc(i.linkType || 'lien')}</b> · FR : <b>${esc(i.subs || 'inconnu')}</b> · signalements : ${esc(i.reports || 0)}<br>
      ${esc(i.link)}<br>
      Dernier test : <b>${i.lastCheck ? dateFR(i.lastCheck) + ' — ' + esc(i.lastError || 'OK') : 'pas encore testé'}</b>${i.hiddenReason ? '<br>Motif : <b>' + esc(i.hiddenReason) + '</b>' : ''}</p>
      <div class="btns">
        <button type="button" class="btn-retest" onclick="act('${esc(i.id)}','retest')">↻ Retester</button>
        ${i.status !== 'hidden'
          ? '<button type="button" class="btn-del" onclick="act(\'' + esc(i.id) + '\',\'hide\')">Retirer</button>'
          : '<button type="button" class="btn-pub" onclick="act(\'' + esc(i.id) + '\',\'restore\')">Restaurer</button>'}
      </div>
    </div>`;

  const cardMsg = (i) => `
    <div class="item">
      <div class="l1"><span class="pseudo">${esc(i.pseudo)}</span><span class="ctx">${esc(i.chaine || i.sid)} · épisode ${esc(i.n)} · ${dateFR(i.createdAt)}</span></div>
      ${i.message ? '<p>' + esc(i.message) + '</p>' : ''}
      ${(i.replies || []).map(r => '<p class="rep"><b>' + esc(r.pseudo) + '</b> · ' + dateFR(r.createdAt) + '<br>' + esc(r.message) + '</p>').join('')}
      <div class="reply"><input id="rep-${esc(i.id)}" placeholder="Ta réponse (signée Ma Minette)…" maxlength="600"><button type="button" onclick="reply('${esc(i.id)}')">Répondre</button></div>
      <div class="btns"><button type="button" class="btn-del" onclick="act('${esc(i.id)}','hide')">Retirer ce commentaire</button></div>
    </div>`;

  return `<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ma Minette — page privée</title>
<script src="https://cdn.jsdelivr.net/npm/hls.js@1.5.13/dist/hls.min.js"></script>
<style>
*{box-sizing:border-box}body{margin:0;padding:24px 14px 60px;background:#08080a;color:#f3f1ec;font-family:-apple-system,"Segoe UI",Inter,Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:760px;margin:0 auto}h1{font-family:Georgia,serif;font-size:22px;margin:0}.top{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.prive{font-size:9.5px;font-weight:800;letter-spacing:.05em;background:#f3f1ec;color:#141414;padding:4px 8px;border-radius:999px}
h2{font-family:Georgia,serif;font-size:17px;margin:26px 0 4px}.sous{color:#9a958c;font-size:12.5px;margin:0 0 12px}
.item{background:#101014;border:1px solid #26262c;border-radius:16px;padding:14px;margin:0 0 12px}
.l1{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px}.pseudo{font-weight:700}.ctx{color:#9a958c;font-size:12px}
.etat{margin-left:auto;font-size:10px;font-weight:800;padding:5px 9px;border-radius:999px}
.etat.ok{background:#f3f1ec;color:#141414}.etat.warn{background:#1e1e27;border:1px solid #454553;color:#f3f1ec}
.etat.mort{background:#17171f;border:1px solid #34343f;color:#9a958c;text-decoration:line-through}
.etat.neutre{background:#1e1e27;border:1px solid #34343f;color:#cfccc4}
.item p{font-size:13.5px;line-height:1.6;color:#ddd9d0;margin:6px 0 10px}.url{color:#9a958c;word-break:break-all;font-size:11.5px}
.meta{font-size:12.5px!important;color:#9a958c!important}
.btns{display:flex;gap:9px;margin-top:10px;flex-wrap:wrap}
button{font-family:inherit;font-weight:700;font-size:13px;border-radius:11px;padding:11px 14px;cursor:pointer;border:0}
.btn-pub{background:#f3f1ec;color:#141414}.btn-del{background:#17171f;color:#f3f1ec;border:1px solid #34343f}
.btn-retest{background:#1e1e27;color:#f3f1ec;border:1px solid #34343f}.btn-test{width:100%;background:#1e1e27;color:#f3f1ec;border:1px solid #3d3d4b;margin:6px 0}
.player{margin-top:10px} .player video,.player iframe{width:100%;aspect-ratio:16/9;border-radius:12px;border:1px solid #33333f;background:#000}
.player iframe{border:0}.verdict{font-size:12.5px;font-weight:700;margin-top:8px}.verdict.ko{color:#9a958c}
.vide{color:#6f6a61;font-size:13px;border:1px dashed #2c2c34;border-radius:14px;padding:14px;text-align:center}
.reply{display:flex;gap:8px;margin-top:8px}.reply input{flex:1;background:#15151b;border:1px solid #2c2c34;border-radius:11px;color:#f3f1ec;padding:10px 12px;font-size:13px}
.reply button{background:#1e1e27;border:1px solid #34343f;color:#f3f1ec}
.barre{display:flex;gap:9px;flex-wrap:wrap;margin-top:14px}.barre button{background:#17171f;border:1px solid #34343f;color:#f3f1ec}
.rep{border-left:2px solid #33333f;padding-left:10px}
</style></head><body><div class="wrap">
<div class="top"><h1>Ma page privée</h1><span class="prive">QUE POUR TOI 🔒</span></div>
<div class="barre">
  <button type="button" onclick="checkAll()">↻ Tester tous les liens maintenant</button>
  <button type="button" onclick="digest()">💌 Résumé hebdo aux chaînes</button>
  <button type="button" onclick="location.href='/admin/logout'">Se déconnecter</button>
</div>

<h2>⏳ En attente (${pending.length})</h2>
<p class="sous">Rien n'est public avant ton clic. Teste le lien, regarde quelques secondes, puis publie.</p>
${pending.length ? pending.map(cardPending).join('') : '<div class="vide">✅ Boîte « En attente » vide — tout est traité.</div>'}

<h2>🎬 Liens publiés — suivi automatique</h2>
<p class="sous">Chaque lien est retesté chaque jour. Après 3 échecs, il est masqué tout seul (tu peux le restaurer).</p>
${publishedLinks.length ? publishedLinks.map(cardLink).join('') : '<div class="vide">Aucun lien publié pour l’instant.</div>'}

<h2>💬 Commentaires publiés</h2>
<p class="sous">Tu peux répondre (signé « Ma Minette ») ou retirer un commentaire déjà publié.</p>
${publishedMsgs.length ? publishedMsgs.map(cardMsg).join('') : '<div class="vide">Aucun commentaire publié pour l’instant.</div>'}
</div>
<script>
const ITEMS=${data};
function byId(id){return ITEMS.find(i=>i.id===id);}
async function act(id,action){
  if(action==='delete'&&!confirm('Supprimer définitivement ?'))return;
  const r=await fetch('/admin/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:id,action:action})});
  if(r.ok){location.reload();}else{alert('Ça n’a pas marché — réessaie.');}
}
async function reply(id){
  const inp=document.getElementById('rep-'+id);const msg=(inp.value||'').trim();if(!msg)return;
  const r=await fetch('/admin/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:id,action:'reply',message:msg})});
  if(r.ok){location.reload();}else{alert('Ça n’a pas marché — réessaie.');}
}
async function checkAll(){
  if(!confirm('Tester tous les liens publiés maintenant ?'))return;
  const r=await fetch('/admin/check',{method:'POST'});const d=await r.json().catch(()=>({}));
  alert('Tests terminés : '+(d.checked||0)+' lien(s), '+(d.ok||0)+' OK, '+(d.fail||0)+' en échec, '+(d.hidden||0)+' masqué(s).');
  location.reload();
}
async function digest(){
  if(!confirm('Envoyer le résumé hebdomadaire maintenant ?'))return;
  const r=await fetch('/admin/digest',{method:'POST'});const d=await r.json().catch(()=>({}));
  alert('Résumé fait : '+(d.messages||0)+' message(s). Chaînes contactées automatiquement : '+((d.channels||[]).filter(c=>c.sent).length)+'. À transmettre à la main : '+((d.toCopy||[]).join(', ')||'aucune')+'.');
  location.reload();
}
function verdict(id,ok,txt){
  const v=document.getElementById('verdict-'+id);if(!v)return;
  v.className='verdict'+(ok?'':' ko');v.textContent=txt;
}
function testLien(id){
  const it=byId(id);if(!it)return;
  const box=document.getElementById('player-'+id);if(!box)return;
  box.style.display='';box.innerHTML='';
  const url=it.link||'',type=it.linkType||'unknown',ref=it.linkRef||'';
  if(type==='youtube'&&ref){box.innerHTML='<iframe title="Test" src="https://www.youtube-nocookie.com/embed/'+encodeURIComponent(ref)+'?autoplay=1" allow="autoplay; fullscreen" allowfullscreen></iframe>';verdict(id,true,'✓ Lien YouTube chargé — écoute/regarde quelques secondes, puis Publier si ça joue.');return;}
  if(type==='vimeo'&&ref){box.innerHTML='<iframe title="Test" src="https://player.vimeo.com/video/'+encodeURIComponent(ref)+'?autoplay=1" allow="autoplay; fullscreen" allowfullscreen></iframe>';verdict(id,true,'✓ Lien Vimeo chargé — vérifie la lecture, puis Publier si ça joue.');return;}
  if(type==='external'){box.innerHTML='<p style="font-size:13px;color:#9a958c">Ce type de lien ne peut pas être intégré : il ouvrira une autre page. <a style="color:#f3f1ec" href="'+url.replace(/"/g,'&quot;')+'" target="_blank" rel="noopener">Ouvre-le pour vérifier ↗</a></p>';verdict(id,true,'◐ Lien externe — publier l’affichera comme lien à ouvrir.');return;}
  const v=document.createElement('video');v.controls=true;v.playsInline=true;v.preload='metadata';
  v.addEventListener('canplay',()=>verdict(id,true,'✓ Le lien se lit — vérifie image, son et sous-titres, puis Publier.'));
  v.addEventListener('error',()=>verdict(id,false,'✕ Le lien ne se lit pas sur le site (serveur bloqué ou format non pris en charge).'));
  box.appendChild(v);
  if(type==='hls'){
    if(v.canPlayType('application/vnd.apple.mpegurl')){v.src=url;}
    else if(window.Hls){const h=new Hls({maxBufferLength:30});h.loadSource(url);h.attachMedia(v);h.on(Hls.Events.ERROR,(e,d)=>{if(d&&d.fatal)verdict(id,false,'✕ Le flux HLS ne se charge pas.');});}
    else{verdict(id,false,'✕ Lecteur HLS indisponible sur cet appareil.');return;}
  }else{v.src=url;}
  v.play&&v.play().catch(()=>{});
}
(function(){const h=location.hash;if(h&&h.startsWith('#item-')){const el=document.querySelector(h);if(el){el.scrollIntoView({block:'center'});el.style.borderColor='#f3f1ec';setTimeout(()=>{el.style.borderColor='';},2500);}}})();
</script></body></html>`;
}

async function handleAdmin(env, request, url) {
  const path = url.pathname;
  if (path === '/admin/logout') {
    return new Response(null, { status: 302, headers: { Location: '/admin', 'Set-Cookie': 'mm_admin=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax' } });
  }
  if (!env.ADMIN_PASSWORD) {
    return new Response('Page privée non configurée : ajoute le secret ADMIN_PASSWORD dans les réglages du Worker (voir GUIDE-BRANCHEMENT.md).', { status: 500, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  }
  if (path === '/admin/login' && request.method === 'POST') {
    let pw = '';
    try {
      const ct = request.headers.get('Content-Type') || '';
      if (ct.includes('application/json')) { const b = await request.json(); pw = String(b.password || ''); }
      else { const f = await request.formData(); pw = String(f.get('password') || ''); }
    } catch {}
    if (pw === env.ADMIN_PASSWORD) {
      const tok = await adminToken(env);
      return new Response(null, { status: 302, headers: { Location: '/admin', 'Set-Cookie': 'mm_admin=' + tok + '; Path=/; Max-Age=2592000; HttpOnly; Secure; SameSite=Lax' } });
    }
    return new Response(loginPage('Mot de passe incorrect 🔒'), { status: 401, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  }
  if (!(await isAdmin(env, request))) {
    if (path.startsWith('/admin/')) return json({ error: 'non autorise' }, 401);
    return new Response(loginPage(), { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  }
  if (path === '/admin/action' && request.method === 'POST') {
    let body;
    try { body = await request.json(); } catch { return json({ error: 'json' }, 400); }
    const item = await getItem(env, String(body.id || ''));
    if (!item) return json({ error: 'introuvable' }, 404);
    const action = String(body.action || '');
    if (action === 'publish') { item.status = 'published'; item.hiddenReason = ''; await putItem(env, item); }
    else if (action === 'delete') { await env.DB.delete('item:' + item.id); await removeId(env, item.id); }
    else if (action === 'hide') { item.status = 'hidden'; item.hiddenReason = 'Retiré par la propriétaire'; await putItem(env, item); }
    else if (action === 'restore') { item.status = 'published'; item.failStreak = 0; item.hiddenReason = ''; await putItem(env, item); }
    else if (action === 'reply') {
      const msg = String(body.message || '').trim().slice(0, 600);
      if (!msg) return json({ error: 'message' }, 400);
      item.replies = item.replies || [];
      item.replies.push({ pseudo: 'Ma Minette', message: msg, createdAt: Date.now() });
      if (item.status === 'hidden') item.status = 'published';
      await putItem(env, item);
    } else if (action === 'retest') {
      if (item.link) {
        const res = await checkLink(item);
        item.lastCheck = Date.now(); item.lastError = res.detail;
        if (res.verdict === 'ok') item.failStreak = 0;
        else if (res.verdict === 'fail') item.failStreak = (item.failStreak || 0) + 1;
        if (item.failStreak >= 3 && item.status === 'published') { item.status = 'hidden'; item.hiddenReason = 'Lien mort (auto, 3 échecs)'; }
        await putItem(env, item);
        return json({ ok: true, verdict: res.verdict, detail: res.detail, item });
      }
      return json({ ok: true });
    } else return json({ error: 'action' }, 400);
    return json({ ok: true });
  }
  if (path === '/admin/check' && request.method === 'POST') {
    return json({ ok: true, ...(await runChecks(env)) });
  }
  if (path === '/admin/digest' && request.method === 'POST') {
    return json({ ok: true, ...(await runDigest(env, request)) });
  }
  const items = await allItems(env);
  return new Response(adminPage(items), { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' } });
}

/* ---------------- entrée du Worker ---------------- */

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname;
    try {
      if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors() });
      if (!env.DB && path !== '/') return json({ error: 'KV non branché (binding DB manquant)' }, 500, cors());

      if (path === '/' || path === '/api/health') return json({ ok: true, service: 'ma-minette-relais', version: 1 }, 200, cors());
      if (path === '/api/episode' && request.method === 'GET') return await handleEpisode(env, url);
      if (path === '/api/submit' && request.method === 'POST') return await handleSubmit(env, request);
      if (path === '/api/report' && request.method === 'POST') return await handleReport(env, request);
      if (path === '/api/comments' && request.method === 'GET') return await handleEpisode(env, url); // compat v12
      if (path === '/api/comments' && request.method === 'POST') return await handleSubmit(env, request); // compat v12
      if (path === '/admin' || path.startsWith('/admin/')) return await handleAdmin(env, request, url);
      return json({ error: 'introuvable' }, 404, cors());
    } catch (e) {
      return json({ error: 'serveur', detail: String(e && e.message || e) }, 500, cors());
    }
  },
  async scheduled(event, env, ctx) {
    const run = async () => {
      if (!env.DB) return;
      if (event.cron === CRON_WEEKLY) await runDigest(env, { url: 'https://relais.ma-minette/' });
      else await runChecks(env);
    };
    if (ctx && ctx.waitUntil) ctx.waitUntil(run()); else await run();
  },
};
