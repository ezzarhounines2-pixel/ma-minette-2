#!/usr/bin/env python3
"""Horodatage des nouveautes Ma Minette (pour le Salam recapitulatif du matin).

Principe (marqueur / watermark, jamais "maintenant moins X") :
- Un etat durable `donnees/robot-vu.json` garde la premiere date ou chaque
  episode / annonce a ete vu par le robot.
- Au PREMIER passage, tout ce qui existe deja recoit la date de base
  BASELINE (16/12/2026 -> "2026-01-01" ci-dessous) : c'est le catalogue
  deja-la, pas une nouveaute. Ainsi le recap du lendemain ne crie pas
  "tout est nouveau".
- Ensuite, tout episode ou toute annonce JAMAIS VUS recoivent la date
  du jour (UTC). Les autres gardent leur premiere date, pour toujours.
- Le champ `vu_le` (AAAA-MM-JJ) est ecrit dans les objets episodes de
  donnees/v3-catalogue.json et dans les entrees de
  donnees/prochainement.json. L'ancien builder ignore ce champ sans
  erreur ; il servira au builder futur pour le recap "depuis ta
  derniere visite" (comparaison a la date de derniere visite stockee
  cote navigateur).
- Idempotent : le relancer sans changement ne modifie rien.
- Non bloquant cote workflow : en cas d'erreur, le site du passage
  continue (le step echoue en douceur et le passage suivant reessaie).

Lance par le workflow apres les collecteurs epidoses/actus/acteurs.
"""
import json
import pathlib
import datetime
import sys

BASE = pathlib.Path("donnees")
BASELINE = "2026-01-01"
AUJOURD_HUI = datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def load_json(path, defaut):
    try:
        return json.loads(path.read_text())
    except Exception:
        return defaut


def save_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")


def main():
    BASE.mkdir(exist_ok=True)
    etat_path = BASE / "robot-vu.json"
    etat_existe = etat_path.exists()
    etat = load_json(etat_path, {"episodes": {}, "prochainement": {}})
    if not isinstance(etat, dict):
        etat = {"episodes": {}, "prochainement": {}}
    etat.setdefault("episodes", {})
    etat.setdefault("prochainement", {})
    premier_episodes = (not etat["episodes"]) if not etat_existe else False
    premier_proch = (not etat["prochainement"]) if not etat_existe else False
    # Si l'etat existe mais une section est vide (etat neuf), on amorce aussi en base.
    if etat_existe:
        premier_episodes = not etat["episodes"]
        premier_proch = not etat["prochainement"]

    nouveaux_ep = 0
    deja_ep = 0
    cat_path = BASE / "v3-catalogue.json"
    catalogue = load_json(cat_path, None)
    cat_change = False
    if isinstance(catalogue, list):
        for serie in catalogue:
            if not isinstance(serie, dict):
                continue
            sid = serie.get("id") or serie.get("slug") or serie.get("titre") or "?"
            eps = serie.get("episodes")
            if not isinstance(eps, list):
                continue
            for ep in eps:
                if not isinstance(ep, dict):
                    continue
                cle = "%s#%s" % (sid, ep.get("n"))
                if cle not in etat["episodes"]:
                    etat["episodes"][cle] = BASELINE if premier_episodes else AUJOURD_HUI
                    if not premier_episodes:
                        nouveaux_ep += 1
                deja_ep += 1
                if ep.get("vu_le") != etat["episodes"][cle]:
                    ep["vu_le"] = etat["episodes"][cle]
                    cat_change = True
        if cat_change:
            save_json(cat_path, catalogue)
    else:
        print("Horodatage: catalogue illisible/absent, epidoses sautes.", flush=True)

    nouveaux_proch = 0
    tot_proch = 0
    proch_path = BASE / "prochainement.json"
    proch = load_json(proch_path, None)
    proch_change = False
    # Formes connues : liste directe, ou objet {"titres": [...]} (format depot).
    annonces = None
    if isinstance(proch, list):
        annonces = proch
    elif isinstance(proch, dict):
        for _k in ("titres", "annonces", "series", "prochainement"):
            if isinstance(proch.get(_k), list):
                annonces = proch[_k]
                break
        if annonces is None:
            for _v in proch.values():
                if isinstance(_v, list) and _v and isinstance(_v[0], dict):
                    annonces = _v
                    break
    if isinstance(annonces, list):
        for annonce in annonces:
            if not isinstance(annonce, dict):
                continue
            cle = annonce.get("slug") or annonce.get("titre") or "?"
            tot_proch += 1
            if cle not in etat["prochainement"]:
                etat["prochainement"][cle] = BASELINE if premier_proch else AUJOURD_HUI
                if not premier_proch:
                    nouveaux_proch += 1
            if annonce.get("vu_le") != etat["prochainement"][cle]:
                annonce["vu_le"] = etat["prochainement"][cle]
                proch_change = True
        if proch_change:
            save_json(proch_path, proch)
    else:
        print("Horodatage: prochainement illisible/absent, annonces sautees.", flush=True)

    save_json(etat_path, etat)
    print("Horodatage OK (%s) : episodes vus=%d (nouveaux aujourd'hui=%d), "
          "annonces vues=%d (nouvelles=%d). Premier passage catalogue=%s."
          % (AUJOURD_HUI, deja_ep, nouveaux_ep, tot_proch, nouveaux_proch,
             "oui" if premier_episodes else "non"), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
