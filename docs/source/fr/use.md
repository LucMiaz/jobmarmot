# Utiliser JobMarmot

## Enregistrer une annonce

1. Ouvrez l'annonce dans Firefox.
2. Cliquez sur le bouton de JobMarmot, ou appuyez sur Alt+Maj+J.
3. Contrôlez ce que l'extension a lu dans la page. Un cadre orange signale ce dont elle n'est pas sûre:
   cliquez sur une proposition ou écrivez la bonne valeur.
4. Si vous avez déjà postulé, cliquez sur **Aujourd'hui** à côté de *Postulé le*.
5. Cliquez sur **Enregistrer**.

![L'extension sur une annonce. 1: vos postulations. 2: les réglages. 3: rempli depuis l'annonce. 4: cadre orange, à vérifier. 5: « Aujourd'hui » quand vous postulez. 6: « Enregistrer ».](images/popup.png)

Vous pouvez cliquer ailleurs à tout moment. Ce que vous avez écrit est gardé et revient quand vous
rouvrez l'extension sur la même annonce.

Une annonce sans date de postulation ne va pas sur le formulaire. Elle attend dans l'application, parmi
les annonces gardées.

## Noter une réponse

Quand vous recevez une invitation ou un refus, notez-le à l'un de ces endroits:

- **Dans l'application**: cliquez sur la ligne, puis sur **Entretien**, **Négatif** ou **Engagement** au-dessus du
  tableau. Un double-clic sur la ligne ouvre toutes les données, avec les dates et vos notes.
- **Dans l'extension**: ouvrez **Mes postulations**, cliquez sur la postulation et ajoutez la date.

![La liste dans l'extension. 1: ajouter une postulation à la main. 2: ne voir qu'un statut. 3: ouvrir une postulation.](images/applications.png)

## Ajouter une postulation à la main

Pour une lettre envoyée par la poste, une visite ou un téléphone, cliquez dans l'application sur
**Ajouter…** (ou Ctrl+N). L'employeur ou le poste suffit pour enregistrer.

![La fenêtre d'une postulation](images/editor.png)

## Écrire une lettre de motivation

JobMarmot prépare la lettre d'une annonce. Il remplit les adresses, la référence et l'objet, et vous écrivez le texte.

Une seule fois, ouvrez **Réglages → Lettres de motivation…** et indiquez votre nom et votre adresse. Cochez aussi ce que vous voulez
insérer d'habitude et les fichiers à créer.

1. Dans l'onglet **Annonces trouvées**, choisissez une annonce dans la liste **Gardées** ou **En préparation**, puis cliquez sur
   **Écrire la lettre…**. Pour une postulation déjà notée, ce bouton est sous le tableau.
2. Cliquez sur **Reprendre une lettre précédente…** pour partir d'un texte que vous avez déjà écrit. Les mots de l'ancienne annonce,
   par exemple le nom de l'employeur, sont en couleur: remplacez-les.
3. Vérifiez les données à gauche. Décochez ce qui ne doit pas figurer dans cette lettre.
4. Cliquez sur **Créer les fichiers** et relisez le résultat avant de l'envoyer.

![La fenêtre de la lettre](images/letter.png)

Les fichiers vont dans votre dossier des lettres. Le texte est gardé avec l'annonce, aussi si vous fermez la fenêtre avant d'avoir fini.

**Le PDF** est fait par Microsoft Word (sous Windows), par LibreOffice ou par LaTeX. Il faut donc que l'un d'eux soit installé.

**Votre propre modèle:** JobMarmot contient un modèle Word et un modèle LaTeX. Dans les réglages, **Modifier…** en ouvre une copie, que
vous pouvez changer comme vous voulez. **Ajouter…** prend un de vos fichiers. Écrivez-y des champs entre doubles accolades, par exemple
`{{recipient}}` pour l'adresse et `{{body}}` pour le texte. **Champs des modèles…** en montre la liste.

## Garder le texte de vos lettres

JobMarmot garde une copie du texte envoyé avec chaque postulation. Elle reste même si vous modifiez le
fichier pour une autre annonce, ou si vous l'effacez.

1. Cliquez sur la postulation, puis sur **Textes du dossier…** sous le tableau.
2. Cliquez sur **Ajouter un fichier…** et choisissez votre lettre (Word, PDF ou LaTeX), ou sur **Nouveau texte**
   pour coller un e-mail ou les réponses données dans un formulaire.
3. Relisez le texte et corrigez-le au besoin. Tout est enregistré quand vous fermez la fenêtre.

Seul le texte principal est gardé, sans les adresses ni la signature. Les lettres de votre dossier de lettres que JobMarmot
a reliées à une postulation sont lues automatiquement.

## Le contour rouge ou vert

La couleur autour d'une fenêtre dit si tout est enregistré:

- **rouge**: quelque chose n'est pas encore enregistré;
- **vert**: tout est enregistré, vous pouvez fermer.

Une petite étoile tourne pendant que JobMarmot travaille.

## À la fin du mois: le PDF pour l'ORP

1. Fermez le fichier Excel s'il est ouvert.
2. Ouvrez JobMarmot et choisissez le mois.
3. Contrôlez les lignes du tableau.
4. Cliquez sur **Générer le PDF**.
5. Cliquez sur **Ouvrir le dossier**, relisez le PDF et envoyez-le à votre ORP, au plus tard le 5 du mois
   suivant.

![La fenêtre principale, avec les boutons expliqués.](images/window.png)

Les cases au-dessus du bouton changent le document:

| Case | Effet |
| --- | --- |
| **Joindre les descriptions des postes** | Ajoute le texte des annonces à la fin |
| **avec les textes du dossier** | Ajoute aussi vos lettres et vos e-mails, mais pas le CV |
| **Insérer le No AVS** | Imprime votre numéro |
| **Signer** | Ajoute votre signature. Dessinez-la d'abord sous **Réglages → Signature…** |
| **Garder modifiable** | Laisse des champs que vous pouvez encore changer |

:::{admonition} Conseil
:class: tip

Votre ORP vous envoie chaque mois un formulaire avec votre nom et un code-barres? Cliquez sur **Mes
formulaires → Ajouter le PDF reçu de l'ORP…** et choisissez ce fichier. JobMarmot remplit alors ce
document. Ajoutez celui de chaque mois, car le code-barres change.
:::

Le formulaire allemand et l'italien ne sont pas livrés avec JobMarmot. Il vous demande une fois de
télécharger le fichier officiel et vous montre où.

## À la fin du mois: sur job-room.ch

Si vous déclarez vos recherches en ligne, l'extension remplit le formulaire du site pour vous.

1. Dans l'application, choisissez le mois et cliquez sur **Vérifier pour Job-Room…**. La liste montre ce qui
   manque à chaque postulation. Choisissez-en une et cliquez sur **Compléter…**.
2. Cliquez sur **Préparer Job-Room**.
3. Dans Firefox, connectez-vous à [job-room.ch](https://www.job-room.ch), ouvrez le mois et cliquez sur
   *Saisir*.
4. Cliquez sur le bouton de JobMarmot, puis sur une postulation.
5. Vérifiez le formulaire et enregistrez-le vous-même sur le site. Passez ensuite à la suivante.

![L'onglet Job-Room. 1: l'onglet. 2: le mois préparé. 3: cliquez pour remplir le formulaire. 4: déjà rempli.](images/jobroom.png)

L'extension n'envoie jamais rien à votre place. Elle garde le mois choisi, et les postulations déjà remplies
passent à la fin de la liste.

Le taux d'occupation est déduit de l'annonce. **Réglages → Remplissage de Job-Room…** permet de préférer un autre
taux ou de laisser le champ vide, et d'écrire « Pas de personne de contact indiquée » quand l'annonce ne nomme
personne. Lorsqu'un lieu a plusieurs NPA (p. ex. Zurich) et que le vôtre est inconnu, choisissez-le vous-même dans
la liste du site.

### Les annonces vues sur LinkedIn ou Indeed

Job-Room reçoit de préférence le lien de l'employeur. Sur LinkedIn, l'extension prend celui du bouton pour
postuler, si l'annonce en donne un. Pour une annonce déjà enregistrée, ouvrez-la et allez sur le site de
l'employeur, puis cliquez sur le bouton de JobMarmot. Il propose **C'est la même: la compléter**, et
ajoute le lien, le numéro de référence et l'adresse à votre postulation. Vérifiez-les et enregistrez.

Lorsque vous enregistrez une nouvelle annonce de LinkedIn, d'Indeed ou d'un site semblable, JobMarmot lit la page de l'employeur si
l'annonce y mène et si le site l'autorise. Il en reprend la référence, l'adresse et la personne de contact qui manquent. Le
bas de la fenêtre dit ce qui a été ajouté: vérifiez-le avant d'enregistrer. Vous pouvez désactiver cette lecture dans les
réglages de l'extension (⚙).

### Deux entrées pour la même annonce

Si vous avez enregistré la même annonce sur deux sites, l'extension vous le demande après l'enregistrement et dans l'onglet
**Mes postulations**:

- **Les fusionner** garde une seule entrée, avec les deux liens et les données de chacune. La seconde ligne
  disparaît aussi de l'Excel à la prochaine synchronisation.
- **Ce sont deux postes différents** laisse les deux, et la question ne revient plus.

Deux postulations avec des dates différentes ne sont jamais proposées, car elles comptent chacune pour l'ORP.

## Hors de Suisse

Choisissez **Hors de Suisse** comme canton. JobMarmot fait alors une liste simple. Si votre office a son
propre formulaire PDF, ajoutez-le avec **Mes formulaires → Ajouter un formulaire PDF…**.

## L'Excel

JobMarmot tient aussi vos postulations dans un fichier Excel, que vous pouvez modifier. Fermez-le avant
de travailler dans JobMarmot, car Windows bloque un fichier ouvert. Les changements passent d'un côté
à l'autre à la prochaine ouverture, ou avec **Importer → Synchroniser avec l'extension**.
