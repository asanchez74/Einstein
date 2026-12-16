# Bot Telegram Einstein

!!! warning "Statut"

    Code et tests écrits le 16 décembre 2026, non déployés
    ([ADR-0016](adr/0016-bot-telegram-eleves.md)).

## Rôle

Clara et Noémie envoient au bot des photos de leurs cours et un vocal qui
décrit leur demande. Le bot range tout dans leur dossier de l'année et
prévient Tonio. Tonio lance le skill de l'élève dans Claude (`/clara`,
`/noemie`), qui prépare les documents et les dépose dans un lot. Le bot
propose le lot à Tonio ; **rien n'est envoyé à une élève sans son clic**.

```text
Élève ──photos + vocal──▶ Bot ──▶ <dossier>/_entrant/AAAA-MM-JJ/
                           │
                           └──▶ Tonio : « 📥 Clara : 15 photo(s), 1 vocal(aux) — /clara »

Claude (/clara) ──▶ <dossier>/_sortant/<lot>/ message.txt + *.pdf + PRET
                           │
Bot ──▶ Tonio : aperçu + [✅ Envoyer à Clara] [❌ Annuler]
                           │ clic
                           └──▶ Clara : message puis PDF
```

## Dossiers des élèves

| Élève | Dossier (vu du Mac, Synology Drive) |
|---|---|
| Clara | `04_Clara/Ecole_Formation/Gymnase/3Cpe/2026-2027` |
| Noémie | `05_Noemie/01_Apprentissage_ASE` |

Dans chacun :

- `_entrant/AAAA-MM-JJ/` : `HHMMSS_photo_<id>.jpg`, `HHMMSS_vocal_<id>.oga`,
  `HHMMSS_doc_<nom>`, et `demande.md` (textes, légendes, fichiers refusés) ;
- `_sortant/<lot>/` : `message.txt` (obligatoire, 4096 caractères au plus),
  les PDF, `PRET` écrit **en dernier** et contenant la liste des fichiers du
  lot (un nom par ligne) ; le bot ne propose le lot que lorsque tous sont
  présents et signale une fois un lot incomplet depuis plus de 10 minutes ;
  il ajoute `etat.json` (`propose`, `envoi_en_cours`, `envoye`, `annule` ou
  `refuse` avec la raison).

!!! warning "Passer par SMB, pas par Synology Drive"

    Test du 16 décembre 2026 : Synology Drive ne synchronise pas les fichiers
    dans l'ordre d'écriture (`PRET` arrivé sur le NAS avant `test.pdf`) et ne
    renvoie pas vers le Mac les fichiers écrits par le conteneur
    (`etat.json`, et donc `_entrant/`). Lire `_entrant/` et écrire `_sortant/`
    par le partage SMB monté sur le Mac (`/Volumes/Documents/…`).

Nom de lot : lettres, chiffres, `_`, `.`, `-`, 48 caractères au plus
(par exemple `2026-12-16_allemand_sonnenallee`).

## Mise en service

1. **Créer le bot** dans Telegram avec `@BotFather` : `/newbot`, nom
   « Einstein », identifiant libre se terminant par `bot`. Garder le jeton.
2. **Secret** sur le NAS :

    ```bash
    sudo mkdir -p /volume1/docker/einstein/secrets/einstein-telegram
    sudo sh -c 'umask 077; cat > /volume1/docker/einstein/secrets/einstein-telegram/telegram_token'
    ```

    Coller le jeton, Entrée, puis Ctrl-D. Rendre le fichier lisible par `PUID`.

3. **Identifiants Telegram** : avant d'écrire le registre, chacun (Tonio,
   Clara, Noémie) envoie `/start` au bot ; le bot répond avec l'identifiant de
   la personne. Pour obtenir ces réponses, démarrer une première fois le
   service avec un registre provisoire, ou relever les identifiants avec
   `@userinfobot`.
4. **Registre** : copier `config/telegram-eleves.example.json` dans
   `/volume1/docker/einstein/data/einstein-telegram/config/eleves.json` et
   remplacer les identifiants. Créer aussi `.../einstein-telegram/state`.
5. **Variables** : `cp compose/einstein-telegram/.env.example compose/einstein-telegram/.env`,
   puis adapter `PUID`/`PGID` (`id tonio`) et les chemins, vérifiés avec
   `ls /volume1/Documents/` (accents en NFD).
6. **Vérifier sans réseau**, puis démarrer :

    ```bash
    cd ~/Development/Einstein/compose/einstein-telegram
    sudo docker compose run --rm bot python -m einstein_core.telegram --verifier
    ../../scripts/stack-up.sh einstein-telegram
    ```

7. **Tester** : Clara envoie une photo ; vérifier l'avis à Tonio et le
   fichier dans `_entrant/`. Puis un lot de test avec `PRET`, et le bouton.

## Contrôles

- Healthcheck : `sudo docker inspect --format '{{.State.Health.Status}}' einstein-telegram`.

## Ajouter une élève

1. Monter son dossier dans `compose.yaml` (cible `/eleves/<cle>`).
2. Ajouter son entrée au registre (`cle`, `nom`, `telegram_id`, `dossier`,
   `skill`).
3. `--verifier`, puis redémarrer le service.

## Sécurité

- Seuls les comptes du registre sont traités ; groupes et canaux ignorés.
- Seul l'administrateur peut valider un envoi ; un lot n'est envoyé qu'à
  l'élève dont il vient (clé dans le bouton, chemin vérifié).
- Les conversations avec un bot ne sont pas chiffrées de bout en bout :
  supports de cours uniquement.
- Le jeton n'apparaît dans aucune erreur ni aucun journal ; en cas de fuite,
  `/revoke` dans `@BotFather`, puis remplacer le fichier secret.

## Retour arrière

```bash
../../scripts/stack-down.sh einstein-telegram
```

Les dossiers `_entrant/` et `_sortant/` restent en place ; les élèves
reviennent à l'envoi par WhatsApp et Tonio à l'e-mail.
