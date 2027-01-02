# Menüs und Einstellungen

Die Menüleiste ist oben im Fenster, unter macOS oben am Bildschirm. Unter Windows und Linux öffnet Alt mit dem
unterstrichenen Buchstaben ein Menü.

![Die Menüs](images/menus.png)

## Datei

- **Neue Bewerbung…** (Ctrl+N): öffnet ein leeres Fenster für eine Bewerbung, die Sie selbst eintippen.
- **Excel öffnen** (Ctrl+O): öffnet die Excel-Datei Ihrer Bewerbungen. Gibt es sie noch nicht, bietet JobMarmot an, sie
  zu erstellen.
- **PDF-Ordner öffnen**: öffnet den Ordner mit den Dokumenten der Monate.
- **Ordner der Bewerbungsschreiben öffnen**: öffnet den Ordner Ihrer Schreiben.
- **Aktualisieren** (F5): liest die Excel-Datei neu, zum Beispiel nachdem Sie sie geändert und gespeichert haben.
- **Beenden**: schliesst JobMarmot. Bei nicht gespeicherten Änderungen fragt es zuerst, was damit geschehen soll.

## Importieren

Schliessen Sie die Excel-Datei, bevor Sie dieses Menü benutzen, denn JobMarmot schreibt hinein.

- **Mit der Erweiterung abgleichen**: bringt Excel und die Erweiterung auf denselben Stand, in beide Richtungen.
- **CSV importieren…**: liest die Datei, die die Erweiterung schreibt, oder den Export von ApplyTrack oder Job Tracker.
- **Aus den Bewerbungsschreiben ergänzen**: füllt leere Felder mit Kontakt, Adresse, Referenz und Datum aus Ihren
  Schreiben.
- **Von den Websites der Arbeitgeber ergänzen**: sucht den Link, die Referenznummer und die Adresse, die fehlen, zuerst
  in den gespeicherten Texten und dann auf der Seite des Arbeitgebers. LinkedIn, Indeed und Job-Room werden nicht
  gelesen: JobMarmot nennt Ihnen die Inserate, die Sie selbst öffnen müssen.
- **LinkedIn-Beschriebe holen**: liest die öffentliche Seite der LinkedIn-Inserate, die noch keinen Beschrieb haben. Ein
  geschlossenes Inserat bleibt vielleicht ohne.

## Stelleninserate

- **Gefundene Stellen…** (Ctrl+J): öffnet den Tab mit den Inseraten, die eines Ihrer Wörter enthalten. Beim ersten Mal
  fragt JobMarmot, was Sie suchen.
- **Jetzt suchen**: liest die Websites neu, ohne bis morgen zu warten.
- **Suchkriterien…**: die Wörter, die Orte und das Pensum.
- **Websites und RSS-Feeds…**: die Websites, die gelesen werden. Sie können auch eigene hinzufügen, ändern und
  entfernen.
- **Profil und Vergleich…**: vergleicht die Inserate mit Ihren Fähigkeiten, allein oder mit Hilfe einer KI.
- **Schreiben für die behaltenen Stellen…**: lässt eine KI Ihr Bewerbungsschreiben an jede behaltene Stelle anpassen.
- **Täglich suchen**: Ist es angekreuzt, werden die Websites beim ersten Start des Tages gelesen. Ohne Wörter wird
  nichts gelesen.

## Einstellungen

- **Name, AHV-Nr. und Kanton…**: was auf die Formulare gedruckt wird. Name und Nummer stehen in der Excel-Datei, die zum
  Ändern geschlossen sein muss.
- **Dateien und Ordner…**: die Excel-Datei, der Ordner der PDF und jener der Schreiben.
- **Datenspeicher…**: wo Ihre Daten bleiben, in einer Datenbank (SQLite, MariaDB oder PostgreSQL) oder in CSV-Dateien. Sie
  können jederzeit wechseln. JobMarmot kopiert dann alle Daten und löscht den alten Speicher nicht. Siehe
  [Wo sind meine Daten](storage.md).
- **Bewerbungsschreiben…**: Ihr Name und Ihre Adresse, was JobMarmot in ein Schreiben einfügt, die Dateien, die es
  erstellt, und die Vorlagen. Siehe [JobMarmot benutzen](use.md).
- **Ausfüllen von Job-Room…**: was die Erweiterung auf job-room.ch schreibt, wenn das Inserat es nicht klar sagt, das
  heisst das Pensum und die Kontaktperson, und ob fehlende Adressen in Zefix und OpenStreetMap gesucht werden. Siehe [JobMarmot benutzen](use.md).
- **Browser und Erweiterung…**: installiert die Erweiterung und verbindet den Browser.
- **Unterschrift…**: zeichnet Ihre Unterschrift oder nimmt sie aus einem Bild.
- **Sprache**: **Français**, **Deutsch**, **Italiano** oder **English**. Das Fenster wechselt sofort. Die Excel-Datei bleibt
  französisch, weil das Formular ihre Werte übernimmt.
- **Darstellung**: **Wie das System** folgt der hellen oder dunklen Einstellung des Computers; **Hell** und **Dunkel** legen
  eines davon fest. Unter Windows bleibt die Menüleiste hell.
- **Farben**: **Simple**, **Astro**, **Grand Budapest**, **Zissou** oder **Moonrise Kingdom**. Jede Palette
  hat eine helle und eine dunkle Fassung; welche gilt, bestimmt die **Darstellung**.
- **Bei jedem Start abgleichen**: Ist es angekreuzt, wird auch bei jedem Start und nach jedem Import oder jeder Änderung, auch im Browser,
  abgeglichen.
- **Täglich nach einer neuen Version suchen**: Ist es angekreuzt, fragt JobMarmot einmal am Tag bei GitHub nach.
- **Startassistent…**: stellt die Fragen des ersten Starts noch einmal, mit Ihren jetzigen Antworten.

## Hilfe

- **Anleitung…**: öffnet diese Anleitung in der Sprache von JobMarmot.
- **Nach einer neuen Version suchen…**: fragt GitHub nach der neuesten Version und bietet an, sie zu installieren.
- **Über JobMarmot**: zeigt die Version und die Lizenz.

Ein **Rechtsklick auf eine Zeile** der Tabelle bietet an, die Bewerbung zu bearbeiten, das Inserat zu öffnen oder den
Status zu ändern. **Bewerbungstexte…** zeigt Ihre Schreiben, und **Schreiben verfassen…** bereitet ein neues vor. **Zurück zu den behaltenen** ist für ein Inserat, auf das Sie sich doch noch nicht beworben haben. **Meine Formulare** fügt eigene PDF-Formulare und das PDF des RAV hinzu, ändert oder entfernt sie.
