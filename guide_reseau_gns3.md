# Reproduire le réseau de test sur GNS3

Ce guide permet de refaire, étape par étape, le réseau de 6 routeurs sur GNS3, sans importer de projet.

## 1. Schéma

Deux systèmes autonomes reliés par un lien eBGP :

- **AS X (n° 111)** : routeurs X1, X2, X3, IGP = **RIPng**
- **AS Y (n° 222)** : routeurs Y1, Y2, Y3, IGP = **OSPFv3** (coût 10 sur le lien Y1-Y2)
- **eBGP** entre **X3** et **Y1**
- iBGP en full-mesh entre les loopbacks de chaque AS

```
            AS X (111) - RIPng                     AS Y (222) - OSPFv3

       X2 ----------------+                      +---------------- Y2
       |  Gi2/0           | Gi1/0                | Gi1/0      Gi1/0 |
       |                  X3 ===== eBGP ===== Y1                    |
       | Gi1/0            | Gi2/0    Gi3/0 Gi3/0  Gi2/0            | Gi2/0
       X1 ----------------+                      +---------------- Y3
          Gi2/0
```

## 2. Création de la topologie dans GNS3

### Placer les routeurs

Crée un nouveau projet, puis glisse **6 routeurs** sur le plan de travail et renomme-les **exactement** : `X1`, `X2`, `X3`, `Y1`, `Y2`, `Y3` (clic droit, *Change hostname*, ou double-clic sur le nom). Ne les démarre pas encore.

### Poser les câbles

Utilise l'outil **Add a link** (icône de câble dans la barre latérale gauche). Clique sur un routeur, choisis l'interface, puis clique sur le second routeur et choisis son interface. Il faut **7 liens** :

| # | Routeur A | Interface A | Routeur B | Interface B | Réseau du lien | Protocole |
|---|-----------|-------------|-----------|-------------|----------------|-----------|
| 1 | X1 | GigabitEthernet1/0 | X2 | GigabitEthernet1/0 | `2001:100:1::/64` | RIPng |
| 2 | X1 | GigabitEthernet2/0 | X3 | GigabitEthernet2/0 | `2001:100:1:1::/64` | RIPng |
| 3 | X2 | GigabitEthernet2/0 | X3 | GigabitEthernet1/0 | `2001:100:1:2::/64` | RIPng |
| 4 | Y1 | GigabitEthernet1/0 | Y2 | GigabitEthernet1/0 | `2001:100:2::/64` | OSPFv3 (coût 10) |
| 5 | Y1 | GigabitEthernet2/0 | Y3 | GigabitEthernet2/0 | `2001:100:2:1::/64` | OSPFv3 |
| 6 | Y2 | GigabitEthernet2/0 | Y3 | GigabitEthernet1/0 | `2001:100:2:2::/64` | OSPFv3 |
| 7 | X3 | GigabitEthernet3/0 | Y1 | GigabitEthernet3/0 | `2001:100:1:3::/64` | eBGP |

### Plan d'adressage des loopbacks

| Routeur | Loopback0 | Router-ID |
|---------|-----------|-----------|
| X1 | `2001:100:ff1::1/128` | 1.1.1.1 |
| X2 | `2001:100:ff1::2/128` | 2.2.2.2 |
| X3 | `2001:100:ff1::3/128` | 3.3.3.3 |
| Y1 | `2001:100:ff2::1/128` | 4.4.4.4 |
| Y2 | `2001:100:ff2::2/128` | 5.5.5.5 |
| Y3 | `2001:100:ff2::3/128` | 6.6.6.6 |

## 3. Appliquer les configurations

> **Ne fais pas de drag and drop des fichiers `.cfg` sur les routeurs.** GNS3 affiche « Unsupported file extension cfg » et la configuration n'est jamais appliquée.

Va dans chaque dossier dynamips > ... > configs et supprime les fichiers i1 à i6 pour les remplacer par les fichiers X1 à X6 qu'il faudra renommer en i1_startup-config.cfg, ..., i6_startup-config.cfg.

### X1

