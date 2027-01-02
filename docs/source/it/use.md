# Usare JobMarmot

## Salvare un annuncio

1. Aprite l'annuncio in Firefox.
2. Fate clic sul pulsante di JobMarmot, o premete Alt+Maiusc+J.
3. Controllate ciò che l'estensione ha letto nella pagina. Un riquadro arancione segnala ciò di cui non è sicura: fate
   clic su una proposta o scrivete il valore giusto.
4. Se vi siete già candidati, fate clic su **Oggi** accanto a *Candidatura del*.
5. Fate clic su **Salva**.

![L'estensione su un annuncio. 1: le vostre candidature. 2: le impostazioni. 3: ripreso dall'annuncio. 4: riquadro arancione, da verificare. 5: «Oggi» quando vi candidate. 6: «Salva».](images/popup.png)

Potete fare clic altrove in ogni momento. Ciò che avete scritto è conservato e ritorna quando riaprite l'estensione sullo
stesso annuncio.

Un annuncio senza data di candidatura non va sul modulo. Aspetta nell'applicazione, tra gli annunci conservati.

## Annotare una risposta

Quando ricevete un invito o un rifiuto, annotatelo in uno di questi posti:

- **Nell'applicazione**: fate clic sulla riga, poi su **Colloquio**, **Negativo** o **Assunzione** sopra la tabella. Un doppio
  clic sulla riga apre tutti i dati, con le date e le vostre note.
- **Nell'estensione**: aprite **Le mie candidature**, fate clic sulla candidatura e aggiungete la data.

![L'elenco nell'estensione. 1: aggiungere una candidatura a mano. 2: vedere un solo stato. 3: aprire una candidatura.](images/applications.png)

## Aggiungere una candidatura a mano

Per una lettera inviata per posta, una visita o una telefonata, fate clic nell'applicazione su **Aggiungi…** (o Ctrl+N).
Per salvare basta la ditta o il posto.

![La finestra di una candidatura](images/editor.png)

## Scrivere una lettera di motivazione

JobMarmot prepara la lettera per un annuncio. Compila gli indirizzi, il riferimento e l'oggetto, e voi scrivete il testo.

Una volta sola, aprite **Impostazioni → Lettere di motivazione…** e indicate il vostro nome e il vostro indirizzo. Scegliete anche che
cosa inserire di solito e quali file creare.

1. Nella scheda **Annunci trovati**, scegliete un annuncio nell'elenco **Conservati** o **In preparazione**, poi fate clic su
   **Scrivi la lettera…**. Per una candidatura già annotata, questo pulsante è sotto la tabella.
2. Fate clic su **Riprendi una lettera precedente…** per partire da un testo che avete già scritto. Le parole del vecchio annuncio, per
   esempio il nome del datore di lavoro, sono a colori: sostituitele.
3. Controllate i dati a sinistra. Togliete il segno di spunta a ciò che non deve comparire in questa lettera.
4. Fate clic su **Crea i file** e rileggete il risultato prima di inviarlo.

![La finestra della lettera](images/letter.png)

I file vanno nella vostra cartella delle lettere. Il testo resta con l'annuncio, anche se chiudete la finestra prima di aver finito.

**Il PDF** è fatto da Microsoft Word (su Windows), da LibreOffice o da LaTeX. Uno di loro deve quindi essere installato.

**Il vostro modello:** JobMarmot contiene un modello Word e un modello LaTeX. Nelle impostazioni, **Modifica…** ne apre una copia, che
potete cambiare come volete. **Aggiungi…** prende uno dei vostri file. Scriveteci dei campi tra doppie graffe, per esempio
`{{recipient}}` per l'indirizzo e `{{body}}` per il testo. **Campi dei modelli…** ne mostra l'elenco.

## Conservare il testo delle vostre lettere

JobMarmot conserva una copia del testo inviato con ogni candidatura. Resta anche se modificate il file per un altro
annuncio, o se lo eliminate.

1. Fate clic sulla candidatura, poi su **Testi del dossier…** sotto la tabella.
2. Fate clic su **Aggiungi un file…** e scegliete la vostra lettera (Word, PDF o LaTeX), oppure su **Nuovo testo** per
   incollare un'e-mail o le risposte date in un modulo.
3. Rileggete il testo e correggetelo se serve. Tutto è salvato quando chiudete la finestra.

È conservato solo il testo principale, senza indirizzi né firma. Le lettere della vostra cartella che JobMarmot ha collegato a
una candidatura sono lette automaticamente.

## Il bordo rosso o verde

Il colore intorno a una finestra dice se tutto è salvato:

- **rosso**: qualcosa non è ancora salvato;
- **verde**: tutto è salvato, potete chiudere.

Una piccola stella gira mentre JobMarmot lavora.

## Alla fine del mese: il PDF per l'URC

