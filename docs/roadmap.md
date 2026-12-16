# Roadmap

Cette roadmap décrit l'évolution progressive de la plateforme Einstein.

Les choix techniques peuvent évoluer au fil des validations. Toute décision
structurante est documentée dans une ADR.

## Sprint 1 — Infrastructure

**Statut : terminé**

- [x] Initialisation du dépôt Git
- [x] Développement avec VS Code sur le Mac
- [x] Documentation avec MkDocs
- [x] Accès distant par OpenVPN
- [x] Accès SSH au Synology
- [x] VS Code Remote SSH
- [x] Roadmap et premières décisions d'architecture

## Sprint 2 — Socle Docker reproductible

**Statut : terminé et validé**

- [x] Dépôt GitHub privé comme référence centrale
- [x] Deploy key GitHub en lecture seule sur le NAS
- [x] Séparation du code et des données persistantes
- [x] Arborescence `/volume1/docker/einstein`
- [x] Conventions Docker Compose
- [x] Modèle Compose réutilisable
- [x] Limites mémoire adaptées au DS918+
- [x] Pondération CPU avec `cpu_shares`
- [x] Conteneur exécuté sans privilèges inutiles
- [x] Système de fichiers du conteneur en lecture seule
- [x] Healthcheck
- [x] Publication des ports d'administration sur `127.0.0.1`
- [x] Rotation des journaux
- [x] Service de validation `smoke-test`
- [x] Scripts standardisés d'exploitation
- [x] Sauvegarde avec manifeste et empreinte SHA-256
- [x] Cycle complet de déploiement et de restauration validé
- [x] Documentation et ADR du socle Docker

Les composants Traefik, PostgreSQL et Qdrant ne font pas partie du Sprint 2.
Ils ne seront ajoutés que lorsqu'un besoin applicatif réel le justifiera.

## Sprint 3 — Socle applicatif Einstein

**Statut : terminé — clôture documentaire le 16 octobre 2026**

État des livrables :

- [x] Définir l'architecture applicative (ADR-0005)
- [x] Choisir le socle technique de l'API Einstein (Python 3.14 et FastAPI)
- [x] Créer un premier service applicatif léger
- [x] Mettre en place la configuration par environnement
- [x] Documenter les secrets applicatifs (implémentation différée : aucun secret requis)
- [x] Ajouter les endpoints de santé et de version
- [x] Mettre en place les tests automatisés et les valider localement
- [x] Préparer l'accès par le reverse proxy Synology (validation NAS consignée au Sprint 3)
- [x] Documenter la décision d'architecture applicative
- [x] Finaliser la documentation opérationnelle
- [x] Consolider les preuves de validation NAS avec date et commit

Les 8 tests locaux passent sous Python 3.14.4. Le déploiement au commit
`0c99e5d` est validé fonctionnellement sur le NAS. Les preuves, leur chronologie
et les limites figurent dans le
[Sprint 3 — Socle applicatif](sprints/sprint-3-socle-applicatif.md).

## Sprint 4 — Premier inventaire Einstein Maison

**Statut : terminé — clôture documentaire le 17 octobre 2026**

- [x] Confirmer les données et le contrat d'API en lecture (catalogue de trois équipements)
- [x] Charger et valider un catalogue déclaratif JSON
- [x] Exposer la liste et le détail des équipements
- [x] Tester les routes et les erreurs de configuration
- [x] Fournir une commande de validation du catalogue avant déploiement
- [x] Documenter stockage, sauvegarde et déploiement du catalogue
- [x] Valider sur le NAS sans nouvelle infrastructure
- [x] Vérifier la sauvegarde et le catalogue extrait en répertoire temporaire

Déployé au commit `a15e636`, accès LAN/VPN et refus externe vérifiés.
Voir le [bilan du Sprint 4](sprints/sprint-4-inventaire-maison.md).

## Sprint 5 — Questions sur l'inventaire

**Statut : terminé — clôture le 17 octobre 2026**

- [x] API de questions en langage naturel sur le catalogue Maison
- [x] Interface fournisseur et adaptateur OpenAI Responses
- [x] Configuration, secret par fichier et limites d'appel
- [x] Tests sans réseau et premiers essais réels séparés
- [x] Valider la connexion officielle Plus et le catalogue du compte
- [x] Brancher l’adaptateur Plus et valider une première génération locale
- [x] Déployer Plus sur le NAS et valider une réponse HTTPS
- [x] Évaluer les cas connus, inconnus et les instructions malveillantes testées
- [x] Retirer les copies connues de session après transfert au NAS
- [x] Documenter la révocation (paramètres ChatGPT, procédure non exécutée)
- [x] Afficher l'échéance de session sans jeton (`--status`)
- [x] Valider le renouvellement réel sur le NAS, puis une question HTTPS après rotation
- [x] Distinguer la limite d'usage Plus (HTTP 429) d'une panne fournisseur
- [x] Confirmer les tâches DSM du routage retour VPN
- [x] Documentation et validation NAS

