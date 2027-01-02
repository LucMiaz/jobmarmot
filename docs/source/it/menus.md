# Menu e impostazioni

La barra dei menu è in alto nella finestra, e in alto sullo schermo su macOS. Su Windows e Linux, Alt e la lettera sottolineata
aprono un menu.

![I menu](images/menus.png)

## File

- **Nuova candidatura…** (Ctrl+N): apre una finestra vuota per una candidatura che scrivete voi stessi.
- **Apri il file Excel** (Ctrl+O): apre il file Excel delle vostre candidature. Se non esiste ancora, JobMarmot propone di
  crearlo.
- **Apri la cartella dei PDF**: apre la cartella in cui arrivano i documenti del mese.
- **Apri la cartella delle lettere**: apre la cartella delle vostre lettere.
- **Aggiorna** (F5): rilegge il file Excel, per esempio dopo averlo modificato e salvato.
- **Esci**: chiude JobMarmot, chiedendo prima che cosa fare delle modifiche non salvate.

## Importa

Chiudete il file Excel prima di usare questo menu, perché JobMarmot ci scrive.

- **Sincronizza con l'estensione**: porta Excel e l'estensione allo stesso stato, nei due sensi.
- **Importa un CSV…**: legge il file scritto dall'estensione, o l'esportazione di ApplyTrack o Job Tracker.
- **Completa dalle lettere**: riempie le caselle vuote con il contatto, l'indirizzo, il riferimento e la data trovati nelle
  vostre lettere.
- **Completare dai siti dei datori di lavoro**: cerca il link, il numero di riferimento e l'indirizzo che mancano, prima nei
  testi salvati e poi sulla pagina del datore di lavoro. LinkedIn, Indeed e Job-Room non sono letti: JobMarmot vi dà
  l'elenco degli annunci da aprire voi stessi.
- **Recupera le descrizioni LinkedIn**: legge la pagina pubblica degli annunci LinkedIn ancora senza descrizione. Un annuncio
  chiuso può restarne senza.

## Annunci

- **Annunci trovati…** (Ctrl+J): apre la scheda degli annunci che contengono una delle vostre parole. La prima volta JobMarmot
  chiede che cosa cercate.
- **Cerca ora**: rilegge i siti senza aspettare domani.
- **Criteri di ricerca…**: le parole, i luoghi e il grado di occupazione.
- **Siti e feed RSS…**: i siti che sono letti. Potete anche aggiungere, modificare ed eliminare i vostri.
- **Profilo e confronto…**: confronta gli annunci con le vostre qualifiche, da solo o con l'aiuto di un'IA.
- **Lettere per gli annunci conservati…**: fa adattare la vostra lettera da un'IA a ogni annuncio conservato.
- **Cerca ogni giorno**: con la spunta, legge i siti alla prima apertura della giornata. Senza parole non è letto nulla.

## Impostazioni

- **Nome, N. AVS e cantone…**: ciò che è stampato sui moduli. Il nome e il numero sono nel file Excel, che deve essere chiuso per
  cambiarli.
- **File e cartelle…**: il file Excel, la cartella dei PDF e quella delle lettere.
- **Archivio dei dati…**: dove sono tenuti i vostri dati, in una banca dati (SQLite, MariaDB o PostgreSQL) o in file CSV. Potete
  cambiare in ogni momento. JobMarmot copia allora tutti i dati, senza cancellare il vecchio archivio. Vedete
  [Dove sono i miei dati](storage.md).
- **Lettere di motivazione…**: il vostro nome e il vostro indirizzo, ciò che JobMarmot inserisce in una lettera, i file da
  creare e i modelli. Vedete [Usare JobMarmot](use.md).
- **Compilazione di Job-Room…**: ciò che l'estensione scrive su job-room.ch quando l'annuncio non lo dice chiaramente, cioè
  il grado di occupazione e la persona di contatto, e se cercare gli indirizzi mancanti in Zefix e OpenStreetMap. Vedete [Usare JobMarmot](use.md).
- **Browser ed estensione…**: installa l'estensione e collega il browser.
- **Firma…**: disegna la vostra firma o la prende da un'immagine.
- **Lingua**: **Français**, **Deutsch**, **Italiano** o **English**. La finestra cambia subito. Il file Excel resta in francese, perché
  il modulo ne riprende i valori.
- **Aspetto**: **Come il sistema** segue l'impostazione chiara o scura del computer; **Chiaro** e **Scuro** ne impongono una. Su
  Windows la barra dei menu resta chiara.
- **Colori**: **Simple**, **Astro**, **Grand Budapest**, **Zissou** o **Moonrise Kingdom**. Ogni tavolozza ha una
  versione chiara e una scura; quale si usa lo decide l'**Aspetto**.
- **Sincronizza a ogni apertura**: con la spunta, sincronizza anche a ogni apertura e dopo ogni importazione o modifica, anche nel browser.
- **Cerca ogni giorno un aggiornamento**: con la spunta, chiede una volta al giorno a GitHub se c'è una nuova versione.
- **Assistente iniziale…**: pone di nuovo le domande del primo avvio, con le vostre risposte attuali.

## Aiuto

- **Guida…**: apre questa guida nella lingua di JobMarmot.
- **Cerca un aggiornamento…**: chiede a GitHub l'ultima versione e propone di installarla.
- **Informazioni su JobMarmot**: mostra la versione e la licenza.

Un **clic destro su una riga** della tabella propone di modificare la candidatura, aprire l'annuncio o cambiare lo stato. **Testi del dossier…** mostra le vostre lettere e **Scrivi la lettera…** ne prepara una nuova. **Rimetti tra i conservati** serve per un annuncio a cui non vi siete ancora candidati. **I miei
moduli** aggiunge, modifica o elimina i vostri moduli PDF, e aggiunge il PDF ricevuto dall'URC.
