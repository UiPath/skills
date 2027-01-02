// The words the scripts add to a process of their own, such as the name of a timer, in the language its steps are written in.
const units = (lang, iso) => {
  const m = /^P(T?)(\d+)([SMHDW])$/.exec(iso ?? ''),
    unit = m && { S: 'second', M: m[1] ? 'minute' : 'month', H: 'hour', D: 'day', W: 'week' }[m[3]];
  return m ? new Intl.NumberFormat(lang, { style: 'unit', unit, unitDisplay: 'long' }).format(Number(m[2])) : null;
};
const LANGUAGES = {
  de: {
    has: ['hat nicht', 'hat', 'enthält', 'enthält nicht', 'nach', 'vor'],
    answers: 'genehmigen ablehnen genehmigt abgelehnt annehmen ablehnen ja nein bestätigen',
    every: (d) => `Alle ${d}`,
    wait: (d) => `${d} warten`,
    until: (x) => `Warten bis ${x}`,
    awaits: (x) => `Warten auf ${x}`,
    error: 'Bei Fehler',
    set: (x) => `${x} setzen`,
    each: (x) => `Für jedes Element: ${x}`,
    handle: (x) => `${x} bearbeiten`,
    done: 'Fertig',
    stopped: 'Gestoppt',
    otherwise: 'Sonst',
    again: 'Erneut',
    off: 'Heute kein Lauf',
    other: 'Andere',
    empty: 'leer',
    is: 'ist',
    not: 'ist nicht',
    and: 'und',
    or: 'oder',
  },
  fr: {
    has: ["n'a pas", 'a', 'contient', 'ne contient pas', 'après', 'avant'],
    answers: 'approuver refuser approuvé refusé accepter refuser oui non confirmer',
    every: (d) => `Toutes les ${d}`,
    wait: (d) => `Attendre ${d}`,
    until: (x) => `Attendre jusqu'à ${x}`,
    awaits: (x) => `Attendre ${x}`,
    error: "En cas d'erreur",
    set: (x) => `Définir ${x}`,
    each: (x) => `Pour chaque ${x}`,
    handle: (x) => `Traiter ${x}`,
    done: 'Terminé',
    stopped: 'Arrêté',
    otherwise: 'Sinon',
    again: 'Recommencer',
    off: "Pas d'exécution aujourd'hui",
    other: 'Autre',
    empty: 'vide',
    is: 'est',
    not: "n'est pas",
    and: 'et',
    or: 'ou',
  },
  es: {
    has: ['no tiene', 'tiene', 'contiene', 'no contiene', 'después de', 'antes de'],
    answers: 'aprobar rechazar aprobado rechazado aceptar rechazar sí no confirmar',
    every: (d) => `Cada ${d}`,
    wait: (d) => `Esperar ${d}`,
    until: (x) => `Esperar hasta ${x}`,
    awaits: (x) => `Esperar ${x}`,
    error: 'En caso de error',
    set: (x) => `Definir ${x}`,
    each: (x) => `Por cada ${x}`,
    handle: (x) => `Procesar ${x}`,
    done: 'Terminado',
    stopped: 'Detenido',
    otherwise: 'En otro caso',
    again: 'Repetir',
    off: 'Hoy no se ejecuta',
    other: 'Otro',
    empty: 'vacío',
    is: 'es',
    not: 'no es',
    and: 'y',
    or: 'o',
  },
  pt: {
    has: ['não tem', 'tem', 'contém', 'não contém', 'depois de', 'antes de'],
    answers: 'aprovar rejeitar aprovado rejeitado aceitar recusar sim não confirmar',
    every: (d) => `A cada ${d}`,
    wait: (d) => `Aguardar ${d}`,
    until: (x) => `Aguardar até ${x}`,
    awaits: (x) => `Aguardar ${x}`,
    error: 'Em caso de erro',
    set: (x) => `Definir ${x}`,
    each: (x) => `Para cada ${x}`,
    handle: (x) => `Tratar ${x}`,
    done: 'Concluído',
    stopped: 'Interrompido',
    otherwise: 'Caso contrário',
    again: 'Repetir',
    off: 'Hoje não é executado',
    other: 'Outro',
    empty: 'vazio',
    is: 'é',
    not: 'não é',
    and: 'e',
    or: 'ou',
  },
  it: {
    has: ['non ha', 'ha', 'contiene', 'non contiene', 'dopo', 'prima di'],
    answers: 'approvare rifiutare approvato rifiutato accettare rifiutare sì no confermare',
    every: (d) => `Ogni ${d}`,
    wait: (d) => `Attendere ${d}`,
    until: (x) => `Attendere fino a ${x}`,
    awaits: (x) => `Attendere ${x}`,
    error: 'In caso di errore',
    set: (x) => `Impostare ${x}`,
    each: (x) => `Per ogni ${x}`,
    handle: (x) => `Gestire ${x}`,
    done: 'Completato',
    stopped: 'Interrotto',
    otherwise: 'Altrimenti',
    again: 'Ripetere',
    off: 'Oggi nessuna esecuzione',
    other: 'Altro',
    empty: 'vuoto',
    is: 'è',
    not: 'non è',
    and: 'e',
    or: 'o',
  },
  nl: {
    has: ['heeft geen', 'heeft', 'bevat', 'bevat niet', 'na', 'voor'],
    answers: 'goedkeuren afwijzen goedgekeurd afgewezen accepteren weigeren ja nee bevestigen',
    every: (d) => `Elke ${d}`,
    wait: (d) => `${d} wachten`,
    until: (x) => `Wachten tot ${x}`,
    awaits: (x) => `Wachten op ${x}`,
    error: 'Bij fout',
    set: (x) => `${x} instellen`,
    each: (x) => `Voor elke ${x}`,
    handle: (x) => `${x} verwerken`,
    done: 'Klaar',
    stopped: 'Gestopt',
    otherwise: 'Anders',
    again: 'Opnieuw',
    off: 'Vandaag niet',
    other: 'Anders',
    empty: 'leeg',
    is: 'is',
    not: 'is niet',
    and: 'en',
    or: 'of',
  },
  ja: {
    has: ['なし', 'あり', 'を含む', 'を含まない', 'より後', 'より前'],
    answers: '承認 却下 承認済み 却下済み 承諾 辞退 はい いいえ 確認',
    every: (d) => `${d}ごと`,
    wait: (d) => `${d}待つ`,
    until: (x) => `${x}まで待つ`,
    awaits: (x) => `${x}を待つ`,
    error: 'エラー時',
    set: (x) => `${x}を設定`,
    each: (x) => `${x}ごと`,
    handle: (x) => `${x}を処理`,
    done: '完了',
    stopped: '停止',
    otherwise: 'それ以外',
    again: '再実行',
    off: '本日は実行なし',
    other: 'その他',
    empty: '空',
    is: '=',
    not: '≠',
    and: 'かつ',
    or: 'または',
  },
};
const ENGLISH = {
  handle: (x) => `Handle ${x}`,
  otherwise: 'Otherwise',
  again: 'Again',
  done: 'Done',
  other: 'Other',
  off: 'No run today',
};

