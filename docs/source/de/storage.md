# Wo sind meine Daten

Ihre Daten sind auf Ihrem Computer. Sie müssen nichts einstellen: JobMarmot bewahrt sie in einer **SQLite**-Datei
auf.

## Was wählen

| Wahl | Für wen | Zu installieren |
| --- | --- | --- |
| **SQLite** (schon gewählt) | Fast alle | Nichts |
| **CSV-Dateien** | Sie möchten die Daten ohne Datenbank in einer Tabellenkalkulation öffnen | Nichts |
| **MariaDB oder PostgreSQL** | Sie haben schon einen Server oder benutzen mehrere Computer | Ein Server |

Im Zweifel behalten Sie SQLite. Sie können später wechseln, ohne etwas zu verlieren.

## SQLite

SQLite ist eine Datenbank in einer einzigen Datei. Es gehört zu JobMarmot: Sie brauchen kein weiteres Programm, kein
Konto und kein Passwort.

![Die Seite des Speichers. 1: «In einer Datenbank» lassen. 2: SQLite ist in JobMarmot enthalten. 3: die Datei nicht ändern.](images/assistant_storage.png)

Ist etwas anderes gewählt und Sie möchten SQLite:

1. Öffnen Sie **Einstellungen → Datenspeicher…**.
2. Wählen Sie **In einer Datenbank** und als Typ **SQLite (lokale Datei)**.
3. Lassen Sie **Die jetzigen Daten in den neuen Speicher kopieren** angekreuzt.
4. Klicken Sie auf **Speichern**.

Legen Sie diese Datei nicht in einen Ordner, den OneDrive, kDrive oder Dropbox abgleicht. Sie könnte halb geschrieben
kopiert werden.

## Ohne Datenbank: CSV-Dateien

1. Öffnen Sie **Einstellungen → Datenspeicher…**.
2. Wählen Sie **In CSV-Dateien**. JobMarmot schlägt einen Ort vor; **Durchsuchen…** wählt einen anderen.
3. Klicken Sie auf **Speichern**.

JobMarmot erstellt mehrere Dateien am selben Ort. Schliessen Sie sie in Excel, bevor Sie JobMarmot benutzen.

Die Excel-Datei Ihrer Bewerbungen gibt es immer, auch mit SQLite. Um Ihre Bewerbungen in Excel nur zu *lesen*, brauchen
Sie also kein CSV.

## Ein Server mit MariaDB oder PostgreSQL

Diese Wahl setzt Informatikkenntnisse voraus. Erstellen Sie zuerst eine Datenbank und ein Konto, wie (auf Englisch)
unter [Database servers](../storage.md#database-servers) beschrieben. Füllen Sie dann die Seite aus:

![Die Seite des Speichers mit einem Server, die Felder erklärt.](images/server.png)

Klicken Sie auf **Verbindung testen** und dann auf **Speichern**. JobMarmot erstellt die Tabellen selbst.

## Eine Sicherungskopie machen

1. Schliessen Sie JobMarmot und Firefox.
2. Öffnen Sie den Explorer, klicken Sie in die Adressleiste, schreiben Sie `%APPDATA%` und drücken Sie die
   Eingabetaste.
3. Kopieren Sie den Ordner **JobMarmot** auf einen USB-Stick oder eine externe Festplatte.
4. Kopieren Sie auch den Ordner **JobMarmot** in Ihren *Dokumenten*: Er enthält die Excel-Datei und die PDF.

Auf einem Mac ist der erste Ordner `~/Library/Application Support/JobMarmot`, unter Linux `~/.config/JobMarmot`.

## Den Computer wechseln

1. Machen Sie auf dem alten Computer eine Sicherungskopie.
2. Legen Sie die beiden Ordner auf dem neuen an dieselben Orte.
3. [Installieren Sie JobMarmot](install.md).
4. Prüfen Sie die Orte unter **Einstellungen → Dateien und Ordner…** und **Einstellungen → Datenspeicher…**. Hat sich
   Ihr Benutzername geändert, wählen Sie die Dateien mit **Durchsuchen…** neu.

## Alles löschen

Wenn Sie JobMarmot deinstallieren, bleiben Ihre Daten erhalten. Um auch sie zu löschen, entfernen Sie die beiden unter
[Eine Sicherungskopie machen](#eine-sicherungskopie-machen) genannten Ordner und danach die Erweiterung in Firefox.
