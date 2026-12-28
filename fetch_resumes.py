#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Récupère les résumés officiels (en turc) de chaque épisode, depuis les sites
des diffuseurs, et les sauvegarde dans donnees/resumes-episodes-tr.json.

Sources couvertes :
  - Kanal D  : karakuyu, susuz-yaz, fatmagul, askimemnu, vatanim-sensin, siyah-beyaz-ask
  - NOW      : omur-usta
  - ATV      : gunesin-dogdugu-yer   (Ezel exclu : la numérotation ATV ne correspond
                                     pas à celle du catalogue, ne pas risquer de mauvais résumés)
Hors couverture pour l'instant : Star TV (403 Cloudflare), Show TV / İçerde (identifiants
d'épisodes non découverts), Ezel (voir ci-dessus).

Complément (règle utilisateur 28/12/2026) : pour toute série suivie absente de
SERIES_SRC — notamment les séries ajoutées automatiquement — la source est déduite
de la chaîne déclarée dans donnees/auto-series.json, et les adresses usuelles du
diffuseur sont essayées (Kanal D : /{slug}/bolumler/{slug}-{n}-bolum etc. ;
ATV : /{slug}/{n}-bolum/izle ; NOW : /{Titre}/bolum/{n}). Ezel reste exclu
(numérotation ATV ≠ catalogue). Les résumés sont ainsi cherchés pour toutes les
séries suivies et pour chaque nouvel épisode, au fur et à mesure des ajouts.

Relancer après l'ajout d'épisodes : python3 fetch_resumes.py [slug ...]
Les résumés français (traduits/rédigés) vivent dans donnees/resumes-episodes.json ;
ce script ne produit que la matière première turque.
"""
import html as H
import json
import os
import re
import sys
import time
import urllib.request

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', '')
OUT = os.path.join(BASE, 'resumes-episodes-tr.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}

# slug -> (fichier d'épisodes, type de source)
SERIES_SRC = {
    'karakuyu': ('karakuyu-episodes.json', 'kanald'),
    'susuz-yaz': ('susuz-yaz-episodes.json', 'kanald'),
    'fatmagul': ('fatmagul-episodes.json', 'kanald'),
    'askimemnu': ('askmemnu-episodes.json', 'kanald'),
    'vatanim-sensin': ('vatanim-sensin-episodes.json', 'kanald'),
    'siyah-beyaz-ask': ('siyah-beyaz-ask-episodes.json', 'kanald'),
    'omur-usta': ('omur-usta-episodes.json', 'now'),
    'gunesin-dogdugu-yer': ('gunesin-dogdugu-yer-episodes.json', 'atv'),
    'alti-ustu-istanbul': ('alti-ustu-istanbul-episodes.json', 'atv'),
    'guller-ve-gunahlar': ('guller-ve-gunahlar-episodes.json', 'kanald'),
}


def episode_numbers(fname):
    with open(os.path.join(BASE, fname), encoding='utf-8') as f:
        return sorted(int(k) for k in json.load(f))


def kanald_urls(slug, n, mx):
    """Adresses candidates, de la plus probable à la moins probable."""
    b = 'https://www.kanald.com.tr'
    out = []
    if slug == 'karakuyu':
        if n == 1:
            out.append(f'{b}/karakuyu-ilk-bolum')
        out.append(f'{b}/karakuyu/bolumler/karakuyu-{n}-bolum')
        out.append(f'{b}/karakuyu-{n}-bolum')
        if n == mx:
            out.append(f'{b}/karakuyu/bolumler/karakuyu-son-bolum')
    elif slug == 'susuz-yaz':
        if n == 1:
            out.append(f'{b}/susuz-yaz/bolumler/susuz-yaz-ilk-bolum')
        out.append(f'{b}/susuz-yaz/bolumler/susuz-yaz-{n}-bolum')
        if n == mx:
            out.append(f'{b}/susuz-yaz/bolumler/susuz-yaz-son-bolum')
    elif slug == 'fatmagul':
        if n == 7:
            out.append(f'{b}/diziler/guncel/fatmagulun-sucu-ne/bolum/fatmagulun-sucu-ne-7-bolum')
        if n == mx:
            out.append(f'{b}/fatmagulun-sucu-ne/bolum/{n}-bolum-final')
        out.append(f'{b}/fatmagulun-sucu-ne/bolum/{n}-bolum')
    elif slug == 'askimemnu':
        out.append(f'{b}/ask-i-memnu/bolum/{n}-bolum')
        out.append(f'{b}/askimemnu/bolumler/{n}-bolum')
    elif slug == 'vatanim-sensin':
        if n == 1:
            out.append(f'{b}/vatanim-sensin/bolumler/vatanim-sensin-ilk-bolum')
        if n == mx:
            out.append(f'{b}/vatanim-sensin/bolumler/vatanim-sensin-final-bolumu')
        out.append(f'{b}/vatanim-sensin/bolumler/vatanim-sensin-{n}-bolum')
    elif slug == 'guller-ve-gunahlar':
        if n == 1:
            out.append(f'{b}/guller-ve-gunahlar/bolumler/guller-ve-gunahlar-ilk-bolum')
        out.append(f'{b}/guller-ve-gunahlar/bolumler/guller-ve-gunahlar-{n}-bolum')
        if n == mx:
            out.append(f'{b}/guller-ve-gunahlar/bolumler/guller-ve-gunahlar-son-bolum')
    elif slug == 'siyah-beyaz-ask':
        if n == mx:
            out.append(f'{b}/siyah-beyaz-ask/bolumler/siyah-beyaz-ask-final-bolumu')
        out.append(f'{b}/siyah-beyaz-ask/bolumler/siyah-beyaz-ask-{n}-bolum')
    else:
        # Série Kanal D hors liste (ex. ajoutée automatiquement) : adresses usuelles.
        if n == 1:
            out.append(f'{b}/{slug}/bolumler/{slug}-ilk-bolum')
        out.append(f'{b}/{slug}/bolumler/{slug}-{n}-bolum')
        out.append(f'{b}/{slug}-{n}-bolum')
        if n == mx:
            out.append(f'{b}/{slug}/bolumler/{slug}-son-bolum')
    return out


def clean(x):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', x))).strip()


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode('utf-8', 'ignore')
    except Exception:
        return ''


def jsonld_description(h):
    """Description complète dans les données structurées (secours Kanal D)."""
    best = ''
    for m in re.finditer(r'"description"\s*:\s*"((?:[^"\\]|\\.)*)"', h):
        try:
            txt = json.loads('"' + m.group(1) + '"')
        except Exception:
            txt = H.unescape(m.group(1))
        txt = re.sub(r'\s+', ' ', txt).strip()
        if len(txt) > len(best) and len(txt) > 150:
            best = txt
    return best


def extract_kanald(h):
    paras = []
    for p in re.findall(r'<p[^>]*>(.*?)</p>', h, re.S | re.I):
        c = clean(p)
        if len(c) > 70 and '©' not in c and not c.startswith('KANAL D'):
            paras.append(c)
    txt = ' '.join(paras).strip()
    if len(txt) < 200:
        alt = jsonld_description(h)
        if len(alt) > len(txt):
            txt = alt
    return txt


def extract_now(h):
    best = ''
    for p in re.findall(r'<p[^>]*>(.*?)</p>', h, re.S | re.I):
        c = clean(p)
        if len(c) > len(best) and len(c) > 120 and '{' not in c and '©' not in c:
            best = c
    return best


def extract_atv(h):
    m = re.search(r'class="detail-text"[^>]*>(.*?)</div>', h, re.S | re.I)
    return clean(m.group(1)) if m else ''


EXTRACT = {'kanald': extract_kanald, 'now': extract_now, 'atv': extract_atv}


def candidates(slug, kind, n, mx):
    if kind == 'kanald':
        return kanald_urls(slug, n, mx)
    if kind == 'now':
        titre = '-'.join(p[:1].upper() + p[1:] for p in slug.split('-'))
        return [f'https://www.nowtv.com.tr/{titre}/bolum/{n}']
    if kind == 'atv':
        return [f'https://www.atv.com.tr/{slug}/{n}-bolum/izle']
    return []


def _chaine_de(slug):
    """Chaîne déclarée d'une série suivie automatiquement (auto-series.json)."""
    try:
        auto = json.load(open(os.path.join(BASE, 'auto-series.json'), encoding='utf-8'))
    except Exception:
        return ''
    for a in auto:
        if a.get('slug') == slug:
            return (a.get('chaine') or '').strip().lower()
    return ''


