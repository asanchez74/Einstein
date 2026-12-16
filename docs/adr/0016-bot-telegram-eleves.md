# ADR-0016 — Bot Telegram « Einstein » pour l'accompagnement scolaire

- **Statut :** déployé le 16 décembre 2026 (administrateur validé ; élèves à enregistrer)
- **Date :** 16 décembre 2026

## Contexte

Clara (3e ECG, redoublement) et Noémie (apprentissage ASE) ont chacune un
projet d'accompagnement scolaire. Jusqu'ici, Clara envoie à Tonio, sur
WhatsApp, des photos de ses cours et un vocal décrivant sa demande ; Claude
lit une copie de la base de WhatsApp Desktop, prépare les documents, puis
Tonio les transmet par e-mail.

Limites constatées le 16 décembre 2026 :

- WhatsApp n'offre pas d'API pour un compte personnel : les médias ne sont
  lisibles qu'en fouillant le conteneur de WhatsApp Desktop sur le Mac, et
  les réponses doivent être envoyées à la main ;
- l'API WhatsApp Business exige un numéro dédié, un compte Meta vérifié et un
  webhook public ; les bibliothèques non officielles (WhatsApp Web) violent
  les conditions d'utilisation et exposent le numéro personnel à un blocage ;
- hors du LAN, les élèves n'atteignent Synology Drive que par OpenVPN.

## Décision

Un bot Telegram officiel, nommé « Einstein », géré par un service Docker
Compose sur le DS918+ :

- **API Bot officielle**, en **long polling** (`getUpdates`) : aucun port
  entrant, aucune modification de la FRITZ!Box ni du proxy inverse ;
- **client HTTP en bibliothèque standard** (`urllib`) : aucune dépendance
  ajoutée ; le jeton, présent dans les URL, n'apparaît dans aucune erreur ;
- **registre JSON** hors du dépôt : un administrateur (Tonio) et des élèves,
  chacune avec son identifiant Telegram et son dossier de l'année ;
  tout autre compte, groupe ou canal est ignoré ;
- **réception** : photos (meilleure résolution), vocaux et documents rangés
  dans `<dossier>/_entrant/AAAA-MM-JJ/`, avec un journal `demande.md` ;
  un seul avis par élève et par cycle à l'administrateur (un album Telegram
  arrive en plusieurs messages) ;
- **préparation hors du bot** : Tonio lance le skill de l'élève (`/clara`,
  `/noemie`) dans Claude, qui lit `_entrant/` et dépose un lot dans
  `<dossier>/_sortant/<lot>/` (`message.txt`, PDF, puis `PRET` en dernier) ;
- **envoi validé** : le bot propose chaque lot `PRET` à l'administrateur avec
  deux boutons (Envoyer / Annuler) ; seul un clic de l'administrateur déclenche
  l'envoi à l'élève du lot. L'état (`etat.json`) passe à `envoi_en_cours`
  avant le premier envoi : un double clic ou un redémarrage ne renvoie jamais
  un lot ;
- pas de transcription ni d'IA dans le conteneur : le DS918+ reste léger, la
  transcription des vocaux est faite par Claude sur le Mac.

## Conséquences

- Les élèves doivent utiliser Telegram et écrire au bot plutôt qu'à Tonio.
- Les conversations avec un bot ne sont pas chiffrées de bout en bout : à
  réserver aux supports de cours, pas aux documents sensibles.
- Le jeton est un secret (`/volume1/docker/einstein/secrets/einstein-telegram/`),
  jamais dans Git ; le registre est une donnée runtime
  (`/volume1/docker/einstein/data/einstein-telegram/`).
- Le conteneur écrit dans les dossiers Drive des élèves : il tourne avec l'UID
  et le GID du propriétaire de ces dossiers (`PUID`, `PGID`), et seuls ces
  dossiers sont montés en écriture.
- Ajout d'une élève : une entrée dans le registre et un montage dans
  `compose.yaml`, puis redémarrage.
- Limites de l'API Bot : téléchargement 20 Mo, envoi 50 Mo par fichier.

## Constat au déploiement (16 décembre 2026)

- Bot démarré, healthcheck sain, `/start` et `/statut` répondus ; lot de test
  proposé puis annulé, `etat.json` écrit avec l'UID 1026.
- Synology Drive **ne renvoie pas** vers le Mac les fichiers écrits par le
  conteneur (`etat.json`), et a synchronisé `PRET` vers le NAS avant
  `test.pdf`, resté en attente.
- Décision : les skills lisent `_entrant/` et écrivent `_sortant/` par le
  partage SMB (`/Volumes/Documents`) ; `PRET` liste les fichiers du lot et le
  bot attend qu'ils soient tous présents (avis unique après 10 minutes).
- Chemins réels : `04_Clara/…/3Cpe/2026-2027` et `05_Noemie/01_Apprentissage_ASE`
  (sans accent).

## Alternatives écartées

- WhatsApp Business Cloud API : numéro dédié, vérification Meta, webhook public.
- Bibliothèques WhatsApp Web non officielles : risque de blocage du numéro.
- Génération automatique par l'API Claude dans le bot : coût et perte de la
  relecture humaine ; à réévaluer, avec le même bouton de validation.
