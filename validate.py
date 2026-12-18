#!/usr/bin/env python3
"""Validation automatique du réseau GNS3 via les consoles des routeurs.

Pour chaque routeur (démarré, configuré) le script vérifie :
  1. BGP    : toutes les sessions attendues (iBGP en full-mesh sur les loopbacks,
              eBGP sur les liens directs) sont Established, avec le bon AS distant.
  2. Routes : la loopback de chaque autre routeur est présente dans la table de
              routage, apprise par l'IGP de l'AS (RIPng/OSPFv3) si même AS, par
              BGP sinon. Pour OSPF, la métrique est comparée à celle calculée
              depuis l'intent (coûts ospf_cost compris) -> valide la commande cost.
  3. Ping   : matrice de ping loopback -> loopback (avec "source Loopback0").

Les attentes sont déduites du fichier d'intention, avec le même modèle que
generate_configs.py (adresses, voisins) : une seule source de vérité.

Usage :
  python validate.py --intent intent.json --gns3 projet.gns3 [--report rapport.md]
  python validate.py --intent intent.json --ports-json ports.json --only X1 Y3 --verbose

Code de sortie : 0 si tout est OK, 1 sinon.
"""
import argparse
import heapq
import ipaddress
import re
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deploy  # noqa: E402  (Console, résolution des ports)
from generate_configs import charger_intention, construire_modele  # noqa: E402


# --------------------------------------------------------------------------
# Analyse des sorties IOS
# --------------------------------------------------------------------------
def norm(adresse):
    """Forme canonique d'une adresse IPv6 (IOS affiche les hexadécimaux en majuscules)."""
    try:
        return ipaddress.ip_address(adresse.split("%")[0].strip()).compressed
    except ValueError:
        return None


def parse_bgp_summary(texte):
    """{adresse voisin: (AS distant, dernière colonne État/PfxRcd)}.

    Gère les adresses IPv6 longues qu'IOS écrit sur leur propre ligne.
    """
    voisins, en_attente = {}, None
    for ligne in texte.replace("\r", "").splitlines():
        t = ligne.split()
        if not t:
            continue
        adr = norm(t[0]) if ":" in t[0] else None
        if adr and len(t) == 1:
            en_attente = adr
            continue
        if adr and len(t) >= 10 and t[1] == "4":
            addr, champs = adr, t[1:]
        elif en_attente and t[0] == "4" and len(t) >= 9:
            addr, champs = en_attente, t
        else:
            continue
        en_attente = None
        voisins[addr] = (int(champs[1]), champs[-1])
    return voisins


def parse_route(texte):
    """(protocole, métrique) depuis 'show ipv6 route <adresse>', ou None."""
    m = re.search(r'Known via "(\w+)[^"]*", distance \d+, metric (\d+)', texte)
    return (m.group(1).lower(), int(m.group(2))) if m else None


def parse_ping(texte):
    """Pourcentage de réussite d'un ping IOS, ou None si la sortie est illisible."""
    m = re.search(r"Success rate is (\d+) percent", texte)
    return int(m.group(1)) if m else None


# --------------------------------------------------------------------------
# Métriques OSPF attendues (Dijkstra sur les coûts de l'intent)
# --------------------------------------------------------------------------
def couts_ospf(intention, routeurs, source, cout_defaut=1):
    """Coût du plus court chemin de `source` vers chaque routeur de son AS."""
    asn = routeurs[source]["as"]
    graphe = {n: [] for n, r in routeurs.items() if r["as"] == asn}
    for lien in intention["links"]:
        a, b = lien["a"], lien["b"]
        if a in graphe and b in graphe:
            c = lien.get("ospf_cost", cout_defaut)
            graphe[a].append((b, c))
            graphe[b].append((a, c))
    dist, file = {source: 0}, [(0, source)]
    while file:
        d, n = heapq.heappop(file)
        if d > dist.get(n, float("inf")):
            continue
        for voisin, c in graphe[n]:
            if d + c < dist.get(voisin, float("inf")):
                dist[voisin] = d + c
                heapq.heappush(file, (d + c, voisin))
    return dist


