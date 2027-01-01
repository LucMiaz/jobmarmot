# Trouver des annonces

JobMarmot lit une fois par jour plusieurs sites d'annonces et montre celles qui contiennent un de vos
mots, dans l'onglet **Annonces trouvées**.

![Les annonces trouvées, avec les boutons expliqués.](images/posts.png)

## Choisir les mots et les lieux

Ouvrez **Annonces → Critères de recherche…**.

- **Mots cherchés**: un seul suffit pour qu'une annonce soit montrée. Écrivez-les dans toutes les langues que
  vous lisez, séparés par des virgules.
- Un mot doit être exact. Une étoile remplace la fin: `Biblioth*` trouve « Bibliothèque » et
  « Bibliothekar ».
- **Titres à écarter**: par exemple `stage, Praktikum`.
- **Lieux**: des cantons (`BE, JU`), des villes, des régions ou des pays. `FR` est Fribourg; pour la France,
  écrivez `France`.
- **Taux**: le pourcentage qui vous convient.

## Choisir les sites

Ouvrez **Annonces → Sites et flux RSS…** et cliquez dans la première colonne pour cocher un site. D'autres
sites sont proposés par domaine: environnement, recherche, hautes écoles, informatique, pharma. **Ajouter…**
accepte aussi la page des offres d'un employeur.

Job-Room, LinkedIn et Indeed ne veulent pas être lus par un programme. Cherchez-y vous-même et enregistrez
les annonces avec l'extension.

## Trier

- **Garder** met l'annonce de côté, même si le site la supprime ensuite.
- **Préparer** la met dans la liste **En préparation**, quand vous commencez le dossier. C'est l'étape entre **Gardées** et
  **J'ai postulé…**.
- **Écarter** la cache.
- **Toutes** montre aussi les annonces gardées et écartées. La colonne **Décision** dit ce que vous avez choisi. En cas
  d'erreur, cliquez sur l'annonce, puis sur un autre bouton.
- **J'ai postulé…** ouvre une postulation déjà remplie. Vérifiez et enregistrez.

Pour trier un tableau, cliquez sur le titre d'une colonne, par exemple **IA**, **Poste** ou **Lieu**. Un deuxième clic
inverse l'ordre, et un troisième rétablit l'ordre habituel.

## Avec l'aide d'une IA

Cette partie est facultative. Vous pouvez demander à une IA (par exemple Euria ou Mistral):

- de faire un **profil** à partir de votre CV, pour que les annonces qui vous conviennent soient en haut:
  **Annonces → Profil et comparaison…**;
- d'adapter votre **lettre de motivation** aux annonces gardées: **Annonces → Lettres pour les annonces
  gardées…**.

![La fenêtre du profil](images/profile.png)

1. Choisissez votre IA et cliquez sur **Ouvrir** suivi de son nom.
2. Sur la page de l'IA, cliquez sur le bouton de JobMarmot. Il écrit les instructions.
3. Ajoutez vous-même les fichiers nommés, par exemple votre CV, et envoyez.
4. Copiez la réponse et cliquez dans JobMarmot sur **Coller le profil** ou **Coller la réponse**.

Pour les lettres, l'IA donne aussi un fichier `texts.json`. Cliquez sur **Reprendre les textes…** dans la fenêtre des
lettres et choisissez-le. JobMarmot garde alors chaque texte avec son annonce, sous **Textes…** dans la liste
**En préparation**. Si l'IA travaille sur votre ordinateur, il lit ce fichier automatiquement.

**Claude sur votre ordinateur:** choisissez **Claude Desktop** comme IA. JobMarmot ouvre l'application avec le texte et le dossier des
fichiers. Acceptez le dossier, relisez et envoyez; la réponse arrive d'elle-même dans JobMarmot. Pour un **projet** de Claude,
choisissez d'abord **Claude Desktop**, puis collez l'adresse du projet sous **Autre adresse**. Il faut alors coller le
texte et ajouter les fichiers vous-même. Si rien ne s'ouvre, **Préparer les fichiers** montre ce qu'il faut donner à l'IA.

L'IA peut aussi lire les annonces dans votre base de données, avec un compte à elle:
[marche à suivre](../storage.md#ai-access) (en anglais).

JobMarmot n'envoie rien lui-même. Le fournisseur de l'IA voit cependant les documents que vous lui donnez.
Relisez toujours une lettre avant de l'envoyer.
