#!/usr/bin/env python3
"""Générateur simplifié de configurations Cisco (IPv6) à partir d'un fichier d'intention.

Usage : python generate_configs.py [intent.json] [dossier_sortie]

Étapes :
  1. charger l'intention (JSON)
  2. construire un modèle : adresses des loopbacks, adresses des liens, voisins BGP
  3. générer une configuration texte par routeur
"""
import ipaddress
import json
import sys
from pathlib import Path


def charger_intention(chemin):
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def construire_modele(intention):
    as_defs = intention["as"]

    # 1. Un dictionnaire par routeur
    routeurs = {}
    for nom_as, a in as_defs.items():
        for r in a["routers"]:
            routeurs[r] = {
                "nom": r,
                "as": nom_as,
                "loopback": None,
                "interfaces": [],
                "voisins_ebgp": [],
            }
    for idx, nom in enumerate(routeurs, start=1):
        routeurs[nom]["router_id"] = f"{idx}.{idx}.{idx}.{idx}"

    # 2. Adressage automatique des loopbacks (/128) depuis loopback_range
    for nom_as, a in as_defs.items():
        reseau = ipaddress.IPv6Network(a["loopback_range"])
        for i, r in enumerate(a["routers"], start=1):
            routeurs[r]["loopback"] = str(reseau.network_address + i)

    # 3. Adressage automatique des liens : un /64 par lien, pris dans la plage
    #    physique de l'AS du routeur "a" (même pour les liens inter-AS)
    pools = {
        nom_as: ipaddress.IPv6Network(a["physical_range"]).subnets(new_prefix=64)
        for nom_as, a in as_defs.items()
    }
    for lien in intention["links"]:
        a, b = lien["a"], lien["b"]
        as_a, as_b = routeurs[a]["as"], routeurs[b]["as"]
        sous_reseau = next(pools[as_a])
        ip_a = sous_reseau.network_address + 1
        ip_b = sous_reseau.network_address + 2
        interne = as_a == as_b

        for routeur, itf, ip in ((a, lien["a_if"], ip_a), (b, lien["b_if"], ip_b)):
            routeurs[routeur]["interfaces"].append({
                "nom": itf,
                "adresse": f"{ip}/64",
                "interne": interne,
                "cout": lien.get("ospf_cost"),
            })

        if not interne:  # session eBGP sur les adresses du lien direct
            routeurs[a]["voisins_ebgp"].append(
                {"adresse": str(ip_b), "as": as_defs[as_b]["number"]})
            routeurs[b]["voisins_ebgp"].append(
                {"adresse": str(ip_a), "as": as_defs[as_a]["number"]})
    return routeurs


def lignes_igp_interface(igp, cout=None):
    if igp == "RIP":
        return [" ipv6 rip RIPng enable"]
    if igp == "OSPF":
        lignes = [" ipv6 ospf 1 area 0"]
        if cout is not None:
            lignes.append(f" ipv6 ospf cost {cout}")
        return lignes
    raise ValueError(f"IGP inconnu : {igp}")


def generer_config(r, routeurs, as_defs):
    a = as_defs[r["as"]]
    igp, asn = a["igp"], a["number"]

    L = [f"hostname {r['nom']}", "ipv6 unicast-routing", "!"]

    # Loopback (annoncée dans l'IGP)
    L += ["interface Loopback0", " no ip address",
          f" ipv6 address {r['loopback']}/128", " ipv6 enable"]
    L += lignes_igp_interface(igp)
    L.append("!")

    # Interfaces physiques (IGP seulement sur les liens internes à l'AS)
    for itf in r["interfaces"]:
        L += [f"interface {itf['nom']}", " no ip address",
              f" ipv6 address {itf['adresse']}", " ipv6 enable", " no shutdown"]
        if itf["interne"]:
            L += lignes_igp_interface(igp, itf["cout"])
        L.append("!")

    # Processus IGP
    if igp == "RIP":
        L += ["ipv6 router rip RIPng", "!"]
    else:
        L += ["ipv6 router ospf 1", f" router-id {r['router_id']}", "!"]

    # BGP : iBGP en full-mesh sur les loopbacks, eBGP sur les liens directs
    ibgp = [x for x in routeurs.values()
            if x["as"] == r["as"] and x["nom"] != r["nom"]]
    L += [f"router bgp {asn}", f" bgp router-id {r['router_id']}",
          " no bgp default ipv4-unicast"]
    for p in ibgp:
        L += [f" neighbor {p['loopback']} remote-as {asn}",
              f" neighbor {p['loopback']} update-source Loopback0"]
    for v in r["voisins_ebgp"]:
        L.append(f" neighbor {v['adresse']} remote-as {v['as']}")
    L += [" !", " address-family ipv6 unicast", f"  network {r['loopback']}/128"]
    # Réseaux des liens directement connectés : sans cela, les adresses de liens
    # ne sont joignables que depuis l'AS (ou le voisin direct), pas depuis l'extérieur.
    # Les réseaux de lien sont uniques (un /64 par lien) : pas de doublon.
    for itf in r["interfaces"]:
        L.append(f"  network {ipaddress.IPv6Interface(itf['adresse']).network}")
    for p in ibgp:
        L += [f"  neighbor {p['loopback']} activate",
              f"  neighbor {p['loopback']} next-hop-self"]
    for v in r["voisins_ebgp"]:
        L.append(f"  neighbor {v['adresse']} activate")
    L += [" exit-address-family", "!", "end"]
    return "\n".join(L) + "\n"


def main():
    chemin = sys.argv[1] if len(sys.argv) > 1 else "intent.json"
    sortie = Path(sys.argv[2] if len(sys.argv) > 2 else "configs")
    sortie.mkdir(parents=True, exist_ok=True)

    intention = charger_intention(chemin)
    routeurs = construire_modele(intention)
    for nom, r in routeurs.items():
        fichier = sortie / f"{nom}.cfg"
        fichier.write_text(generer_config(r, routeurs, intention["as"]),
                           encoding="utf-8")
        print(f"[ok] {fichier}")


if __name__ == "__main__":
    main()
