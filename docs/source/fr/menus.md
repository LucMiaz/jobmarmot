# Menus et réglages

La barre des menus est en haut de la fenêtre, et en haut de l'écran sur macOS. Sous Windows
et Linux, Alt et la lettre soulignée ouvrent un menu.

![Les menus](images/menus.png)

## Fichier

- **Nouvelle postulation…** (Ctrl+N): ouvre une fenêtre vide pour une postulation que vous
  tapez vous-même.
- **Ouvrir l'Excel** (Ctrl+O): ouvre le fichier Excel de vos postulations. S'il n'existe pas
  encore, JobMarmot propose de le créer.
- **Ouvrir le dossier des PDF**: ouvre le dossier où arrivent les documents du mois.
- **Ouvrir le dossier des lettres**: ouvre le dossier de vos lettres de motivation.
- **Actualiser** (F5): relit l'Excel, par exemple après l'avoir modifié et enregistré.
- **Quitter**: ferme JobMarmot, en demandant d'abord quoi faire des modifications non
  enregistrées.

## Importer

Fermez l'Excel avant d'utiliser ce menu, car JobMarmot y écrit.

- **Synchroniser avec l'extension**: met l'Excel et l'extension au même état, dans les deux
  sens.
- **Importer un CSV…**: lit le fichier écrit par l'extension, ou l'export d'ApplyTrack ou de
  Job Tracker.
- **Compléter depuis les lettres**: remplit les cases vides avec le contact, l'adresse, la
  référence et la date trouvés dans vos lettres.
- **Compléter depuis les sites des employeurs**: cherche le lien, le numéro de référence et l'adresse
  qui manquent, dans les textes enregistrés puis sur la page de l'employeur. LinkedIn, Indeed et
  Job-Room ne sont pas lus: JobMarmot vous donne la liste des annonces à ouvrir vous-même.
- **Récupérer les descriptions LinkedIn**: lit la page publique des annonces LinkedIn encore
  sans description. Une annonce fermée peut rester sans description.

## Annonces

- **Annonces trouvées…** (Ctrl+J): ouvre l'onglet des annonces qui contiennent un de vos mots. La
  première fois, JobMarmot demande ce que vous cherchez.
- **Chercher maintenant**: relit les sites sans attendre le lendemain.
- **Critères de recherche…**: les mots, les lieux et le taux.
- **Sites et flux RSS…**: les sites qui sont lus. Cochez ou décochez un site, ou ajoutez, modifiez et
  supprimez vos propres pages web et flux RSS.
- **Profil et comparaison…**: compare les annonces avec vos qualifications, seul ou avec l'aide
  d'une IA.
- **Lettres pour les annonces gardées…**: fait adapter votre lettre de motivation par une IA à
  chaque annonce gardée.
- **Chercher chaque jour**: si la case est cochée, lit les sites à la première ouverture de la
  journée. Rien n'est lu tant que vous n'avez pas indiqué de mots.

## Réglages

- **Nom, No AVS et canton…**: ce qui est imprimé sur les formulaires. Le nom et le numéro sont
  gardés dans l'Excel, qui doit être fermé pour les changer.
- **Fichiers et dossiers…**: le fichier Excel, le dossier des PDF et celui des lettres.
- **Stockage des données…**: où sont gardés vos postulations, les annonces, vos choix, votre profil
  et vos critères: dans une base de données (SQLite, MariaDB ou PostgreSQL) ou dans des fichiers
  CSV. Vous pouvez changer à tout moment. JobMarmot copie alors toutes les données, sans effacer
  l'ancien stockage. Voir [Où sont mes données](storage.md).
- **Lettres de motivation…**: votre nom et votre adresse, ce que JobMarmot insère dans une lettre, les fichiers
  à créer et les modèles. Voir [Utiliser JobMarmot](use.md).
- **Remplissage de Job-Room…**: ce que l'extension écrit sur job-room.ch quand l'annonce ne le dit pas
  clairement, c'est-à-dire le taux d'occupation et la personne de contact, et s'il faut chercher les adresses manquantes
  dans Zefix et OpenStreetMap. Voir
  [Utiliser JobMarmot](use.md).
- **Navigateur et extension…**: installe l'extension et relie le navigateur.
- **Signature…**: dessine votre signature ou la prend d'une image.
- **Langue**: **Français**, **Deutsch**, **Italiano** ou **English**. La fenêtre change tout de
  suite. L'Excel reste en français, car le formulaire en reprend les valeurs.
- **Apparence**: **Comme le système** suit le réglage clair ou sombre de l'ordinateur;
  **Claire** et **Sombre** imposent l'un des deux. Sous Windows, la barre des menus reste
  claire.
- **Couleurs**: **Simple**, **Astro**, **Grand Budapest**, **Zissou** ou **Moonrise Kingdom**.
  Chacune a une version claire et une version sombre; c'est **Apparence** qui choisit laquelle.
- **Synchroniser à chaque ouverture**: si la case est cochée, synchronise aussi à chaque
  ouverture, et après chaque import ou modification, y compris dans le navigateur.
- **Chercher une mise à jour chaque jour**: si la case est cochée, demande une fois par jour à
  GitHub s'il y a une nouvelle version.
- **Assistant de démarrage…**: repose les questions du premier démarrage, avec vos réponses
  actuelles.

## Aide

- **Mode d'emploi…**: ouvre ce guide dans la langue de JobMarmot.
- **Chercher une mise à jour…**: demande à GitHub la dernière version et propose de
  l'installer.
- **À propos de JobMarmot**: affiche la version et la licence.

Un **clic droit sur une ligne** du tableau propose de modifier la postulation, d'ouvrir
l'annonce, de changer le statut, d'**Écrire la lettre…**, de voir les **Textes du dossier…** ou de la **Remettre aux gardées** si vous n'avez pas encore postulé. **Mes formulaires** ajoute, modifie ou supprime vos
propres formulaires PDF, et ajoute le PDF reçu de l'ORP.