# --------------------------------------------------------------------------
# Vérifications
# --------------------------------------------------------------------------
class Contexte:
    def __init__(self, intention, args):
        self.intention = intention
        self.as_defs = intention["as"]
        self.routeurs = construire_modele(intention)
        self.args = args

    def asn(self, nom):
        return self.as_defs[self.routeurs[nom]["as"]]["number"]

    def igp(self, nom):
        return self.as_defs[self.routeurs[nom]["as"]]["igp"]


def verifier_bgp(ctx, nom, console):
    r = ctx.routeurs[nom]
    sortie = console.cmd("show bgp ipv6 unicast summary")
    if re.search(r"^% ", sortie, re.M):                       # anciens IOS
        sortie = console.cmd("show bgp ipv6 summary")
    obtenus = parse_bgp_summary(sortie)

    attendus = {}
    for autre, ra in ctx.routeurs.items():
        if autre != nom and ra["as"] == r["as"]:
            attendus[norm(ra["loopback"])] = (ctx.asn(nom), "iBGP", autre)
    for v in r["voisins_ebgp"]:
        attendus[norm(v["adresse"])] = (v["as"], "eBGP", v["adresse"])

    res = []
    for addr, (as_att, type_, desc) in sorted(attendus.items(), key=lambda x: x[1][2]):
        test = f"BGP {type_} {desc}"
        recu = obtenus.get(addr)
        if recu is None:
            res.append((nom, test, False, "voisin absent de 'show bgp ipv6 unicast summary'"))
        elif not recu[1].isdigit():
            res.append((nom, test, False, f"session non établie (état : {recu[1]})"))
        elif recu[0] != as_att:
            res.append((nom, test, False, f"AS distant {recu[0]} au lieu de {as_att}"))
        else:
            res.append((nom, test, True, f"Established, {recu[1]} préfixe(s) reçu(s)"))
    return res


def verifier_routes(ctx, nom, console):
    r = ctx.routeurs[nom]
    igp = ctx.igp(nom)
    couts = (couts_ospf(ctx.intention, ctx.routeurs, nom, ctx.args.default_cost)
             if igp == "OSPF" else {})
    res = []
    for autre, ra in ctx.routeurs.items():
        if autre == nom:
            continue
        meme_as = ra["as"] == r["as"]
        attendu = igp.lower() if meme_as else "bgp"
        test = f"Route vers loopback {autre}"
        info = parse_route(console.cmd(f"show ipv6 route {ra['loopback']}"))
        if info is None:
            res.append((nom, test, False, f"aucune route vers {ra['loopback']}"))
            continue
        proto, metrique = info
        if not proto.startswith(attendu):
            res.append((nom, test, False, f"apprise via {proto}, attendu {attendu}"))
        elif meme_as and igp == "OSPF" and not ctx.args.no_metric:
            attendue = couts[autre] + 1          # +1 : coût de l'interface loopback
            if metrique != attendue:
                res.append((nom, test, False,
                            f"métrique OSPF {metrique}, attendue {attendue} (coûts de l'intent)"))
            else:
                res.append((nom, test, True, f"ospf, métrique {metrique} conforme"))
        else:
            res.append((nom, test, True, f"{proto}, métrique {metrique}"))
    return res


def verifier_pings(ctx, nom, console):
    res = []
    for autre, ra in ctx.routeurs.items():
        if autre == nom:
            continue
        test = f"Ping loopback {autre}"
        sortie = console.cmd(
            f"ping ipv6 {ra['loopback']} source Loopback0 repeat {ctx.args.repeat}", timeout=90)
        pct = parse_ping(sortie)
        if pct is None:
            res.append((nom, test, False, "sortie de ping illisible"))
        else:
            res.append((nom, test, pct >= ctx.args.min_success, f"{pct} % de réussite"))
    return res


def valider_routeur(ctx, nom, hote, port):
    try:
        console = deploy.Console(hote, port)
    except OSError as e:
        return [(nom, "Console", False, f"injoignable ({e}) : routeur démarré ?")]
    try:
        console.pret()
        console.cmd("terminal length 0")
        res = verifier_bgp(ctx, nom, console) + verifier_routes(ctx, nom, console)
        if not ctx.args.skip_ping:
            res += verifier_pings(ctx, nom, console)
        return res
    except (TimeoutError, RuntimeError, ConnectionError) as e:
        return [(nom, "Console", False, f"échec de communication : {e}")]
    finally:
        console.fermer()