```
hostname X1
ipv6 unicast-routing
!
interface Loopback0
 no ip address
 ipv6 address 2001:100:ff1::1/128
 ipv6 enable
 ipv6 rip RIPng enable
!
interface GigabitEthernet1/0
 no ip address
 ipv6 address 2001:100:1::1/64
 ipv6 enable
 no shutdown
 ipv6 rip RIPng enable
!
interface GigabitEthernet2/0
 no ip address
 ipv6 address 2001:100:1:1::1/64
 ipv6 enable
 no shutdown
 ipv6 rip RIPng enable
!
ipv6 router rip RIPng
!
router bgp 111
 bgp router-id 1.1.1.1
 no bgp default ipv4-unicast
 neighbor 2001:100:ff1::2 remote-as 111
 neighbor 2001:100:ff1::2 update-source Loopback0
 neighbor 2001:100:ff1::3 remote-as 111
 neighbor 2001:100:ff1::3 update-source Loopback0
 !
 address-family ipv6 unicast
  network 2001:100:ff1::1/128
  neighbor 2001:100:ff1::2 activate
  neighbor 2001:100:ff1::2 next-hop-self
  neighbor 2001:100:ff1::3 activate
  neighbor 2001:100:ff1::3 next-hop-self
 exit-address-family
!
end
```

### X2

```
hostname X2
ipv6 unicast-routing
!
interface Loopback0
 no ip address
 ipv6 address 2001:100:ff1::2/128
 ipv6 enable
 ipv6 rip RIPng enable
!
interface GigabitEthernet1/0
 no ip address
 ipv6 address 2001:100:1::2/64
 ipv6 enable
 no shutdown
 ipv6 rip RIPng enable
!
interface GigabitEthernet2/0
 no ip address
 ipv6 address 2001:100:1:2::1/64
 ipv6 enable
 no shutdown
 ipv6 rip RIPng enable
!
ipv6 router rip RIPng
!
router bgp 111
 bgp router-id 2.2.2.2
 no bgp default ipv4-unicast
 neighbor 2001:100:ff1::1 remote-as 111
 neighbor 2001:100:ff1::1 update-source Loopback0
 neighbor 2001:100:ff1::3 remote-as 111
 neighbor 2001:100:ff1::3 update-source Loopback0
 !
 address-family ipv6 unicast
  network 2001:100:ff1::2/128
  neighbor 2001:100:ff1::1 activate
  neighbor 2001:100:ff1::1 next-hop-self
  neighbor 2001:100:ff1::3 activate
  neighbor 2001:100:ff1::3 next-hop-self
 exit-address-family
!
end
```

### X3

```
hostname X3
ipv6 unicast-routing
!
interface Loopback0
 no ip address
 ipv6 address 2001:100:ff1::3/128
 ipv6 enable
 ipv6 rip RIPng enable
!
interface GigabitEthernet2/0
 no ip address
 ipv6 address 2001:100:1:1::2/64
 ipv6 enable
 no shutdown
 ipv6 rip RIPng enable
!
interface GigabitEthernet1/0
 no ip address
 ipv6 address 2001:100:1:2::2/64
 ipv6 enable
 no shutdown
 ipv6 rip RIPng enable
!
interface GigabitEthernet3/0
 no ip address
 ipv6 address 2001:100:1:3::1/64
 ipv6 enable
 no shutdown
!
ipv6 router rip RIPng
!
router bgp 111
 bgp router-id 3.3.3.3
 no bgp default ipv4-unicast
 neighbor 2001:100:ff1::1 remote-as 111
 neighbor 2001:100:ff1::1 update-source Loopback0
 neighbor 2001:100:ff1::2 remote-as 111
 neighbor 2001:100:ff1::2 update-source Loopback0
 neighbor 2001:100:1:3::2 remote-as 222
 !
 address-family ipv6 unicast
  network 2001:100:ff1::3/128
  neighbor 2001:100:ff1::1 activate
  neighbor 2001:100:ff1::1 next-hop-self
  neighbor 2001:100:ff1::2 activate
  neighbor 2001:100:ff1::2 next-hop-self
  neighbor 2001:100:1:3::2 activate
 exit-address-family
!
end
```

### Y1

