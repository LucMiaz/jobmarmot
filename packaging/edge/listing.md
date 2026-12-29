# Texts for the store of Edge

The store asks for a description and a logo in each language of the extension. The name and the short
description come from `extension/_locales`.

Logo: `logo.png` (300 × 300), for all languages. Screenshots: `screenshots/<language>-….png`
(1280 × 800). Category: Productivity.

## Français

JobMarmot enregistre vos postulations en un clic. Ouvrez une annonce, cliquez sur le bouton: le titre, l'employeur, le lieu, le contact, la référence et la description sont déjà remplis. Ce dont l'extension n'est pas sûre est marqué, et vous corrigez avant d'enregistrer.

Vous notez ensuite l'entretien, la réponse ou l'engagement, et vous retrouvez toutes vos postulations dans une seule liste.

Avec l'application gratuite JobMarmot (à télécharger séparément, pour Windows, macOS et Linux), vos postulations vont dans un fichier Excel, et le formulaire suisse « Preuves des recherches personnelles effectuées en vue de trouver un emploi » (716.007) se remplit tout seul à la fin du mois. L'extension peut aussi remplir le formulaire de job-room.ch; vous vérifiez et enregistrez vous-même.

Sans l'application, l'extension écrit un fichier CSV dans votre dossier de téléchargement.

Elle peut aussi insérer les instructions de JobMarmot dans le chat de l'IA de votre choix; vous ajoutez vos fichiers et envoyez le message vous-même.

L'extension lit une page seulement quand vous cliquez sur son bouton. Elle ne contacte aucun serveur, sans compte ni publicité. Le code est libre: https://github.com/lucmiaz/jobmarmot

Mots-clés: postulation, emploi, chômage, ORP, candidature, Job-Room, suivi

## Deutsch

JobMarmot speichert Ihre Bewerbungen mit einem Klick. Öffnen Sie ein Inserat und klicken Sie auf die Schaltfläche: Titel, Arbeitgeber, Ort, Kontakt, Referenz und Beschreibung sind schon ausgefüllt. Wo die Erweiterung unsicher ist, steht eine Markierung, und Sie korrigieren vor dem Speichern.

Später tragen Sie das Gespräch, die Antwort oder die Anstellung ein und finden alle Ihre Bewerbungen in einer einzigen Liste.

Mit der kostenlosen Anwendung JobMarmot (separat herunterzuladen, für Windows, macOS und Linux) kommen Ihre Bewerbungen in eine Excel-Datei, und das Schweizer Formular «Nachweis der persönlichen Arbeitsbemühungen» (716.007) füllt sich am Monatsende von selbst aus. Die Erweiterung kann auch das Formular von job-room.ch ausfüllen; Sie prüfen und speichern es selbst.

Ohne die Anwendung schreibt die Erweiterung eine CSV-Datei in Ihren Download-Ordner.

Sie kann auch die Anweisungen von JobMarmot in den Chat der KI Ihrer Wahl einfügen; Ihre Dateien fügen Sie selbst hinzu, und Sie senden die Nachricht selbst.

Die Erweiterung liest eine Seite nur, wenn Sie auf ihre Schaltfläche klicken. Sie kontaktiert keinen Server und hat weder Konto noch Werbung. Der Code ist frei: https://github.com/lucmiaz/jobmarmot

Suchbegriffe: Bewerbung, Stellensuche, Arbeitslosigkeit, RAV, Bewerbungen verwalten, Job-Room, Schweiz

## Italiano

JobMarmot salva le vostre candidature con un clic. Aprite un annuncio e fate clic sul pulsante: titolo, datore di lavoro, luogo, contatto, riferimento e descrizione sono già compilati. Ciò di cui l'estensione non è sicura è segnalato, e voi correggete prima di salvare.

In seguito aggiungete il colloquio, la risposta o l'assunzione, e ritrovate tutte le vostre candidature in un solo elenco.

Con l'applicazione gratuita JobMarmot (da scaricare a parte, per Windows, macOS e Linux), le vostre candidature vanno in un file Excel, e il modulo svizzero 716.007 sulle ricerche personali di lavoro si compila da solo alla fine del mese. L'estensione può anche compilare il modulo di job-room.ch; voi verificate e salvate.

Senza l'applicazione, l'estensione scrive un file CSV nella vostra cartella dei download.

Può anche inserire le istruzioni di JobMarmot nella chat dell'IA che scegliete; aggiungete voi i vostri file e inviate voi il messaggio.

L'estensione legge una pagina solo quando fate clic sul suo pulsante. Non contatta alcun server e non ha né account né pubblicità. Il codice è libero: https://github.com/lucmiaz/jobmarmot

Parole chiave: candidatura, ricerca di lavoro, disoccupazione, URC, annunci di lavoro, Job-Room, Svizzera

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