def _resoudre_source(slug):
    """Source de résumés pour une série hors SERIES_SRC, déduite de sa chaîne.

    Retourne (fichier, type) ou None si la chaîne n'est pas couverte.
    Règle utilisateur (28/12/2026) : chercher les résumés de toutes les séries
    suivies, y compris les séries ajoutées automatiquement."""
    if slug == 'ezel':
        return None  # numérotation ATV ≠ catalogue : ne pas risquer de mauvais résumés
    fname = slug + '-episodes.json'
    if not os.path.exists(os.path.join(BASE, fname)):
        return None
    chaine = _chaine_de(slug)
    if 'kanal d' in chaine:
        return (fname, 'kanald')
    if chaine == 'atv' or chaine.startswith('atv'):
        return (fname, 'atv')
    if chaine == 'now':
        return (fname, 'now')
    return None


def main():
    wanted = sys.argv[1:] or list(SERIES_SRC)
    result = {}
    if os.path.exists(OUT):
        try:
            result = json.load(open(OUT, encoding='utf-8'))
        except Exception:
            result = {}
    for slug in wanted:
        if slug not in SERIES_SRC:
            src = _resoudre_source(slug)
            if src:
                SERIES_SRC[slug] = src
                print(f"{slug} : source déduite ({src[1]}) — résumés cherchés aussi pour cette série")
            else:
                print('slug sans source couverte (ignoré):', slug); continue
        fname, kind = SERIES_SRC[slug]
        try:
            nums = episode_numbers(fname)
        except Exception as e:
            print(f"{slug} : fichier d'épisodes illisible ({e}) — ignoré"); continue
        if not nums:
            print(f"{slug} : aucun épisode — ignoré"); continue
        mx = max(nums)
        got = result.setdefault(slug, {})
        missing = []
        for n in nums:
            if str(n) in got and len(got[str(n)]) > 100:
                continue
            txt = ''
            for url in candidates(slug, kind, n, mx):
                h = fetch(url)
                if not h:
                    continue
                txt = EXTRACT[kind](h)
                if len(txt) > 100:
                    break
                time.sleep(0.1)
            if len(txt) > 100:
                got[str(n)] = txt
            else:
                missing.append(n)
            time.sleep(0.12)
        print(f"{slug:22s} {len(got)}/{len(nums)} résumés TR" + (f" — manquants : {missing}" if missing else ""))
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=1, sort_keys=True)
    print('Écrit', OUT)


if __name__ == '__main__':
    main()