1. Chiudete il file Excel, se è aperto.
2. Aprite JobMarmot e scegliete il mese.
3. Controllate le righe della tabella.
4. Fate clic su **Crea il PDF**.
5. Fate clic su **Apri la cartella**, rileggete il PDF e inviatelo al vostro URC, al più tardi il 5 del mese seguente.

![La finestra principale, con i pulsanti spiegati.](images/window.png)

Le caselle sopra il pulsante cambiano il documento:

| Casella | Effetto |
| --- | --- |
| **Allega le descrizioni dei posti** | Aggiunge alla fine i testi degli annunci |
| **con i testi del dossier** | Aggiunge anche le vostre lettere e le vostre e-mail, ma non il CV |
| **Inserisci il n. AVS** | Stampa il vostro numero |
| **Firma** | Aggiunge la vostra firma. Disegnatela prima in **Impostazioni → Firma…** |
| **Lascia modificabile** | Lascia dei campi che potete ancora cambiare |

:::{admonition} Consiglio
:class: tip

Il vostro URC vi invia ogni mese un modulo con il vostro nome e un codice a barre? Fate clic su **I miei moduli → Aggiungi
il PDF ricevuto dall'URC…** e scegliete questo file. JobMarmot compila allora questo documento. Aggiungete quello di ogni
mese, perché il codice a barre cambia.
:::

Il modulo italiano non è fornito con JobMarmot. Il programma vi chiede una volta di scaricare il file ufficiale e vi mostra
dove.

## Alla fine del mese: su job-room.ch

Se dichiarate le vostre ricerche in rete, l'estensione compila per voi il modulo del sito.

1. Nell'applicazione scegliete il mese e fate clic su **Verificare per Job-Room…**. L'elenco mostra ciò che manca a ogni
   candidatura. Sceglietene una e fate clic su **Completare…**.
2. Fate clic su **Prepara Job-Room**.
3. In Firefox accedete a [job-room.ch](https://www.job-room.ch), aprite il mese e il modulo di una nuova candidatura.
4. Fate clic sul pulsante di JobMarmot, poi su una candidatura.
5. Verificate il modulo e salvatelo voi stessi sul sito. Passate poi alla successiva.

![La scheda Job-Room. 1: la scheda. 2: il mese preparato. 3: fate clic per compilare il modulo. 4: già compilato.](images/jobroom.png)

L'estensione non invia mai nulla al posto vostro. Conserva il mese scelto, e le candidature già compilate passano alla fine
dell'elenco.

Il grado di occupazione è dedotto dall'annuncio. **Impostazioni → Compilazione di Job-Room…** permette di preferire un altro
grado o di lasciare vuoto il campo, e di scrivere «Nessuna persona di contatto indicata» quando l'annuncio non nomina nessuno.
Se un luogo ha più NPA (p. es. Zurigo) e il vostro non è noto, sceglietelo voi stessi nell'elenco del sito.

### Gli annunci visti su LinkedIn o Indeed

Job-Room riceve di preferenza il link del datore di lavoro. Su LinkedIn, l'estensione prende quello del pulsante per
candidarsi, se l'annuncio ne ha uno. Per un annuncio già salvato, apritelo e andate sul sito del datore di lavoro, poi fate
clic sul pulsante di JobMarmot. Propone **È lo stesso: completarlo**, e aggiunge il link, il numero di riferimento e
l'indirizzo alla vostra candidatura. Verificateli e salvate.

Quando salvate un nuovo annuncio di LinkedIn, Indeed o di un sito simile, JobMarmot legge la pagina del datore di lavoro, se
l'annuncio vi conduce e se il sito lo permette. Ne riprende il riferimento, l'indirizzo e la persona di contatto mancanti. In
fondo alla finestra è indicato ciò che è stato aggiunto: verificatelo prima di salvare. Potete disattivare questa lettura nelle
impostazioni dell'estensione (⚙).

### Due voci per lo stesso annuncio

Se avete salvato lo stesso annuncio su due siti, l'estensione ve lo chiede dopo il salvataggio e nella scheda
**Le mie candidature**:

- **Unirle** mantiene una sola voce, con i due link e i dati di entrambe. La seconda riga scompare
  anche dal file Excel alla prossima sincronizzazione.
- **Sono due posti diversi** le lascia entrambe, e la domanda non ritorna.

Due candidature con date diverse non sono mai proposte, poiché ognuna conta per l'URC.

## Fuori dalla Svizzera

Scegliete **Fuori dalla Svizzera** come cantone. JobMarmot crea allora un elenco semplice. Se il vostro ufficio ha un proprio
modulo PDF, aggiungetelo con **I miei moduli → Aggiungi un modulo PDF…**.

## Il file Excel

JobMarmot tiene le vostre candidature anche in un file Excel, che potete modificare. Chiudetelo prima di lavorare in
JobMarmot, perché Windows blocca un file aperto. Le modifiche passano da una parte all'altra alla prossima apertura, o con
**Importa → Sincronizza con l'estensione**. I titoli e i valori del file sono in francese.
