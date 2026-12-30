# Installer JobMarmot

Cette page décrit l'installation sous Windows, étape par étape. Pour un Mac ou Linux, allez
[au bas de la page](#sur-un-mac).

Il vous faut:

- un ordinateur avec Windows 10 ou 11;
- le navigateur [Firefox](https://www.mozilla.org/fr/firefox/new/), pour enregistrer les annonces d'un
  clic (version 142 ou plus récente). L'application fonctionne aussi sans lui.

Vous n'avez besoin ni d'un compte, ni du mot de passe d'un administrateur.

## Étape 1: télécharger

[Télécharger JobMarmot pour Windows](https://github.com/lucmiaz/jobmarmot/releases/latest){.download .windows-x64-setup}

Le fichier arrive dans le dossier **Téléchargements** de votre ordinateur. Son nom finit par
`windows-x64-setup.exe`.

:::{admonition} Bon à savoir
:class: note

Si une page en anglais avec une liste de fichiers s'ouvre à la place, cliquez dans cette liste sur
le fichier dont le nom finit par `windows-x64-setup.exe`.

Certains ordinateurs récents ont un processeur Snapdragon (ARM). Prenez alors
[ce fichier](https://github.com/lucmiaz/jobmarmot/releases/latest){.windows-arm64-setup}. Si vous vous
trompez, l'installateur vous le dit et ne change rien.
:::

## Étape 2: ouvrir le fichier

Ouvrez le dossier **Téléchargements** et double-cliquez sur le fichier. Windows affiche souvent un
avertissement, parce que JobMarmot est encore peu connu et n'est pas encore signé. Voici comment
continuer:

![Dessin de l'avertissement de Windows. 1: cliquez sur « Informations complémentaires ». 2: cliquez sur « Exécuter quand même ».](images/warning.png)

L'image est un dessin; la fenêtre peut être un peu différente chez vous.

:::{admonition} Conseil
:class: tip

Si le navigateur retient déjà le fichier, ouvrez la liste des téléchargements, cliquez sur les trois
points à côté du fichier et choisissez **Conserver**.
:::

## Étape 3: installer

L'installateur demande d'abord la langue.

![Choix de la langue. 1: choisissez « Français ». 2: cliquez sur OK.](images/installer_language.png)

Il propose ensuite un dossier. Vous n'avez rien à changer.

![Choix du dossier. 1: ne changez rien. 2: cliquez sur « Installer ».](images/installer_folder.png)

À la fin, laissez les deux cases cochées et cliquez sur **Fermer**.

![Fin de l'installation. 1: « Ouvrir JobMarmot » reste cochée. 2: « Installer l'extension dans Firefox » reste cochée si vous utilisez Firefox. 3: cliquez sur « Fermer ».](images/installer_end.png)

## Étape 4: accepter l'extension dans Firefox

Firefox s'ouvre et demande s'il faut ajouter JobMarmot. Cliquez sur **Ajouter**, puis sur **OK**.

Le bouton de JobMarmot se trouve ensuite derrière la pièce de puzzle, en haut à droite de Firefox. Pour
l'avoir toujours sous les yeux, cliquez sur la pièce de puzzle, puis sur la roue dentée à côté de
JobMarmot, et choisissez **Épingler à la barre d'outils**.

## Étape 5: répondre aux questions

JobMarmot s'ouvre et pose ses questions sur huit pages. Si vous hésitez, gardez ce qui est proposé:
tout peut être changé plus tard dans le menu **Réglages**.

### Page 1: la langue

![1: votre langue. 2: « Suivant » enregistre la page et ouvre la suivante.](images/assistant_language.png)

### Page 2: les fichiers

![1: le fichier Excel de vos postulations. 2: le dossier des documents pour l'ORP. 3: le dossier de vos lettres de motivation. 4: vous pouvez tout laisser ainsi.](images/assistant_files.png)

### Page 3: vos données

![1: votre nom. 2: votre No AVS. 3: votre canton. 4: continuez.](images/assistant_person.png)

Ces données sont imprimées sur le formulaire. Elles ne quittent pas votre ordinateur.

### Page 4: où garder les données

![1: laissez « Dans une base de données ». 2: SQLite est déjà dans JobMarmot. 3: ne changez pas le fichier. 4: continuez.](images/assistant_storage.png)

Laissez **SQLite**. Il est déjà choisi et il n'y a rien à installer. Les autres possibilités sont
expliquées sous [Où sont mes données](storage.md).

### Page 5: ce que vous cherchez

![1: les métiers cherchés. 2: les titres à écarter. 3: les lieux. 4: le taux. 5: continuez.](images/assistant_search.png)

JobMarmot peut lire chaque jour des sites d'annonces et vous montrer celles qui contiennent un de vos
mots. Écrivez les métiers dans toutes les langues que vous lisez. Si vous n'en voulez pas, laissez le
premier champ vide.

### Page 6: les sites

![1: les sites lus chaque jour, quatre sont cochés. 2: continuez.](images/assistant_sites.png)

### Page 7: Job-Room

![1: le taux d'occupation à écrire. 2: votre taux préféré. 3: la mention quand l'annonce ne nomme personne. 4: les adresses manquantes. 5: continuez.](images/assistant_jobroom.png)

L'extension peut remplir pour vous le formulaire de job-room.ch. Le site demande si vous avez postulé à temps
plein ou à temps partiel, ce qui est déduit de l'annonce. Vous avez trois possibilités:

- **le taux le plus élevé** de l'annonce (proposé au départ): 80-100 % devient « A plein temps »;
- **votre taux préféré**: si vous écrivez 80, la même annonce devient « A temps partiel »;
- **ne pas remplir** ce champ, et répondre vous-même à chaque fois.

En outre, une case permet d'écrire « Pas de personne de contact indiquée » quand l'annonce ne nomme
personne. Sans elle, le champ reste vide.

Enfin, JobMarmot peut chercher les adresses d'employeurs qui manquent dans **Zefix** (l'index officiel des registres
du commerce), ou dans Zefix puis dans **OpenStreetMap**. Rien n'est cherché si vous ne le choisissez pas. Si vous
n'utilisez pas job-room.ch, continuez simplement.

### Page 8: le navigateur

![1: installe l'extension dans Firefox. 2: dit si le navigateur est relié. 3: termine.](images/assistant_browser.png)

L'installation est terminée. Lisez maintenant comment [utiliser JobMarmot](use.md).

## Sur un Mac

1. Téléchargez le fichier pour votre Mac:
   [avec une puce Apple](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-apple-silicon} (M1 et
   suivantes) ou [avec un processeur Intel](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-intel}.
   Le menu Pomme → **À propos de ce Mac** vous dit lequel vous avez.
2. Double-cliquez sur le fichier, puis glissez `JobMarmot` dans le dossier **Applications** *avant* de
   l'ouvrir.
3. Double-cliquez sur JobMarmot. Si macOS refuse de l'ouvrir, choisissez le menu Pomme → **Réglages
   Système** → **Confidentialité et sécurité**, descendez jusqu'à *Sécurité* et cliquez sur **Ouvrir quand
   même**.
4. Répondez aux questions comme à l'étape 5. À la page 8, cliquez sur **Installer dans Firefox**.

## Sous Linux

1. Téléchargez [l'archive](https://github.com/lucmiaz/jobmarmot/releases/latest){.linux-x64}, décompressez-la
   à un endroit définitif et ouvrez `JobMarmot`.
2. Répondez aux questions comme à l'étape 5.

Si Firefox est installé comme Snap ou Flatpak, il ne peut pas toujours parler avec l'application. Prenez
alors le Firefox de Mozilla ou le paquet de votre distribution.

## Edge

L'extension n'est pas encore dans le magasin d'Edge. En attendant, utilisez Firefox pour enregistrer les
annonces, ou ajoutez-les à la main dans l'application avec **Ajouter…**.

## Mettre à jour ou supprimer

- **Mettre à jour**: quand une nouvelle version existe, un bouton **Mettre à jour…** apparaît en haut de la
  fenêtre. Fermez Firefox et cliquez dessus.
- **Supprimer**: sous Windows, ouvrez *Paramètres → Applications*, cherchez JobMarmot et choisissez
  *Désinstaller*. Vos données sont gardées. Pour les supprimer aussi, voir
  [Où sont mes données](storage.md#tout-supprimer).