```
hostname Y1
ipv6 unicast-routing
!
interface Loopback0
 no ip address
 ipv6 address 2001:100:ff2::1/128
 ipv6 enable
 ipv6 ospf 1 area 0
!
interface GigabitEthernet1/0
 no ip address
 ipv6 address 2001:100:2::1/64
 ipv6 enable
 no shutdown
 ipv6 ospf 1 area 0
 ipv6 ospf cost 10
!
interface GigabitEthernet2/0
 no ip address
 ipv6 address 2001:100:2:1::1/64
 ipv6 enable
 no shutdown
 ipv6 ospf 1 area 0
!
interface GigabitEthernet3/0
 no ip address
 ipv6 address 2001:100:1:3::2/64
 ipv6 enable
 no shutdown
!
ipv6 router ospf 1
 router-id 4.4.4.4
!
router bgp 222
 bgp router-id 4.4.4.4
 no bgp default ipv4-unicast
 neighbor 2001:100:ff2::2 remote-as 222
 neighbor 2001:100:ff2::2 update-source Loopback0
 neighbor 2001:100:ff2::3 remote-as 222
 neighbor 2001:100:ff2::3 update-source Loopback0
 neighbor 2001:100:1:3::1 remote-as 111
 !
 address-family ipv6 unicast
  network 2001:100:ff2::1/128
  neighbor 2001:100:ff2::2 activate
  neighbor 2001:100:ff2::2 next-hop-self
  neighbor 2001:100:ff2::3 activate
  neighbor 2001:100:ff2::3 next-hop-self
  neighbor 2001:100:1:3::1 activate
 exit-address-family
!
end
```

### Y2

```
hostname Y2
ipv6 unicast-routing
!
interface Loopback0
 no ip address
 ipv6 address 2001:100:ff2::2/128
 ipv6 enable
 ipv6 ospf 1 area 0
!
interface GigabitEthernet1/0
 no ip address
 ipv6 address 2001:100:2::2/64
 ipv6 enable
 no shutdown
 ipv6 ospf 1 area 0
 ipv6 ospf cost 10
!
interface GigabitEthernet2/0
 no ip address
 ipv6 address 2001:100:2:2::1/64
 ipv6 enable
 no shutdown
 ipv6 ospf 1 area 0
!
ipv6 router ospf 1
 router-id 5.5.5.5
!
router bgp 222
 bgp router-id 5.5.5.5
 no bgp default ipv4-unicast
 neighbor 2001:100:ff2::1 remote-as 222
 neighbor 2001:100:ff2::1 update-source Loopback0
 neighbor 2001:100:ff2::3 remote-as 222
 neighbor 2001:100:ff2::3 update-source Loopback0
 !
 address-family ipv6 unicast
  network 2001:100:ff2::2/128
  neighbor 2001:100:ff2::1 activate
  neighbor 2001:100:ff2::1 next-hop-self
  neighbor 2001:100:ff2::3 activate
  neighbor 2001:100:ff2::3 next-hop-self
 exit-address-family
!
end
```

### Y3

```
hostname Y3
ipv6 unicast-routing
!
interface Loopback0
 no ip address
 ipv6 address 2001:100:ff2::3/128
 ipv6 enable
 ipv6 ospf 1 area 0
!
interface GigabitEthernet2/0
 no ip address
 ipv6 address 2001:100:2:1::2/64
 ipv6 enable
 no shutdown
 ipv6 ospf 1 area 0
!
interface GigabitEthernet1/0
 no ip address
 ipv6 address 2001:100:2:2::2/64
 ipv6 enable
 no shutdown
 ipv6 ospf 1 area 0
!
ipv6 router ospf 1
 router-id 6.6.6.6
!
router bgp 222
 bgp router-id 6.6.6.6
 no bgp default ipv4-unicast
 neighbor 2001:100:ff2::1 remote-as 222
 neighbor 2001:100:ff2::1 update-source Loopback0
 neighbor 2001:100:ff2::2 remote-as 222
 neighbor 2001:100:ff2::2 update-source Loopback0
 !
 address-family ipv6 unicast
  network 2001:100:ff2::3/128
  neighbor 2001:100:ff2::1 activate
  neighbor 2001:100:ff2::1 next-hop-self
  neighbor 2001:100:ff2::2 activate
  neighbor 2001:100:ff2::2 next-hop-self
 exit-address-family
!
end
```
