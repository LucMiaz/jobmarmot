# Texts for the store of Edge

Logo: `logo.png` (300 × 300). Category: Productivity.

## Français

JobMarmot enregistre vos postulations en un clic. Ouvrez une annonce, cliquez sur le bouton: le titre, l'employeur, le lieu, le contact, la référence et la description sont déjà remplis. Ce dont l'extension n'est pas sûre est marqué, et vous corrigez avant d'enregistrer.

Vous notez ensuite l'entretien, la réponse ou l'engagement, et vous retrouvez toutes vos postulations dans une seule liste.

Avec l'application gratuite JobMarmot (à télécharger séparément, pour Windows, macOS et Linux), vos postulations vont dans un fichier Excel, et le formulaire suisse « Preuves des recherches personnelles effectuées en vue de trouver un emploi » (716.007) se remplit tout seul à la fin du mois. L'extension peut aussi remplir le formulaire de job-room.ch; vous vérifiez et enregistrez vous-même.

Sans l'application, l'extension écrit un fichier CSV dans votre dossier de téléchargement.

L'extension lit une page seulement quand vous cliquez sur son bouton. Elle ne contacte aucun serveur, sans compte ni publicité. Le code est libre: https://github.com/lucmiaz/jobmarmot

Mots-clés: postulation, emploi, chômage, ORP, candidature, Job-Room, suivi

## English

JobMarmot records your job applications in one click. Open a job post and click the button: the title, employer, place, contact, reference and description are already filled in. Whatever the extension is not sure of is marked, and you correct it before saving.

Later you add the interview, the answer or the contract, and find all your applications in one list.

With the free JobMarmot application (a separate download for Windows, macOS and Linux), your applications go to an Excel file, and the Swiss unemployment form 716.007 fills itself at the end of the month. The extension can also fill the form of job-room.ch; you check and save it yourself.

Without the application, the extension writes a CSV file to your download folder.

It can also insert the instructions of JobMarmot into the chat of the AI you choose; you add your files and send the message yourself.

The extension reads a page only when you click its button. It contacts no server and has neither account nor advertising. The code is open: https://github.com/lucmiaz/jobmarmot

Search terms: job application, job search, job tracker, unemployment, RAV, Switzerland

## Notes for certification

The extension can be tested without the desktop application:

1. In the settings, which open after the installation, choose "In a CSV file, without the application".
2. Open any job post, for example on linkedin.com/jobs, and click the button of the extension.
3. Correct the marked fields and click "Save". The file jobmarmot/postulations.csv appears in the download folder.

The permission nativeMessaging is only used to exchange the posts, and the text for an AI chat, with the desktop application, whose source code is in the same repository.
