# Installare JobMarmot

Questa pagina descrive l'installazione su Windows, passo per passo. Per un Mac o Linux andate
[in fondo alla pagina](#su-un-mac).

Vi serve:

- un computer con Windows 10 o 11;
- il browser [Firefox](https://www.mozilla.org/it/firefox/new/) (versione 142 o più recente), per salvare gli annunci
  con un clic. L'applicazione funziona anche senza.

Non vi servono né un account né la password di un amministratore.

## Passo 1: scaricare

[Scaricare JobMarmot per Windows](https://github.com/lucmiaz/jobmarmot/releases/latest){.download .windows-x64-setup}

Il file arriva nella cartella **Download** del vostro computer. Il suo nome finisce con `windows-x64-setup.exe`.

:::{admonition} Buono a sapersi
:class: note

Se invece si apre una pagina in inglese con un elenco di file, fate clic in questo elenco sul file il cui nome finisce
con `windows-x64-setup.exe`.

Alcuni computer recenti hanno un processore Snapdragon (ARM). In questo caso prendete
[questo file](https://github.com/lucmiaz/jobmarmot/releases/latest){.windows-arm64-setup}. Se vi sbagliate, il programma
di installazione ve lo dice e non cambia nulla.
:::

## Passo 2: aprire il file

Aprite la cartella **Download** e fate doppio clic sul file. Windows mostra spesso un avviso, perché JobMarmot è ancora
poco conosciuto e non è ancora firmato. Ecco come continuare:

![Disegno dell'avviso di Windows. 1: fate clic su «Ulteriori informazioni». 2: fate clic su «Esegui comunque».](images/warning.png)

L'immagine è un disegno; la finestra può essere un po' diversa sul vostro computer.

:::{admonition} Consiglio
:class: tip

Se già il browser trattiene il file, aprite l'elenco dei download, fate clic sui tre puntini accanto al file e scegliete
la voce per conservarlo.
:::

## Passo 3: installare

Il programma di installazione chiede prima la lingua.

![Scelta della lingua. 1: scegliete «Italiano». 2: fate clic su OK.](images/installer_language.png)

Poi propone una cartella. Non dovete cambiare nulla.

![Scelta della cartella. 1: non cambiate nulla. 2: fate clic su «Installa».](images/installer_folder.png)

Alla fine lasciate la spunta nelle due caselle e fate clic su **Chiudi**.

![Fine dell'installazione. 1: lasciate la spunta a «Apri JobMarmot». 2: lasciate la spunta a «Installa l'estensione in Firefox» se usate Firefox. 3: fate clic su «Chiudi».](images/installer_end.png)

## Passo 4: accettare l'estensione in Firefox

Firefox si apre e chiede se aggiungere JobMarmot. Fate clic su **Aggiungi**, poi su **OK**.

Il pulsante di JobMarmot si trova poi dietro il pezzo di puzzle, in alto a destra in Firefox. Per averlo sempre davanti
agli occhi, fate clic sul pezzo di puzzle, poi sulla ruota dentata accanto a JobMarmot, e scegliete la voce che lo fissa
alla **barra degli strumenti**.

## Passo 5: rispondere alle domande

JobMarmot si apre e pone le sue domande su otto pagine. Se avete dubbi, tenete ciò che è proposto: tutto si può cambiare
più tardi nel menu **Impostazioni**.

### Pagina 1: la lingua

![1: la vostra lingua. 2: «Avanti» salva la pagina e apre la successiva.](images/assistant_language.png)

### Pagina 2: i file

![1: il file Excel delle vostre candidature. 2: la cartella dei documenti per l'URC. 3: la cartella delle vostre lettere. 4: potete lasciare tutto così.](images/assistant_files.png)

### Pagina 3: i vostri dati

![1: il vostro nome. 2: il vostro n. AVS. 3: il vostro cantone. 4: continuate.](images/assistant_person.png)

Questi dati sono stampati sul modulo. Non lasciano il vostro computer.

### Pagina 4: dove tenere i dati

![1: lasciate «In una banca dati». 2: SQLite è già in JobMarmot. 3: non cambiate il file. 4: continuate.](images/assistant_storage.png)

Lasciate **SQLite**. È già scelto e non c'è nulla da installare. Le altre possibilità sono spiegate in
[Dove sono i miei dati](storage.md).

### Pagina 5: che cosa cercate

![1: i mestieri cercati. 2: i titoli da scartare. 3: i luoghi. 4: il grado di occupazione. 5: continuate.](images/assistant_search.png)

JobMarmot può leggere ogni giorno dei siti di annunci e mostrarvi quelli che contengono una delle vostre parole. Scrivete
i mestieri in tutte le lingue che leggete. Se non volete annunci, lasciate vuoto il primo campo.

### Pagina 6: i siti

![1: i siti letti ogni giorno, quattro sono scelti. 2: continuate.](images/assistant_sites.png)

### Pagina 7: Job-Room

![1: il grado di occupazione da scrivere. 2: il vostro grado preferito. 3: la dicitura quando l'annuncio non nomina nessuno. 4: gli indirizzi mancanti. 5: continuate.](images/assistant_jobroom.png)

L'estensione può compilare per voi il modulo di job-room.ch. Il sito chiede se vi siete candidati a tempo pieno o a tempo
parziale, e la risposta è dedotta dall'annuncio. Avete tre possibilità:

- **il grado più alto** dell'annuncio (proposto all'inizio): 80-100 % diventa «A tempo pieno»;
- **il vostro grado preferito**: se scrivete 80, lo stesso annuncio diventa «A tempo parziale»;
- **non compilare** questo campo e rispondere ogni volta voi stessi.

Inoltre, una casella permette di scrivere «Nessuna persona di contatto indicata» quando l'annuncio non nomina nessuno. Senza
di essa, il campo resta vuoto.

Infine, JobMarmot può cercare gli indirizzi mancanti dei datori di lavoro in **Zefix** (l'indice ufficiale dei registri di
commercio), oppure in Zefix e poi in **OpenStreetMap**. Senza la vostra scelta non è cercato nulla. Se non usate job-room.ch,
continuate semplicemente.

### Pagina 8: il browser

![1: installa l'estensione in Firefox. 2: dice se il browser è collegato. 3: termina.](images/assistant_browser.png)

L'installazione è finita. Leggete ora come [usare JobMarmot](use.md).

## Su un Mac

1. Scaricate il file per il vostro Mac: [con chip Apple](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-apple-silicon}
   (M1 e successivi) o [con processore Intel](https://github.com/lucmiaz/jobmarmot/releases/latest){.macos-intel}. Il menu
   Apple → **Informazioni su questo Mac** vi dice quale avete.
2. Fate doppio clic sul file, poi trascinate `JobMarmot` nella cartella **Applicazioni** *prima* di aprirlo.
3. Fate doppio clic su JobMarmot. Se macOS rifiuta di aprirlo, scegliete il menu Apple → **Impostazioni di Sistema** →
   **Privacy e sicurezza**, scendete e fate clic su **Apri comunque**.
4. Rispondete alle domande come nel passo 5. A pagina 8 fate clic su **Installa in Firefox**.

## Su Linux

1. Scaricate [l'archivio](https://github.com/lucmiaz/jobmarmot/releases/latest){.linux-x64}, estraetelo in un posto
   definitivo e aprite `JobMarmot`.
2. Rispondete alle domande come nel passo 5.

Se Firefox è installato come Snap o Flatpak, non può sempre comunicare con l'applicazione. In questo caso prendete il
Firefox di Mozilla o il pacchetto della vostra distribuzione.

## Edge

L'estensione non è ancora nel negozio di Edge. Nel frattempo usate Firefox per salvare gli annunci, o aggiungeteli a mano
nell'applicazione con **Aggiungi…**.

## Aggiornare o rimuovere

- **Aggiornare**: quando c'è una nuova versione, in alto nella finestra appare il pulsante **Aggiorna…**. Chiudete Firefox
  e fate clic.
- **Rimuovere**: su Windows aprite *Impostazioni → App*, cercate JobMarmot e scegliete *Disinstalla*. I vostri dati sono
  conservati. Per eliminare anche quelli, vedete [Dove sono i miei dati](storage.md#eliminare-tutto).