# --------------------------------------------------------------------------
# Rapport
# --------------------------------------------------------------------------
def afficher(resultats, verbose):
    par_routeur = {}
    for nom, test, ok, detail in resultats:
        par_routeur.setdefault(nom, []).append((test, ok, detail))
    for nom, lignes in par_routeur.items():
        ok_n = sum(1 for _, ok, _ in lignes if ok)
        print(f"\n== {nom} : {ok_n}/{len(lignes)} tests OK")
        for test, ok, detail in lignes:
            if verbose or not ok:
                print(f"  [{'PASS' if ok else 'FAIL'}] {test} : {detail}")
    total = len(resultats)
    reussis = sum(1 for _, _, ok, _ in resultats if ok)
    print(f"\nRÉSULTAT : {reussis}/{total} tests réussis "
          f"-> {'VALIDATION OK' if reussis == total else 'ÉCHECS DÉTECTÉS'}")
    return reussis == total


def ecrire_rapport(chemin, resultats):
    total = len(resultats)
    reussis = sum(1 for _, _, ok, _ in resultats if ok)
    lignes = [f"# Rapport de validation du réseau", "",
              f"Généré le {datetime.now():%Y-%m-%d %H:%M} : **{reussis}/{total}** tests réussis.", "",
              "| Routeur | Test | Résultat | Détail |", "|---|---|---|---|"]
    for nom, test, ok, detail in resultats:
        lignes.append(f"| {nom} | {test} | {'PASS' if ok else '**FAIL**'} | {detail} |")
    Path(chemin).write_text("\n".join(lignes) + "\n", encoding="utf-8")
    print(f"Rapport écrit dans {chemin}")


# --------------------------------------------------------------------------
def main(argv=None):
    p = argparse.ArgumentParser(description="Validation automatique du réseau GNS3")
    p.add_argument("--intent", required=True, help="fichier d'intention JSON")
    p.add_argument("--gns3", help="fichier projet .gns3 (ports de console)")
    p.add_argument("--ports-json", help='{"X1": 5000, ...} (prioritaire sur le .gns3)')
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--only", nargs="+", help="valider seulement ces routeurs")
    p.add_argument("--repeat", type=int, default=5, help="paquets par ping")
    p.add_argument("--min-success", type=int, default=60,
                   help="%% de réussite minimal d'un ping (le 1er paquet est souvent perdu)")
    p.add_argument("--default-cost", type=int, default=1,
                   help="coût OSPF d'un lien sans ospf_cost (GigabitEthernet = 1)")
    p.add_argument("--no-metric", action="store_true", help="ne pas comparer les métriques OSPF")
    p.add_argument("--skip-ping", action="store_true")
    p.add_argument("--wait", type=int, default=0, help="secondes d'attente (convergence)")
    p.add_argument("--report", help="écrire un rapport Markdown")
    p.add_argument("--verbose", action="store_true", help="afficher aussi les tests réussis")
    args = p.parse_args(argv)

    import json
    ctx = Contexte(charger_intention(args.intent), args)
    noeuds = deploy.charger_projet(args.gns3)[1] if args.gns3 else {}
    ports = json.loads(Path(args.ports_json).read_text()) if args.ports_json else {}
    noms = args.only or list(ctx.routeurs)
    inconnus = [n for n in noms if n not in ctx.routeurs]
    if inconnus:
        raise SystemExit(f"Routeurs inconnus dans l'intent : {', '.join(inconnus)}")

    if args.wait:
        print(f"Attente de {args.wait} s (convergence)...")
        time.sleep(args.wait)
    resultats = []
    for nom in noms:
        try:
            port = deploy.resoudre_port(nom, noeuds, ports)
        except KeyError as e:
            resultats.append((nom, "Console", False, str(e)))
            continue
        print(f"Validation de {nom} (console {args.host}:{port})...", flush=True)
        resultats += valider_routeur(ctx, nom, args.host, port)

    ok = afficher(resultats, args.verbose)
    if args.report:
        ecrire_rapport(args.report, resultats)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
