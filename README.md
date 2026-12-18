# Projet GNS

Groupe 10

Antoine, Tim, Clément et Haoqi
______________________________________________________________
GNS : 
- inventaire : info avec toute l'infra du réseau
- intention de configuration de réseau
______________________________________________________________

Script écrit en python qui génère la configuration associée à un fichier Json :
Entrée : le fichier Json 
Sortie : un dossier qui contient toutes les configs des routeurs

Script qui déplace automatiquement les configs et les réinitialise
Entrée : dossier config
Sortie : rien 

Fichier texte avec l'inventaire des routeurs et l'infra du réseau

Dossier GNS avec les configs par défaut
______________________________________________________________
Faire valider ses config avant la soutenance (27 janvier)
soutenance de 20min :
- mise en route du réseaux
- Q&R structure réseau 
______________________________________________________________
Configuration automatique:
1 AS en RIP
1 AS en OSPF
rendre l'appel de loopback routable dans IGP's
deploy BGP

Your goal is to define a json or xml structure that describes your network intents + archi du réseau

Develop software that automates the generation of router configuration based on an intent file.

Addressage du réseau
• Human defined: The intent file will contain the IP addresses of the interfaces.
• Automated: The intent file will contain an IP range that will be used for the addressing of the
physical and loopback interfaces of a given AS. The script will allocate subnets from the specified
range. It is recommended to provide an IP range for the physical interfaces and another IP range
for the loopback interfaces.

Politiques BGP :

• Learn how to tag routes received from eBGP neighbours with communities.
• Learn how to configure iBGP sesssions to transmit communities along with BGP paths.
• Learn how to filter routes using route-maps based on BGP communities.
• Tag paths received from an eBGP neighbor with a community in your gns setup.
• Filter the paths advertised to another eBGP neighbor so as to only advertise the paths which have
the community.
Once this is done, you can automate your external policies in your network configuration tool.
• Adapt your intent file so as to be able to describe whether a neigbhouring AS is a customer, a
provider, or a settlement-free peer.
• Automate the setting of the local-pref attribute of BGP paths so as to prefer customers over
settlement-free peers over providers.
• Automate the configuration of your policies using communities so as to only propagate customer
paths to providers and settlement-free peers.
• Enjoy the fact that your peers and providers no longer get free rides on your network(s) :)

Politiques OSPF :
Learn how to set the metric of a link in OSPF using the cost command.
• Validate the effect of the cost command has on your internal routing.
• Allow for the configuration of such costs in your intent file.

Possibilités : 

- You can manually replace the startup-config files in your project in order to update the configuration
- You can write a script which knows in which directory each router is, and copies the generated config files in the right location.

- You can write a script that connects to your routers with telnet through a management interface, and
emulates the writing of the configurations in the console in the cli. Note: This is a bonus. You MUST
also provide generation of config files.
=======
Antoine, Tim et Clément

GNS : 
- inventaire : info avec toute l'infra du réseau
- intention de configuration de réseau

langage que l'on veut ( Python )

faire valider ses config avant la soutenance ( 27 janvier )
soutenance de 20min :
- mise en route du réseaux
- Q&R structure réseau 