// What tells a language: `small` words and `own` letters or endings count twice, `work` words and what it shares with a neighbour once.
const SIGNS = {
  en: {
    small: 'the of to and for with from by are on this if when until not do no per am die van mail',
    work: 'send check approve approves approved reject rejected review reviews create update wait receive received notify customer order invoice request manager employee email record confirm ask tell pay get find add file read write',
  },
  de: {
    small:
      'der die das den dem des und für mit ein eine einen einem einer nicht wenn von zum zur auf bei wird ist nach oder im ins vom am aus',
    work: 'kunde kunden rechnung bestellung antrag anfrage prüfen prüft senden sendet schicken freigeben genehmigen genehmigt ablehnen abgelehnt anlegen erstellen erfassen erhalten eingang leiter chef mitarbeiter bezahlen zahlen warten benachrichtigen termin buchen',
    own: /[äöüß]|\p{L}{3}(ung|ungen|keit|heit|schaft)$/u,
  },
  fr: {
    small: 'le les des du une est pour avec sur dans au aux et ou par à la un',
    work: 'client commande facture demande envoyer envoie vérifier valider valide approuver approuvé approuvée refuser refusé refusée créer enregistrer recevoir reçoit reçue responsable employé payer attendre prévenir réserver courriel dossier congé congés rendez',
    own: /[èêçœùîâë]/u,
    shared: /[éàô]/u,
  },
  es: {
    small: 'el los las una para con por del que y al la en un',
    work: 'cliente pedido factura solicitud enviar envía revisar revisa aprobar aprueba aprobado aprobada rechazar rechaza rechazado rechazada crear registrar registra recibir recibe jefe empleado pagar esperar avisar correo reservar reserva pide vacaciones',
    own: /[ñ¿¡]|\p{L}{3}(ción|ciones|dad)$/u,
    shared: /[áíóúé]/u,
  },
  pt: {
    small: 'os uma para com do dos da das não ao em por um na no pelo pela',
    work: 'cliente pedido fatura factura solicitação enviar envia rever analisar analisa aprovar aprova aprovado aprovada rejeitar rejeita rejeitado recusado recusada recusar criar registar registra registrar regista receber recebe chefe gestor funcionário pagar aguardar avisar férias reservar reserva pede encomenda',
    own: /[ãõ]|\p{L}{3}(ção|ções|dade)$/u,
    shared: /[áíóúéêçâô]/u,
  },
  it: {
    small: 'il lo gli di che della delle del dei una con al alla è per la un nel da i',
    work: 'cliente ordine fattura richiesta inviare invia controllare controlla approvare approva approvato approvata rifiutare rifiuta rifiutato rifiutata creare crea registrare registra ricevere riceve responsabile dipendente pagare attendere avvisare avvisa aggiungi aggiungere prenota prenotazione conferma verificare verifica sede ferie',
    own: /[ìò]|\p{L}{3}(zione|zioni|mento|tà)$/u,
    shared: /[àèùé]/u,
  },
  nl: {
    small: 'het een van voor met niet naar bij wordt en de om door uit aan als dan te op',
    work: 'klant klanten factuur bestelling aanvraag aanvrager stuur stuurt sturen controleer controleert controleren verwerk verwerken betaal betalen betaling goedkeuren goedgekeurd keurt goedkeuring afwijzen afgewezen afgekeurd maak maken ontvangen ontvangt melden meldt mail vult schrijft medewerker leidinggevende wachten bevestiging bevestig uitslag advies bekijkt boek',
    own: /ij|\p{L}{3}(heid|lijk|ering|aar)$/u,
  },
  ja: { small: '', work: '', own: /[\u3040-\u30ff\u4e00-\u9fff]/u },
  // letters none of these are written with: another language, such as Polish or Greek, so the scripts add English words
  other: { small: '', work: '', own: /[^\u0000-\u00ffœŒ\u2010-\u2027\u3000-\u9fff\uff00-\uffef]/u },
};
for (const s of Object.values(SIGNS)) for (const k of ['small', 'work']) s[k] = new Set(s[k].split(' '));