Le contrôle après redémarrage du NAS reste suivi séparément.

Claude (Anthropic) est reporté : l’abonnement Max ne peut pas être utilisé par une application tierce et aucune facturation API n’est ouverte pour l’instant (voir ADR-0007).
Voir le [cadrage du Sprint 5](sprints/sprint-5-questions-inventaire.md).

## Sprint 6 — Recherche documentaire

**Statut : terminé — clôture le 19 octobre 2026 (sous-dossier `Lombard Odier`)**

Recherche locale sur les PDF, Word `.docx` et textes du dossier choisi
`/volume1/Documents/03_Tonio/Travail`, avec extraits et sources, sans transmission à l’IA.
Voir le [Sprint 6](sprints/sprint-6-recherche-documentaire.md). Le dossier
complet dépasse les plafonds ; le sous-dossier `Lombard Odier` est indexé en
arrière-plan, scans compris grâce à l’OCR local (ADR-0010) : 55 documents
cherchables sur 57. Accès LAN/VPN, refus externe et pertinence sont validés.
Reportés : dossier complet (index persistant), mode de transcription OpenAI.
L’interface utilisateur avec authentification est la priorité suivante.

## Sprint 7 — Interface web et authentification

**Statut : terminé — clôture le 25 octobre 2026**

- [x] Authentification à compte unique (empreinte scrypt, sessions, limite d'échecs)
- [x] Ouverture des documents sources limitée à l'index
- [x] Interface web sans framework : documents, question IA, inventaire
- [x] Déploiement NAS, validation Mac (LAN) et iPhone (VPN)

Voir le [Sprint 7](sprints/sprint-7-interface.md) et
l'[ADR-0011](adr/0011-interface-authentification.md).

## Étapes ultérieures

Les étapes suivantes seront planifiées après validation du socle applicatif :

- intégration des fournisseurs de modèles IA ;
- orchestration des agents ;
- mémoire et recherche documentaire ;
- workflows ;
- observabilité ;
- automatisation des sauvegardes ;
- éventuelle base PostgreSQL ;
- éventuelle base vectorielle, uniquement si le besoin est démontré.

## Exploitation du socle

Le [guide Einstein Core](einstein-core-operations.md) décrit la configuration,
le déploiement, les contrôles HTTP et les futurs secrets. LAN et VPN sont
autorisés ; la requête de readiness depuis la connexion Internet externe
testée a reçu HTTP 403 avant redéploiement.

La sauvegarde/restauration Pi-hole et la planification de synchronisation DHCP
restent au suivi d'exploitation. Un Pi-hole secondaire synchronisé est
déployé et distribué par le DHCP le 1er novembre 2026
([ADR-0012](adr/0012-pihole-secondaire.md)). Voir les limites consignées à la clôture du
Sprint 3.

Sauvegarde du NAS selon la règle 3-2-1
([ADR-0014](adr/0014-strategie-sauvegarde-3-2-1.md)) : Swiss Backup hors site
et copie locale vers le DS212j en service depuis le 2 novembre 2026, Glacier
conservé en archive froide, disque USB à acheter. Messagerie migrée
vers Infomaniak, contacts et agendas vers iCloud, le 6 novembre 2026
([ADR-0013](adr/0013-migration-messagerie-infomaniak.md)). Incidents du
[1er novembre](incidents/2026-11-01-suppression-volume1.md) et du
[4 novembre 2026](incidents/2026-11-04-saturation-perte-ecritures.md).

Homebridge est passé le 10 novembre 2026 du conteneur DSM `oznu/homebridge`
à une stack Compose `homebridge/homebridge` (démarrages bloqués par le délai
de s6) ; KNX, hors service depuis le passage à Homebridge 2, est rétabli par
`homebridge-knx` 0.6.0 ; `eibd` du DS212j relancé, avec adresse fixe et
surveillance
([ADR-0015](adr/0015-homebridge-compose.md),
[incident du 10 novembre 2026](incidents/2026-11-10-coupure-courant-domotique.md)).

Bot Telegram « Einstein » pour l'accompagnement scolaire de Clara et de
Noémie : code, tests et documentation écrits le 16 décembre 2026, non
déployés ([ADR-0016](adr/0016-bot-telegram-eleves.md),
[guide](telegram-einstein.md)). Réception des photos et vocaux dans les
dossiers des élèves, envoi des documents après validation de Tonio.
