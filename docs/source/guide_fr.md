# Mode d'emploi (français)

## Installation (une fois)

1. Sous Windows, ouvrez le fichier `setup.exe` et choisissez la langue: JobMarmot s'ajoute au
   menu Démarrer. Ailleurs, décompressez l'application à un endroit définitif et ouvrez
   `JobMarmot`.
2. Un assistant pose quelques questions. Gardez ce qui est proposé si vous hésitez, tout peut
   être changé plus tard dans le menu **Réglages**.
   - La **langue** de l'application.
   - Le **fichier Excel**, le dossier des PDF et celui de vos lettres de motivation.
   - Votre **nom**, votre numéro AVS et votre **canton**. Le canton détermine la langue du
     formulaire 716.007, qui est le même dans toute la Suisse. Pour l'allemand et l'italien,
     JobMarmot vous demande une fois le fichier officiel.
   - La **base de données**. SQLite convient sans réglage.
   - Le **navigateur**. Cliquez sur **Installer dans Firefox** pour ajouter l'extension.
3. Choisissez **Réglages → Signature…** si vous voulez signer les PDF. L'image reste sur votre
   ordinateur.

![L'assistant](images/assistant_fr.png)

## Pour chaque annonce

1. Ouvrez l'annonce et cliquez sur le bouton de l'extension (ou Alt+Maj+J).
2. Vérifiez les champs marqués **À vérifier** et choisissez une suggestion au besoin.
3. Quand vous avez postulé, cliquez sur *Aujourd'hui* à côté de *Postulé le*.
4. Cliquez sur **Enregistrer**.

Vous pouvez cliquer ailleurs à tout moment. Ce que vous avez tapé est gardé et revient
quand vous rouvrez l'extension sur la même annonce.

Plus tard, ouvrez l'annonce ou l'onglet **Mes postulations** pour ajouter la date de
l'entretien, du refus ou de l'engagement.

Pour une postulation sans annonce en ligne, cliquez sur **Ajouter…** dans l'application (ou
Ctrl+N) et remplissez la fenêtre.

Vous pouvez aussi commencer par l'extension. Ses réglages proposent alors de télécharger
l'application, et la page change toute seule dès que tout est relié.

## Chaque mois

1. Fermez l'Excel et ouvrez l'application. Les postulations de l'extension sont
   reportées dans l'Excel, et celles de l'Excel dans l'extension.
2. Choisissez **Importer → Compléter depuis les lettres** pour ajouter les personnes de
   contact, les adresses et les références lues dans vos lettres de motivation, nommées
   `AAAAMMJJ_Employeur_reference.docx`.
3. Contrôlez les postulations. Choisissez une ligne et cliquez sur son nouveau statut, par
   exemple **Entretien** ou **Négatif**. Un double-clic ouvre toutes les données, avec la
   description et les notes. Vous pouvez aussi les modifier dans l'Excel. Tout arrive dans
   l'extension à la synchronisation suivante.
4. Choisissez le mois et cliquez sur **Générer le PDF**.
5. Vérifiez le PDF et envoyez-le au plus tard le 5 du mois suivant.

### Sur Job-Room

Job-Room prend les postulations une par une et n'importe pas de fichier.

1. Choisissez le mois et cliquez sur **Préparer Job-Room**.
2. Dans le navigateur, connectez-vous à job-room.ch, ouvrez le mois et le formulaire d'une
   nouvelle postulation.
3. Cliquez sur le bouton de l'extension, puis sur une postulation de l'onglet
   **Job-Room**. Le formulaire se remplit.
4. Vérifiez et enregistrez vous-même, puis passez à la suivante.

### Hors de Suisse

Choisissez **Hors de Suisse** comme canton pour obtenir une liste simple, en quatre
langues. Si votre office a son propre formulaire PDF, ajoutez-le avec **Mes formulaires →
Ajouter un formulaire PDF…**: JobMarmot propose ce qui va dans chaque champ, vous corrigez
et confirmez.

## Les menus

La barre des menus est en haut de la fenêtre, et en haut de l'écran sur macOS. Sous Windows
et Linux, Alt et la lettre soulignée ouvrent un menu.

![Les menus](images/menus_fr.png)

### Fichier

- **Nouvelle postulation…** (Ctrl+N): ouvre une fenêtre vide pour une postulation que vous
  tapez vous-même.
- **Ouvrir l'Excel** (Ctrl+O): ouvre le fichier Excel de vos postulations. S'il n'existe pas
  encore, JobMarmot propose de le créer.
- **Ouvrir le dossier des PDF**: ouvre le dossier où arrivent les documents du mois.
- **Ouvrir le dossier des lettres**: ouvre le dossier de vos lettres de motivation.
- **Actualiser** (F5): relit l'Excel, par exemple après l'avoir modifié et enregistré.
- **Quitter**: ferme JobMarmot, en demandant d'abord quoi faire des modifications non
  enregistrées.

### Importer

Fermez l'Excel avant d'utiliser ce menu, car JobMarmot y écrit.

- **Synchroniser avec l'extension**: met l'Excel et l'extension au même état, dans les deux
  sens.
- **Importer un CSV…**: lit le fichier écrit par l'extension, ou l'export d'ApplyTrack ou de
  Job Tracker.
- **Compléter depuis les lettres**: remplit les cases vides avec le contact, l'adresse, la
  référence et la date trouvés dans vos lettres.
- **Récupérer les descriptions LinkedIn**: lit la page publique des annonces LinkedIn encore
  sans description. Une annonce fermée peut rester sans description.

### Réglages

- **Nom, No AVS et canton…**: ce qui est imprimé sur les formulaires. Le nom et le numéro sont
  gardés dans l'Excel, qui doit être fermé pour les changer.
- **Fichiers et dossiers…**: le fichier Excel, le dossier des PDF et celui des lettres.
- **Base de données…**: où les postulations sont enregistrées.
- **Navigateur et extension…**: installe l'extension et relie le navigateur.
- **Signature…**: dessine votre signature ou la prend d'une image.
- **Langue**: **Français**, **Deutsch**, **Italiano** ou **English**. La fenêtre change tout de
  suite. L'Excel reste en français, car le formulaire en reprend les valeurs.
- **Apparence**: **Comme le système** suit le réglage clair ou sombre de l'ordinateur;
  **Claire** et **Sombre** imposent l'un des deux. Sous Windows, la barre des menus reste
  claire.
- **Synchroniser à chaque ouverture**: si la case est cochée, synchronise aussi à chaque
  ouverture, et après chaque import ou modification.
- **Chercher une mise à jour chaque jour**: si la case est cochée, demande une fois par jour à
  GitHub s'il y a une nouvelle version.
- **Assistant de démarrage…**: repose les questions du premier démarrage, avec vos réponses
  actuelles.

### Aide

- **Chercher une mise à jour…**: demande à GitHub la dernière version et propose de
  l'installer.
- **À propos de JobMarmot**: affiche la version et la licence.

Un **clic droit sur une ligne** du tableau propose de modifier la postulation, d'ouvrir
l'annonce ou de changer le statut. **Mes formulaires** ajoute, modifie ou supprime vos
propres formulaires PDF.

## Mises à jour

JobMarmot cherche une fois par jour si une nouvelle version est publiée sur GitHub. Cliquez
alors sur le bouton **Mettre à jour…**, en haut de la fenêtre. Fermez
d'abord le navigateur.

Une annonce enregistrée sans date de postulation n'apparaît pas sur le formulaire.
