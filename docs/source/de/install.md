# JobMarmot installieren

Diese Seite beschreibt die Installation unter Windows, Schritt für Schritt. Für einen Mac oder Linux gehen
Sie [an das Ende der Seite](#auf-einem-mac).

Sie brauchen:

- einen Computer mit Windows 10 oder 11;
- den Browser [Firefox](https://www.mozilla.org/de/firefox/new/) (Version 142 oder neuer), um Inserate mit
  einem Klick zu speichern. Die Anwendung funktioniert auch ohne ihn.

Sie brauchen weder ein Konto noch das Passwort eines Administrators.

## Schritt 1: herunterladen

[JobMarmot für Windows herunterladen](https://github.com/lucmiaz/jobmarmot/releases/latest){.download .windows-x64-setup}

Die Datei landet im Ordner **Downloads** Ihres Computers. Ihr Name endet auf `windows-x64-setup.exe`.

:::{admonition} Gut zu wissen
:class: note

Öffnet sich stattdessen eine englische Seite mit einer Liste von Dateien, klicken Sie in dieser Liste auf die
Datei, deren Name auf `windows-x64-setup.exe` endet.

Einige neuere Computer haben einen Snapdragon-Prozessor (ARM). Nehmen Sie dann
[diese Datei](https://github.com/lucmiaz/jobmarmot/releases/latest){.windows-arm64-setup}. Haben Sie die falsche
gewählt, sagt es Ihnen das Installationsprogramm und ändert nichts.
:::

## Schritt 2: die Datei öffnen

Öffnen Sie den Ordner **Downloads** und doppelklicken Sie auf die Datei. Windows zeigt oft eine Warnung, weil
JobMarmot noch wenig bekannt und noch nicht signiert ist. So geht es weiter:

![Zeichnung der Warnung von Windows. 1: auf «Weitere Informationen» klicken. 2: auf «Trotzdem ausführen» klicken.](images/warning.png)

Das Bild ist eine Zeichnung. Bei Ihnen kann das Fenster etwas anders aussehen.

:::{admonition} Tipp
:class: tip

Hält schon der Browser die Datei zurück, öffnen Sie die Liste der Downloads, klicken Sie auf die drei Punkte
neben der Datei und wählen Sie **Beibehalten**.
:::

## Schritt 3: installieren

Zuerst fragt das Installationsprogramm nach der Sprache.

![Wahl der Sprache. 1: «Deutsch» wählen. 2: auf OK klicken.](images/installer_language.png)

Dann schlägt es einen Ordner vor. Sie müssen nichts ändern.

![Wahl des Ordners. 1: nichts ändern. 2: auf «Installieren» klicken.](images/installer_folder.png)

Lassen Sie am Schluss beide Kästchen angekreuzt und klicken Sie auf **Fertigstellen**.

![Ende der Installation. 1: «JobMarmot öffnen» bleibt angekreuzt. 2: «Die Erweiterung in Firefox installieren» bleibt angekreuzt, wenn Sie Firefox benutzen. 3: auf «Fertigstellen» klicken.](images/installer_end.png)

## Schritt 4: die Erweiterung in Firefox annehmen

Firefox öffnet sich und fragt, ob JobMarmot hinzugefügt werden soll. Klicken Sie auf **Hinzufügen** und dann
auf **OK**.

Danach finden Sie JobMarmot hinter dem Puzzleteil oben rechts in Firefox. Damit die Schaltfläche immer sichtbar
ist, klicken Sie auf das Puzzleteil, dann auf das Zahnrad neben JobMarmot, und wählen Sie den Eintrag, der sie an
die **Symbolleiste** anheftet.

## Schritt 5: die Fragen beantworten

JobMarmot öffnet sich und stellt seine Fragen auf acht Seiten. Wenn Sie unsicher sind, behalten Sie den
Vorschlag: Alles lässt sich später im Menü **Einstellungen** ändern.

### Seite 1: die Sprache

![1: Ihre Sprache. 2: «Weiter» speichert die Seite und öffnet die nächste.](images/assistant_language.png)

### Seite 2: die Dateien

![1: die Excel-Datei Ihrer Bewerbungen. 2: der Ordner der Dokumente für das RAV. 3: der Ordner Ihrer Bewerbungsschreiben. 4: Sie können alles so lassen.](images/assistant_files.png)

### Seite 3: Ihre Angaben

![1: Ihr Name. 2: Ihre AHV-Nr. 3: Ihr Kanton. 4: weiter.](images/assistant_person.png)

Diese Angaben werden auf das Formular gedruckt. Sie verlassen Ihren Computer nicht.

### Seite 4: wo die Daten bleiben

![1: «In einer Datenbank» lassen. 2: SQLite ist in JobMarmot enthalten. 3: die Datei nicht ändern. 4: weiter.](images/assistant_storage.png)

Lassen Sie **SQLite**. Es ist schon gewählt, und Sie müssen nichts installieren. Die anderen Möglichkeiten stehen
unter [Wo sind meine Daten](storage.md).

### Seite 5: was Sie suchen

![1: die gesuchten Berufe. 2: Titel, die ausgeschlossen werden. 3: die Orte. 4: das Pensum. 5: weiter.](images/assistant_search.png)

JobMarmot kann täglich Stellenportale lesen und Ihnen die Inserate mit einem Ihrer Wörter zeigen. Schreiben Sie
die Berufe in allen Sprachen, die Sie lesen. Möchten Sie das nicht, lassen Sie das erste Feld leer.

### Seite 6: die Websites

![1: die täglich gelesenen Websites, vier sind angekreuzt. 2: weiter.](images/assistant_sites.png)

### Seite 7: Job-Room

![1: das Pensum, das eingetragen wird. 2: Ihr bevorzugtes Pensum. 3: der Vermerk, wenn das Inserat niemanden nennt. 4: fehlende Adressen. 5: weiter.](images/assistant_jobroom.png)

Die Erweiterung kann das Formular von job-room.ch für Sie ausfüllen. Die Website fragt, ob Sie sich für eine Vollzeit- oder
eine Teilzeitstelle beworben haben. Die Antwort wird aus dem Inserat abgeleitet. Sie haben drei Möglichkeiten:

- **das höchste Pensum** des Inserats (so eingestellt): 80-100 % wird zu «Vollzeit»;
- **Ihr bevorzugtes Pensum**: Wenn Sie 80 eingeben, wird dasselbe Inserat zu «Teilzeit»;
- das Feld **nicht ausfüllen** und jedes Mal selbst antworten.

Ausserdem kann «Keine Kontaktperson angegeben» eingetragen werden, wenn das Inserat niemanden nennt. Ohne dieses Häkchen
bleibt das Feld leer.

Schliesslich kann JobMarmot fehlende Adressen von Arbeitgebern in **Zefix** suchen (dem amtlichen Index der
Handelsregister), oder in Zefix und danach in **OpenStreetMap**. Ohne Ihre Wahl wird nichts gesucht. Wenn Sie job-room.ch
nicht benutzen, gehen Sie einfach weiter.

### Seite 8: der Browser

![1: installiert die Erweiterung in Firefox. 2: sagt, ob der Browser verbunden ist. 3: beendet.](images/assistant_browser.png)

Die Installation ist fertig. Lesen Sie nun, wie Sie [JobMarmot benutzen](use.md).

## Auf einem Mac

1. Laden Sie die Datei für Ihren Mac herunter:
   [mit Apple-Chip](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-apple-silicon} (M1 und neuer) oder
   [mit Intel-Prozessor](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-intel}. Das Apple-Menü → **Über
   diesen Mac** sagt Ihnen, welchen Sie haben.
2. Doppelklicken Sie auf die Datei und ziehen Sie `JobMarmot` in den Ordner **Programme**, *bevor* Sie es öffnen.
3. Doppelklicken Sie auf JobMarmot. Weigert sich macOS, wählen Sie das Apple-Menü → **Systemeinstellungen** →
   **Datenschutz und Sicherheit**, gehen Sie nach unten und klicken Sie auf **Dennoch öffnen**.
4. Beantworten Sie die Fragen wie in Schritt 5. Klicken Sie auf Seite 8 auf **In Firefox installieren**.

## Unter Linux

1. Laden Sie [das Archiv](https://github.com/lucmiaz/jobmarmot/releases/latest){.linux-x64} herunter, entpacken Sie es
   an einem endgültigen Ort und öffnen Sie `JobMarmot`.
2. Beantworten Sie die Fragen wie in Schritt 5.

Ist Firefox als Snap oder Flatpak installiert, kann es nicht immer mit der Anwendung sprechen. Nehmen Sie dann
Firefox von Mozilla oder das Paket Ihrer Distribution.

## Edge

Die Erweiterung ist noch nicht im Store von Edge. Benutzen Sie bis dahin Firefox, um Inserate zu speichern, oder
fügen Sie sie in der Anwendung mit **Hinzufügen…** von Hand hinzu.

## Aktualisieren oder entfernen

- **Aktualisieren**: Gibt es eine neue Version, erscheint oben im Fenster die Schaltfläche **Aktualisieren…**.
  Schliessen Sie Firefox und klicken Sie darauf.
- **Entfernen**: Öffnen Sie unter Windows *Einstellungen → Apps*, suchen Sie JobMarmot und wählen Sie
  *Deinstallieren*. Ihre Daten bleiben erhalten. Um auch sie zu löschen, siehe
  [Wo sind meine Daten](storage.md#alles-löschen).
