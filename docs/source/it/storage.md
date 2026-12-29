# Dove sono i miei dati

I vostri dati sono sul vostro computer. Non dovete regolare nulla: JobMarmot li tiene in un file **SQLite**.

## Che cosa scegliere

| Scelta | Per chi | Da installare |
| --- | --- | --- |
| **SQLite** (già scelto) | Quasi tutti | Nulla |
| **File CSV** | Volete aprire i dati con un foglio di calcolo, senza banca dati | Nulla |
| **MariaDB o PostgreSQL** | Avete già un server, o usate più computer | Un server |

Nel dubbio tenete SQLite. Potrete cambiare più tardi senza perdere nulla.

## SQLite

SQLite è una banca dati in un solo file. Fa parte di JobMarmot: non servono altri programmi, né un account, né una password.

![La pagina dell'archivio. 1: lasciate «In una banca dati». 2: SQLite è già in JobMarmot. 3: non cambiate il file.](images/assistant_storage.png)

Se è attiva un'altra scelta e volete SQLite:

1. Aprite **Impostazioni → Archivio dei dati…**.
2. Scegliete **In una banca dati**, poi **SQLite (file locale)** come tipo.
3. Lasciate la spunta a **Copiare i dati attuali nel nuovo archivio**.
4. Fate clic su **Salva**.

Non mettete questo file in una cartella sincronizzata da OneDrive, kDrive o Dropbox. Potrebbe essere copiato scritto a metà.

## Senza banca dati: i file CSV

1. Aprite **Impostazioni → Archivio dei dati…**.
2. Scegliete **In file CSV**. JobMarmot propone un posto; **Sfoglia…** ne sceglie un altro.
3. Fate clic su **Salva**.

JobMarmot crea più file nello stesso posto. Chiudeteli in Excel prima di usare JobMarmot.

Il file Excel delle vostre candidature esiste in ogni caso, anche con SQLite. Per *leggere* soltanto le vostre candidature in
Excel non vi serve quindi il CSV.

## Un server MariaDB o PostgreSQL

Questa scelta richiede conoscenze di informatica. Create prima una banca dati e un account, come descritto (in inglese) in
[Database servers](../storage.md#database-servers). Compilate poi la pagina:

![La pagina dell'archivio con un server, i campi spiegati.](images/server.png)

Fate clic su **Prova il collegamento**, poi su **Salva**. JobMarmot crea da solo le tabelle.

## Fare una copia di sicurezza

1. Chiudete JobMarmot e Firefox.
2. Aprite Esplora file, fate clic nella barra dell'indirizzo, scrivete `%APPDATA%` e premete Invio.
3. Copiate la cartella **JobMarmot** su una chiavetta USB o un disco esterno.
4. Copiate anche la cartella **JobMarmot** che è nei vostri *Documenti*: contiene il file Excel e i PDF.

Su un Mac la prima cartella è `~/Library/Application Support/JobMarmot`; su Linux `~/.config/JobMarmot`.

## Cambiare computer

1. Fate una copia di sicurezza sul vecchio computer.
2. Sul nuovo rimettete le due cartelle negli stessi posti.
3. [Installate JobMarmot](install.md).
4. Controllate i posti in **Impostazioni → File e cartelle…** e **Impostazioni → Archivio dei dati…**. Se il vostro nome utente
   è cambiato, scegliete di nuovo i file con **Sfoglia…**.

## Eliminare tutto

Se disinstallate JobMarmot, i vostri dati restano. Per eliminare anche quelli, cancellate le due cartelle indicate in
[Fare una copia di sicurezza](#fare-una-copia-di-sicurezza), poi togliete l'estensione da Firefox.
