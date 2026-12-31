# -*- coding: utf-8 -*-
"""Vérification régulière de disponibilité des liens vidéo du catalogue.

Demande de la propriétaire (31/12/2026) : « on ne peut pas se permettre
qu'un épisode ne soit pas dispo — il faut toujours vérifier, toujours
remplacer, toujours à jour ».

Méthode (légère, sans téléchargement de vidéo) :
- pour chaque épisode du catalogue avec un identifiant YouTube, un appel
  oEmbed répond 200 si la vidéo existe et est publique, 404 si elle a été
  supprimée ou si le compte est fermé, 401/403 si elle est privée ou
  non intégrable ;
- les passages tournent : chaque exécution contrôle un lot (--nb, défaut
  60) puis reprend là où le précédent s'est arrêté (curseur sauvegardé
  dans donnees/verification-liens-state.json), de sorte que tout le
  catalogue est revérifié régulièrement ;
- les liens morts confirmés (401/403/404) sont écrits dans
  donnees/alertes-liens.json + un rapport lisible donnees/rapport-liens.txt ;
- les codes temporaires (429, 5xx, réseau) ne sont JAMAIS comptés morts :
  l'épisode sera revérifié au tour suivant.

Le script ne modifie jamais le catalogue et se termine toujours avec un
code 0 : un échec de vérification ne doit jamais bloquer la génération
du site.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
CATALOGUE = os.path.join(DATA, 'v3-catalogue.json')
STATE = os.path.join(DATA, 'verification-liens-state.json')
ALERTES = os.path.join(DATA, 'alertes-liens.json')
RAPPORT = os.path.join(DATA, 'rapport-liens.txt')

CODES_MORTS = {401, 403, 404}


def oembed(vid):
    """(code HTTP, titre) pour un identifiant vidéo YouTube."""
    url = ('https://www.youtube.com/oembed?url='
           + urllib.parse.quote('https://www.youtube.com/watch?v=' + vid, safe='')
           + '&format=json')
    req = urllib.request.Request(url, headers={'User-Agent': 'MaMinette-VerifLiens/1.0'})
    for _tentative in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                return r.status, json.load(r).get('title', '')
        except urllib.error.HTTPError as e:
            return e.code, ''
        except Exception:
            time.sleep(1)  # coupure passagère : un seul réessai
    return 0, ''


def _remplacements():
    """Remplacements vidéo validés (même logique que le builder).

    Cohérence du système : si un remplacement est branché pour un épisode
    (site/remplacements/<slug>-<n>.json avec remplaceId), le vérificateur
    contrôle l'identifiant du remplacement — pas l'ancien lien mort — pour
    ne pas produire de fausse alerte après un remplacement.
    """
    surcharges = {}
    for dossier in (os.path.join(BASE, 'site', 'remplacements'),
                    os.path.join(BASE, 'public', 'remplacements')):
        try:
            noms = os.listdir(dossier)
        except Exception:
            continue
        for nom in noms:
            if not nom.endswith('.json'):
                continue
            try:
                with open(os.path.join(dossier, nom), encoding='utf-8') as f:
                    data = json.load(f)
            except Exception:
                continue
            if isinstance(data, dict) and data.get('remplaceId') and data.get('videoId'):
                surcharges[nom[:-5]] = str(data['videoId'])
    return surcharges


def charger_episodes():
    with open(CATALOGUE, encoding='utf-8') as f:
        cat = json.load(f)
    items = cat if isinstance(cat, list) else cat.get('series', cat.get('items', []))
    eps = []
    for s in items:
        if not isinstance(s, dict):
            continue
        slug = s.get('id')
        for e in s.get('episodes') or []:
            if isinstance(e, dict) and e.get('id') and len(str(e['id'])) == 11:
                eps.append({'slug': slug, 'n': e.get('n'), 'vid': str(e['id']),
                            'titre': e.get('titre', '')})
    surcharges = _remplacements()
    if surcharges:
        presents = set()
        for e in eps:
            cle = f"{e['slug']}-{e['n']}"
            presents.add(cle)
            if cle in surcharges:
                e['vid'] = surcharges[cle]
        for cle, vid in surcharges.items():
            if cle not in presents and len(vid) == 11:
                slug, sep, n = cle.rpartition('-')
                if sep:
                    eps.append({'slug': slug,
                                'n': int(n) if n.isdigit() else n,
                                'vid': vid, 'titre': ''})
    return eps


def main():
    ap = argparse.ArgumentParser(description='Vérification de disponibilité des liens vidéo')
    ap.add_argument('--nb', type=int, default=60, help='épisodes contrôlés par passage')
    ap.add_argument('--serie', default='', help='contrôler une seule série (test)')
    ap.add_argument('--delai', type=float, default=0.08, help='pause entre appels (secondes)')
    args = ap.parse_args()

    try:
        eps = charger_episodes()
    except Exception as ex:
        print(f'Catalogue illisible ({ex}) — passage ignoré.')
        return 0
    if not eps:
        print('Aucun épisode vidéo dans le catalogue.')
        return 0

    os.makedirs(DATA, exist_ok=True)
    etat = {'curseur': 0, 'resultats': {}}
    if os.path.exists(STATE):
        try:
            avec = json.load(open(STATE, encoding='utf-8'))
            if isinstance(avec, dict):
                etat = avec
        except Exception:
            pass
    resultats = etat.get('resultats', {}) or {}
    aujourdhui = datetime.now(timezone.utc).strftime('%Y-%m-%d')

    if args.serie:
        cibles = [e for e in eps if e['slug'] == args.serie]
        curseur = etat.get('curseur', 0)
    else:
        curseur = int(etat.get('curseur', 0)) % len(eps)
        nb = min(args.nb, len(eps))
        cibles = [eps[(curseur + i) % len(eps)] for i in range(nb)]
        curseur = (curseur + nb) % len(eps)
    if not cibles:
        print(f'Aucun épisode pour la série « {args.serie} ».')
        return 0

    morts_nouveaux = 0
    for e in cibles:
        code, _titre = oembed(e['vid'])
        cle = f"{e['slug']}-{e['n']}"
        avant = resultats.get(cle, {}).get('code')
        resultats[cle] = {'code': code, 'videoId': e['vid'], 'date': aujourdhui}
        if code in CODES_MORTS and avant not in CODES_MORTS:
            morts_nouveaux += 1
        print(f"{cle} [{e['vid']}] -> {code}")
        if args.delai:
            time.sleep(args.delai)

    etat = {'curseur': curseur, 'resultats': resultats,
            'dernier_passage': datetime.now(timezone.utc).isoformat()}
    courants = {f"{e['slug']}-{e['n']}": e for e in eps}
    alertes = []
    for cle, r in sorted(resultats.items()):
        if r.get('code') in CODES_MORTS:
            cur = courants.get(cle)
            if cur and cur['vid'] == r.get('videoId'):
                alertes.append({'episode': cle, 'slug': cur['slug'], 'n': cur['n'],
                                'videoId': cur['vid'], 'titre': cur['titre'],
                                'code': r['code'], 'constate_le': r.get('date')})
    with open(STATE, 'w', encoding='utf-8') as f:
        json.dump(etat, f, ensure_ascii=False, indent=1)
    with open(ALERTES, 'w', encoding='utf-8') as f:
        json.dump(alertes, f, ensure_ascii=False, indent=1)
    lignes = [f'Verification des liens — {aujourdhui}',
              f'Controles ce passage : {len(cibles)} | total suivi : {len(resultats)} | liens morts en alerte : {len(alertes)}',
              '']
    for a in alertes:
        lignes.append(f"MORT [{a['code']}] {a['episode']} ({a['videoId']}) constate le {a['constate_le']} — {a['titre']}")
    with open(RAPPORT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lignes) + '\n')
    print(f"\nBilan : {len(cibles)} controles, {morts_nouveaux} nouveau(x) mort(s) ce passage, {len(alertes)} alerte(s) au total.")
    return 0


if __name__ == '__main__':
    sys.exit(main())
