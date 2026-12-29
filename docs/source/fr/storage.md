# Où sont mes données

Vos données sont sur votre ordinateur. Vous n'avez rien à régler: JobMarmot les garde dans un fichier
**SQLite**.

## Que choisir

| Choix | Pour qui | À installer |
| --- | --- | --- |
| **SQLite** (déjà choisi) | Presque tout le monde | Rien |
| **Fichiers CSV** | Vous voulez ouvrir les données avec un tableur, sans base de données | Rien |
| **MariaDB ou PostgreSQL** | Vous avez déjà un serveur, ou vous utilisez plusieurs ordinateurs | Un serveur |

En cas de doute, gardez SQLite. Vous pourrez changer plus tard sans rien perdre.

## SQLite

SQLite est une base de données dans un seul fichier. Il fait partie de JobMarmot: il n'y a ni programme à
installer, ni compte, ni mot de passe.

![La page du stockage. 1: laissez « Dans une base de données ». 2: SQLite est déjà dans JobMarmot. 3: ne changez pas le fichier.](images/assistant_storage.png)

Si un autre choix est actif et que vous voulez SQLite:

1. Ouvrez **Réglages → Stockage des données…**.
2. Choisissez **Dans une base de données**, puis **SQLite (fichier local)** comme type.
3. Laissez **Copier les données actuelles dans le nouveau stockage** cochée.
4. Cliquez sur **Enregistrer**.

Ne mettez pas ce fichier dans un dossier synchronisé par OneDrive, kDrive ou Dropbox. Il pourrait être copié
à moitié écrit.

## Sans base de données: les fichiers CSV

1. Ouvrez **Réglages → Stockage des données…**.
2. Choisissez **Dans des fichiers CSV**. JobMarmot propose un endroit; **Parcourir…** en choisit un autre.
3. Cliquez sur **Enregistrer**.

JobMarmot crée plusieurs fichiers au même endroit. Fermez-les dans Excel avant d'utiliser JobMarmot.

Le fichier Excel de vos postulations existe dans tous les cas, aussi avec SQLite. Pour seulement *lire* vos
postulations dans Excel, vous n'avez donc pas besoin de CSV.

## Un serveur MariaDB ou PostgreSQL

Ce choix demande des connaissances en informatique. Créez d'abord une base et un compte, comme décrit (en
anglais) sous [Database servers](../storage.md#database-servers). Remplissez ensuite la page:

![La page du stockage avec un serveur, les champs expliqués.](images/server.png)

Cliquez sur **Tester la connexion**, puis sur **Enregistrer**. JobMarmot crée lui-même les tables.

## Faire une copie de sauvegarde

1. Fermez JobMarmot et Firefox.
2. Ouvrez l'Explorateur de fichiers, cliquez dans la barre d'adresse, écrivez `%APPDATA%` et appuyez sur
   Entrée.
3. Copiez le dossier **JobMarmot** sur une clé USB ou un disque externe.
4. Copiez aussi le dossier **JobMarmot** qui est dans vos *Documents*: il contient l'Excel et les PDF.

Sur un Mac, le premier dossier est `~/Library/Application Support/JobMarmot`; sous Linux,
`~/.config/JobMarmot`.

## Changer d'ordinateur

1. Faites une copie de sauvegarde sur l'ancien ordinateur.
2. Sur le nouveau, remettez les deux dossiers aux mêmes endroits.
3. [Installez JobMarmot](install.md).
4. Contrôlez les endroits sous **Réglages → Fichiers et dossiers…** et **Réglages → Stockage des données…**. Si
   votre nom d'utilisateur a changé, choisissez de nouveau les fichiers avec **Parcourir…**.

## Tout supprimer

Désinstaller JobMarmot garde vos données. Pour les supprimer aussi, effacez les deux dossiers nommés sous
[Faire une copie de sauvegarde](#faire-une-copie-de-sauvegarde), puis enlevez l'extension dans Firefox.
