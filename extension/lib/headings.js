/** Written by packaging/build_shared.py from the files of the application. */

/** Patterns for a folded heading, by kind of section; the first that fits counts. */
export const KINDS = {
  "offer": "\\b(what we offer|we offer|employment conditions|working conditions|our offer|benefits?|perks|salary|wir (ihnen |dir )?bieten|bieten wir|angebot|das bieten|lohn|gehalt|vorteile|arbeitsbedingungen|nous (vous )?(offrons|proposons)|offrons|avantages|salaire|remuneration|conditions (de travail|d.engagement|d.emploi)|notre offre|perspectives|offriamo|la nostra offerta|vantaggi|stipendio|condizioni)\\b",
  "profile": "\\b(about you|who you are|you (bring|have|are|offer)|you.ll bring|selection criteria|your (profile|background|skills)|a propos de vous|vous (etes|avez|apportez|possedez|disposez)|votre bagage|uber (dich|sie)|(sie|du) (bring\\w*|hast|haben|bist|sind|verfug\\w*)|(bringen|bringst) (sie|du)|das bring\\w*|chi sei|cosa porti|su di (te|lei))\\b|profil|anforderung|requirement|qualifi|qualification|competence|kompetenz|exigence|voraussetzung|requisit|kenntnis|\\bformation|ausbildung|\\bskills|\\bexperience|erfahrung|competenze|esperienza|formazione",
  "company": "\\b(about (us|the (company|team|employer|institut\\w*))|who we are|our (company|team)|uber uns|wir sind|wer wir sind|unser (team|unternehmen)|qui sommes.nous|a propos de (nous|l.entreprise)|notre (entreprise|equipe|societe)|chi siamo|su di noi|la nostra (azienda|societa))\\b|unternehmen|\\bentreprise|\\bcompany|arbeitgeber|\\bemployeur|\\bemployer|\\bazienda",
  "tasks": "\\b(what you.{0,12} do|you will|your (role|job|mission|impact)|the (role|job|position)|about the (role|job|position)|a propos (du poste|de l.(offre|emploi))|(votre|le) poste|ihr(e)? (job|rolle)|dein(e)? (job|rolle)|das (erwartet|machst|bewegen|tun)|la posizione|il ruolo)\\b|\\btache|mission|aufgabe|\\btask|responsib|responsabilit|verantwort|compiti|mansioni|activit|attivita|tatigkeit|\\bduties|cahier des charges|stellenbeschr|job description|description du poste|descrizione",
  "apply": "\\b(apply|how to|next steps?|interested|interesse|interessiert|interessato|contact\\w*|kontakt\\w*|contatt\\w*|postul\\w*|bewerb\\w*|candid\\w*|application|questions?|fragen|renseignements|auskunfte?|auskunft|informations? complementaires|domande|dossier|delai)\\b"
};

/** Names of icons that a page leaves in its text. */
export const ICONS = "\\b(?:(?:chevron|arrow|keyboard|expand|unfold|navigate|open_in|subdirectory_arrow|check_box|check_circle|radio_button|calendar|location|bookmark|favorite|star|help|info|error|add|remove|file|cloud|account|content|picture_as|more|first|last|zoom)_(?:left|right|up|down|back|forward|upward|downward|drop|double|arrow|more|less|before|next|new|full|browser|outline|outlined|blank|checked|unchecked|border|half|today|month|on|off|circle|download|upload|copy|pdf|vert|horiz|page|in|out|ios|all|return|tab)(?:_(?:left|right|up|down|ios|new|outline|outlined|circle|blank|checked|unchecked|alt))*|access_time|date_range|work_outline|mail_outline|person_outline|attach_file|home_work|arrow_drop_(?:down|up))\\b";

/** Headings that JobMarmot writes itself. */
export const OWN = ["Anforderungen", "Aufgaben", "Compiti", "Profil demandé", "Requirements", "Requisiti", "Tasks", "Tâches"];

/** Names of the palettes, by the value kept in the settings. */
export const PALETTES = {
  "simple": "Simple",
  "astro": "Astro",
  "budapest": "Grand Budapest",
  "zissou": "Zissou",
  "moonrise": "Moonrise Kingdom"
};
