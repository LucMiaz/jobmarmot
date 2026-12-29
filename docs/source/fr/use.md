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

1. Dans l'application, choisissez le mois et cliquez sur **Préparer Job-Room**.
2. Dans Firefox, connectez-vous à [job-room.ch](https://www.job-room.ch), ouvrez le mois et cliquez sur
   *Saisir*.
3. Cliquez sur le bouton de JobMarmot, puis sur une postulation.
4. Vérifiez le formulaire et enregistrez-le vous-même sur le site. Passez ensuite à la suivante.

![L'onglet Job-Room. 1: l'onglet. 2: le mois préparé. 3: déjà rempli. 4: cliquez pour remplir le formulaire.](images/jobroom.png)

L'extension n'envoie jamais rien à votre place.

## Hors de Suisse

Choisissez **Hors de Suisse** comme canton. JobMarmot fait alors une liste simple. Si votre office a son
propre formulaire PDF, ajoutez-le avec **Mes formulaires → Ajouter un formulaire PDF…**.

## L'Excel

JobMarmot tient aussi vos postulations dans un fichier Excel, que vous pouvez modifier. Fermez-le avant
de travailler dans JobMarmot, car Windows bloque un fichier ouvert. Les changements passent d'un côté
à l'autre à la prochaine ouverture, ou avec **Importer → Synchroniser avec l'extension**.
