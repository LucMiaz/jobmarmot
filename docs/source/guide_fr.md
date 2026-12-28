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
   - Le **stockage des données**. SQLite convient sans réglage.
   - Les **mots à trouver** dans les nouvelles annonces, et les **sites** à lire. Quatre sites
     généraux sont cochés. Cochez aussi ceux de vos domaines: environnement, recherche, hautes
     écoles, informatique ou pharma. Laissez les mots vides si vous ne cherchez pas d'annonces.
   - Le **navigateur**. Cliquez sur **Installer dans Firefox** pour ajouter l'extension.
3. Choisissez **Réglages → Signature…** si vous voulez signer les PDF. L'image reste sur votre
   ordinateur.

![L'assistant](images/assistant_fr.png)

## Trouver des annonces

Choisissez **Annonces → Annonces trouvées…** et indiquez vos mots. JobMarmot lit une fois par
jour les annonces de la Confédération, des CFF, de publicjobs.ch (cantons, communes et
institutions) et de myScience (hautes écoles et recherche), puis montre celles qui contiennent
au moins un de vos mots. Elles sont dans l'onglet **Annonces trouvées** de la fenêtre
principale, dont le titre donne leur nombre.

![Annonces trouvées](images/posts_fr.png)

- Un mot doit être exact: « OFEV » ne trouve pas « OFEN ». Une étoile remplace la fin d'un mot,
  « Biblioth* » trouve « Bibliothekar ».
- Donnez les mots dans toutes les langues que vous lisez. Les annonces d'un canton n'existent
  souvent que dans une langue.
- **Lieux** accepte les cantons par leurs deux lettres, mais aussi des villes, des régions et des
  pays: « JU, NE, Besançon, Alsace, Suède ». « FR » est Fribourg, pour le pays écrivez « France ».
  JobMarmot cherche le nom dans le lieu indiqué par l'annonce: « Alsace » ne trouve pas une
  annonce qui dit seulement « Strasbourg ».
- Les annonces auxquelles vous avez déjà postulé ne sont plus montrées. La ligne au bas de
  l'onglet les compte avec celles que vous avez gardées ou écartées.
- **Garder** met une annonce de côté, **Écarter** la cache pour toujours.
- **Annonces → Sites et flux RSS…** propose 22 autres sites par domaine, par exemple
  naturschutz.ch, Pro Natura, le WSL, l'Eawag ou l'Université de Berne. Ils ne sont lus que si
  vous les cochez.
- Le même menu ajoute la page des offres d'un employeur ou un flux RSS.
  **Tester** montre les annonces trouvées. Une page construite par un script ne peut pas être
  lue.
- **J'ai postulé…** ouvre une postulation déjà remplie. Vérifiez-la et enregistrez.
- Le site des CFF peut refuser les programmes (réponse 403). Enregistrez alors ses annonces avec
  l'extension.
- Job-Room, LinkedIn et Indeed ne veulent pas être lus par un programme. Cherchez-y vous-même
  et enregistrez l'annonce ouverte avec l'extension: elle apparaît parmi les annonces gardées.

### Comparer avec votre profil

**Annonces → Profil et comparaison…** dit à quel point une annonce vous convient.

![Profil et comparaison](images/profile_fr.png)

1. Choisissez votre IA en haut et cliquez sur **Ouvrir** suivi de son nom.
2. Sur la page de l'IA, connectez-vous si nécessaire, puis cliquez sur le bouton de l'extension. Il
   insère les instructions. Ajoutez votre CV et si possible deux ou trois lettres de motivation, puis
   envoyez. L'IA vous demande ce qui manque, par
   exemple un niveau de langue. Vous pouvez passer une question.
3. Copiez le profil et cliquez sur **Coller le profil**, ou enregistrez-le comme fichier et cliquez
   sur **Choisir un fichier…**.

Les annonces reçoivent alors de 0 à 100 points et les meilleures viennent en premier. JobMarmot
fait cela seul, en comptant des mots. Pour un avis plus fin, cliquez sur **Ouvrir** sous *Avis d'une
IA*, puis sur le bouton de l'extension, et ajoutez les quatre fichiers qu'elle nomme. Copiez la réponse et cliquez sur **Coller la réponse**.

### Adapter votre lettre de motivation

**Annonces → Lettres pour les annonces gardées…** demande à votre IA d'adapter votre lettre à chaque
annonce que vous avez gardée.

![Lettres pour les annonces gardées](images/letters_fr.png)

1. Cochez les annonces voulues. La première à se fermer est en haut.
2. Cliquez sur **Ouvrir** suivi du nom de votre IA, puis sur le bouton de l'extension dans la page.
3. Ajoutez les fichiers nommés, votre lettre de motivation, de préférence en Word, et votre CV si
   vous le souhaitez. Envoyez.

L'IA demande d'abord ce qui manque, puis montre une première lettre et attend votre avis. Ses
instructions lui interdisent d'inventer quoi que ce soit sur vous. Relisez tout de même chaque
lettre avant de l'envoyer.

Sans l'extension, cliquez sur **Copier les instructions** ou **Voir les fichiers**, et donnez le tout à
votre IA vous-même. Pour une autre IA, tapez l'adresse de son chat et cliquez sur **Ajouter**.

JobMarmot n'envoie rien lui-même, mais le fournisseur de l'IA voit ce que vous lui donnez. Une IA
qui travaille sur votre ordinateur peut lire le dossier `ai` des réglages et y écrire sa réponse;
JobMarmot la lit à l'ouverture de l'onglet.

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
4. Choisissez le mois et cliquez sur **Générer le PDF**. Le bouton **Ouvrir le dossier**, à
   côté, devient alors bleu et montre où est le document.
5. Vérifiez le PDF et envoyez-le au plus tard le 5 du mois suivant.

### Sur Job-Room

Job-Room prend les postulations une par une et n'importe pas de fichier.

1. Choisissez le mois et cliquez sur **Préparer Job-Room**.
2. Dans le navigateur, connectez-vous à job-room.ch, ouvrez le mois et le formulaire d'une
   nouvelle postulation.
3. Cliquez sur le bouton de l'extension, puis sur une postulation de l'onglet
   **Job-Room**. Le formulaire se remplit.
4. Vérifiez et enregistrez vous-même, puis passez à la suivante.

### Le PDF reçu de l'ORP

Certains ORP envoient pour chaque mois le formulaire 716.007 f, déjà imprimé avec votre nom, votre
No AVS, le mois et un code-barres, mais sans champs à remplir. Cliquez sur **Mes formulaires →
Ajouter le PDF reçu de l'ORP…** et choisissez un ou plusieurs de ces fichiers. JobMarmot y lit le
mois et remplit ensuite ce PDF-là, sans rien changer à ce que l'ORP a imprimé.

Le code-barres change chaque mois: ajoutez donc le PDF de chaque mois. S'il manque, JobMarmot
utilise le formulaire vierge et vous le dit.

### Garder le PDF modifiable

JobMarmot imprime les valeurs sur le formulaire et retire les champs: le PDF a ainsi le même aspect
partout. Cochez **Garder modifiable** si vous voulez encore corriger le PDF vous-même. L'aspect dépend
alors du programme qui l'ouvre.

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

### Annonces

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

### Réglages

- **Nom, No AVS et canton…**: ce qui est imprimé sur les formulaires. Le nom et le numéro sont
  gardés dans l'Excel, qui doit être fermé pour les changer.
- **Fichiers et dossiers…**: le fichier Excel, le dossier des PDF et celui des lettres.
- **Stockage des données…**: où sont gardés vos postulations, les annonces, vos choix, votre profil
  et vos critères: dans une base de données (SQLite, MariaDB ou PostgreSQL) ou dans des fichiers
  CSV. Vous pouvez changer à tout moment. JobMarmot copie alors toutes les données, sans effacer
  l'ancien stockage.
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
propres formulaires PDF, et ajoute le PDF reçu de l'ORP.

## Mises à jour

JobMarmot cherche une fois par jour si une nouvelle version est publiée sur GitHub. Cliquez
alors sur le bouton **Mettre à jour…**, en haut de la fenêtre. Fermez
d'abord le navigateur.

Une annonce enregistrée sans date de postulation n'apparaît pas sur le formulaire.
