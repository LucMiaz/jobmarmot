# Questions et réponses

## Installation

### Windows dit que le programme est dangereux. Que faire?

Windows affiche ce message pour tout programme qu'il connaît peu. JobMarmot n'est pas encore signé. Si vous
l'avez téléchargé depuis le lien de [la page d'installation](install.md), cliquez sur *Informations
complémentaires*, puis sur *Exécuter quand même*.

### « Cet installateur est destiné à un autre type de processeur »

Vous avez pris le fichier pour ARM. Téléchargez l'autre depuis [la page d'installation](install.md).

### Faut-il installer une base de données?

Non. SQLite fait partie de JobMarmot et il est déjà choisi. Voir [Où sont mes données](storage.md).

### Je me suis trompé dans les questions du début

Choisissez **Réglages → Assistant de démarrage…**. Les questions reviennent avec vos réponses actuelles.

## L'extension

### Je ne trouve pas le bouton de JobMarmot dans Firefox

Cliquez sur la pièce de puzzle en haut à droite. Si JobMarmot n'y est pas, ouvrez l'application, puis
**Réglages → Navigateur et extension…**, et cliquez sur **Installer dans Firefox**. Le raccourci Alt+Maj+J
ouvre aussi l'extension.

### « L'application n'est pas reliée »

1. Ouvrez l'application une fois. Elle se relie elle-même au navigateur.
2. Si le message reste, ouvrez **Réglages → Navigateur et extension…** et cliquez sur **Relier le navigateur**.
3. Fermez Firefox et rouvrez-le.

Vos annonces ne sont pas perdues. Elles attendent dans le navigateur et passent dans l'application dès
qu'elle est reliée.

### L'extension ne remplit pas tout

Certains sites écrivent leurs annonces de façon inhabituelle. Sélectionnez un texte dans la page *avant* de
cliquer sur le bouton: l'extension le propose pour les champs incertains.

### J'ai fermé la fenêtre sans enregistrer

Rouvrez l'extension sur la même annonce. Ce que vous aviez écrit est encore là.

## L'application

### « Fermez l'Excel »

Le fichier Excel est ouvert. Enregistrez-le dans Excel, fermez-le et recommencez.

### Une postulation manque sur le PDF

Contrôlez sa date. Une annonce sans date de postulation, ou avec une date d'un autre mois, n'est pas sur le
formulaire.

### Je ne vois aucune annonce trouvée

- Contrôlez que vous avez donné au moins un mot: **Annonces → Critères de recherche…**.
- Essayez un mot plus court avec une étoile, par exemple `Biblioth*`.
- Élargissez les lieux ou le taux.
- Regardez la ligne au bas de l'onglet: elle dit combien d'annonces ont été lues.

### Comment ajouter ma signature?

**Réglages → Signature…**. Signez avec la souris ou le doigt, ou choisissez une photo de votre signature sur
papier blanc. Cochez ensuite **Signer** dans la fenêtre principale.

## Réglages

### Comment changer la langue?

**Réglages → Langue**. L'extension suit la langue de Firefox.

### Comment changer les couleurs?

**Réglages → Apparence** choisit clair, sombre, ou comme l'ordinateur. **Réglages → Couleurs** choisit la palette.
Chaque palette a une version claire et une version sombre. Avec **Comme le système**, JobMarmot passe de l'une à
l'autre en même temps que l'ordinateur.

L'extension a ses propres couleurs. Cliquez sur ⚙ dans l'extension:

![Les réglages de l'extension. 1: laissez ce choix. 2: vert, tout est relié. 3: vérifie le lien. 4: les couleurs. 5: clair, sombre ou comme l'ordinateur.](images/options.png)

### Comment changer mon canton, mon nom ou mon No AVS?

**Réglages → Nom, No AVS et canton…**. Fermez l'Excel d'abord.

### Où sont mes données, et comment les sauvegarder?

Voir [Où sont mes données](storage.md#faire-une-copie-de-sauvegarde).

## Vie privée

### Qui voit mes postulations?

Personne d'autre que vous. JobMarmot n'a ni compte ni serveur, et son auteur ne reçoit rien. Il se connecte à
Internet seulement pour chercher une nouvelle version, lire les sites d'annonces que vous avez cochés, et lire
les annonces LinkedIn quand vous le demandez. Les détails sont (en anglais) dans la
[Privacy policy](../privacy.md).

### Est-ce gratuit?

Oui. JobMarmot est un logiciel libre.

### Où demander de l'aide?

Écrivez votre question, aussi en français, [sur GitHub](https://github.com/lucmiaz/jobmarmot/issues). Il faut un
compte GitHub, qui est gratuit. La page est publique: n'y mettez ni votre No AVS, ni vos documents.