// The language of these texts, the names of steps and events. English unless another one shows clearly.
const wordsIn = (texts) =>
  texts
    .join(' ')
    .replace(/(?<!\p{L})(l|d|qu|n|s)['’](?=\p{L})/giu, 'les ')
    .replace(/([\p{Ll}\d])(\p{Lu})/gu, '$1 $2')
    .toLowerCase()
    .split(/[^\p{L}\p{M}]+/u)
    .filter(Boolean);
const signsIn = (said, s) =>
  said.reduce((n, w) => n + (s.small.has(w) || s.own?.test(w) ? 2 : s.work.has(w) || s.shared?.test(w) ? 1 : 0), 0);
export function language(texts) {
  const said = wordsIn(texts),
    [best, n] = Object.entries(SIGNS)
      .map(([k, s]) => [k, signsIn(said, s)])
      .sort((a, b) => b[1] - a[1])[0];
  return n >= 2 && n > signsIn(said, SIGNS.en) && best !== 'other' ? best : 'en';
}
// How people say that a process has to stay on their computer.
const LOCAL = {
  en: 'keep it my only not nothing anything upload publish deploy run debug local locally machine computer don t please',
  de: 'nicht nichts nur lokal lass bleiben bleibt behalten mein meinem meinen rechner computer hochladen lade hoch veröffentlichen ausführen bitte',
  fr: 'ne pas rien garde garder reste mon ma machine ordinateur local localement téléverse téléverser publie publier déploie exécute',
  es: 'no nada subas subir publiques publicar despliegues ejecutes déjalo mantenlo guárdalo mi equipo ordenador computadora local',
  pt: 'não nada carregues carregar envie publiques publicar execute executes mantém mantenha deixa minha meu máquina computador local',
  it: 'non nulla niente caricare carica pubblicare pubblica eseguire distribuire tienilo mantienilo lascialo mio sul computer locale',
  nl: 'niet niets upload uploaden publiceren uitvoeren uitrollen houd hou laat mijn computer laptop lokaal alleen',
};
// The language the user's own words are in when the steps are clearly in English and those words clearly are not, or null.
export function unlike(words, steps) {
  const said = wordsIn([words]),
    score = Object.keys(LOCAL).map((k) => {
      const own = new Set(LOCAL[k].split(/[\s']+/));
      return [k, said.filter((w) => own.has(w) || SIGNS[k].own?.test(w)).length];
    });
  if (SIGNS.ja.own.test(words)) score.push(['ja', 9]);
  const of = Object.fromEntries(score),
    [best, n] = score.sort((a, b) => b[1] - a[1])[0],
    text = wordsIn(steps),
    english = signsIn(text, SIGNS.en);
  return best !== 'en' && n >= 2 && n > of.en && english >= 4 && english > 2 * signsIn(text, SIGNS[best])
    ? new Intl.DisplayNames('en', { type: 'language' }).of(best)
    : null;
}
// The other answer to one a decision asks for, so a person who is asked gets both: "approve" has "reject".
const OPPOSITES =
  'approve reject|approved rejected|accept reject|accepted rejected|accept decline|yes no|confirm reject|confirmed rejected|agree disagree|pass fail|valid invalid|genehmigen ablehnen|genehmigt abgelehnt|freigeben ablehnen|freigegeben abgelehnt|ja nein|approuver refuser|approuvé refusé|oui non|aprobar rechazar|aprobado rechazado|sí no|aprovar rejeitar|aprovado rejeitado|sim não|approva rifiuta|approvato rifiutato|sì no|goedkeuren afwijzen|goedgekeurd afgewezen|ja nee|承認 却下|はい いいえ'
    .split('|')
    .map((x) => x.split(' '));
export function opposite(word, lang) {
  const w = word.toLowerCase(),
    hits = OPPOSITES.flatMap(([a, b]) => (a === w ? [b] : b === w ? [a] : [])),
    x = lang === 'nl' ? hits.at(-1) : hits[0];
  return x && (/^\p{Lu}/u.test(word) ? x.replace(/^./u, (c) => c.toUpperCase()) : x);
}
const YES = {
  de: ['ja', 'nein'],
  fr: ['oui', 'non'],
  es: ['sí', 'no'],
  pt: ['sim', 'não'],
  it: ['sì', 'no'],
  nl: ['ja', 'nee'],
  ja: ['はい', 'いいえ'],
};
const LOOSE = [
  /\s+has\s+no(?=\s)\s*/gi,
  /\s+has(?=\s)\s*/gi,
  /\s+contains(?=\s)\s*/gi,
  /\s+does\s+not\s+contain(?=\s)\s*/gi,
  /\s+after(?=\s)\s*/gi,
  /\s+before(?=\s)\s*/gi,
];
// What a button is often called in English, in the order of each language's `answers`.
const ANSWERS = 'approve reject approved rejected accept decline yes no confirm'.split(' ');
export const words = (lang) => {
  const own = LANGUAGES[lang];
  if (!own) return { ...ENGLISH, lang: 'en' };
  // A condition is shown the way it is compared, "dias > 15", since its own words are the outline's English. One that is not
  // read stays as it was said, but for the words between.
  const said = (n) => String(n).replace(/^"|"$/g, ''),
    loose = (text) =>
      LOOSE.reduce(
        (s, re, i) => s.replace(re, ` ${own.has[i]} `),
        ` ${text} `.replace(
          /\s+(is not|is|and|or)(?=\s)/gi,
          (_, w) => ` ${own[{ 'is not': 'not' }[w.toLowerCase()] ?? w.toLowerCase()]}`,
        ),
      )
        .replace(/(?<=\s)(empty|missing|null)(?=\s)/gi, own.empty)
        .trim();
  const one = (p) => {
    if (typeof p === 'string') return { '&&': own.and, '||': own.or }[p] ?? p;
    const x = said(p.rhs),
      no = p.op === '!=';
    if (!/^[=!]=$/.test(p.op)) return `${p.lhs} ${p.op} ${x}`;
    if (/^(true|false)$/.test(p.rhs)) return `${p.lhs}: ${YES[lang][no === (x === 'true') ? 1 : 0]}`;
    const none = p.quoted
      ? ''
      : /^(empty|missing|null|blank|absent|unset)$/i.test(x)
        ? 'none'
        : /^(set|given|provided|filled in)$/i.test(x)
          ? 'some'
          : '';
    return `${p.lhs} ${own[none ? ((none === 'none') === no ? 'not' : 'is') : no ? 'not' : 'is']} ${none ? own.empty : x}`;
  };
  // brackets are shown only where both "and" and "or" stand
  const says = (text, read) => {
    const parts = read && !read.js ? read.parts : null;
    return !parts
      ? loose(text)
      : parts
          .filter((p) => !/^[()]$/.test(p) || (parts.includes('&&') && parts.includes('||')))
          .map(one)
          .join(' ')
          .replace(/\( /g, '(')
          .replace(/ \)/g, ')');
  };
  return {
    ...own,
    lang,
    says,
    answer: (word) => {
      const i = ANSWERS.indexOf(word.toLowerCase()),
        x = i < 0 ? null : own.answers.split(' ')[i];
      return x && (/^\p{Lu}/u.test(word) ? x.replace(/^./u, (c) => c.toUpperCase()) : x);
    },
    time: (iso) => units(lang, iso),
  };
};
// "Monday – Friday", or "Monday, Thursday": the days of the week by number, Sunday first.
export function days(list, lang) {
  const name = (d) =>
      new Intl.DateTimeFormat(lang, { weekday: 'long', timeZone: 'UTC' }).format(new Date(Date.UTC(2023, 0, 1 + d))),
    run = list.length > 2 && list.every((d, i) => !i || d === list[i - 1] + 1);
  return run ? `${name(list[0])} – ${name(list.at(-1))}` : list.map(name).join(', ');
}
