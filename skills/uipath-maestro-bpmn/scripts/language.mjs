// The words the scripts add to a process of their own, such as the name of a timer, in the language its steps are written in.
const units = (lang, iso) => {
  const m = /^P(T?)(\d+)([SMHDW])$/.exec(iso ?? ''), unit = m && { S: 'second', M: m[1] ? 'minute' : 'month', H: 'hour', D: 'day', W: 'week' }[m[3]];
  return m ? new Intl.NumberFormat(lang, { style: 'unit', unit, unitDisplay: 'long' }).format(Number(m[2])) : null;
};
// In `signs`, what tells the language: words English does not have, and its own letters and endings.
const LANGUAGES = {
  de: { signs: /\b(der|das|den|dem|und|für|mit|eine?[mnrs]?|nicht|wenn|von|zum|zur|auf|bei|wird|ist|nach|oder|\w+(ung|ungen|keit|heit))\b|[äöüß]/gi, every: (d) => `Alle ${d}`, wait: (d) => `${d} warten`, until: (x) => `Warten bis ${x}`, awaits: (x) => `Warten auf ${x}`, error: 'Bei Fehler', set: (x) => `${x} setzen`, each: (x) => `Für jedes Element: ${x}`, handle: (x) => `${x} bearbeiten`, done: 'Fertig', stopped: 'Gestoppt', otherwise: 'Sonst', again: 'Erneut', off: 'Heute kein Lauf', other: 'Andere', empty: 'leer', is: 'ist', not: 'ist nicht', and: 'und', or: 'oder' },
  fr: { signs: /\b(les?|des|du|une|est|pour|avec|sur|dans|aux?|et|ou)\b|[éèêçàù]/gi, every: (d) => `Toutes les ${d}`, wait: (d) => `Attendre ${d}`, until: (x) => `Attendre jusqu'à ${x}`, awaits: (x) => `Attendre ${x}`, error: "En cas d'erreur", set: (x) => `Définir ${x}`, each: (x) => `Pour chaque ${x}`, handle: (x) => `Traiter ${x}`, done: 'Terminé', stopped: 'Arrêté', otherwise: 'Sinon', again: 'Recommencer', off: "Pas d'exécution aujourd'hui", other: 'Autre', empty: 'vide', is: 'est', not: "n'est pas", and: 'et', or: 'ou' },
  es: { signs: /\b(el|los|las|una|para|con|por|del|que|y|al|\w+ci[oó]n)\b|[ñáíóú]/gi, every: (d) => `Cada ${d}`, wait: (d) => `Esperar ${d}`, until: (x) => `Esperar hasta ${x}`, awaits: (x) => `Esperar ${x}`, error: 'En caso de error', set: (x) => `Definir ${x}`, each: (x) => `Por cada ${x}`, handle: (x) => `Procesar ${x}`, done: 'Terminado', stopped: 'Detenido', otherwise: 'En otro caso', again: 'Repetir', off: 'Hoy no se ejecuta', other: 'Otro', empty: 'vacío', is: 'es', not: 'no es', and: 'y', or: 'o' },
  pt: { signs: /\b(os|uma|para|com|dos?|das?|n[aã]o|ao|em|\w+ção)\b|[ãõç]/gi, every: (d) => `A cada ${d}`, wait: (d) => `Aguardar ${d}`, until: (x) => `Aguardar até ${x}`, awaits: (x) => `Aguardar ${x}`, error: 'Em caso de erro', set: (x) => `Definir ${x}`, each: (x) => `Para cada ${x}`, handle: (x) => `Tratar ${x}`, done: 'Concluído', stopped: 'Interrompido', otherwise: 'Caso contrário', again: 'Repetir', off: 'Hoje não é executado', other: 'Outro', empty: 'vazio', is: 'é', not: 'não é', and: 'e', or: 'ou' },
  it: { signs: /\b(il|lo|gli|di|che|della?|dei|una|con|al|è|\w+zione)\b|[àèìòù]/gi, every: (d) => `Ogni ${d}`, wait: (d) => `Attendere ${d}`, until: (x) => `Attendere fino a ${x}`, awaits: (x) => `Attendere ${x}`, error: 'In caso di errore', set: (x) => `Impostare ${x}`, each: (x) => `Per ogni ${x}`, handle: (x) => `Gestire ${x}`, done: 'Completato', stopped: 'Interrotto', otherwise: 'Altrimenti', again: 'Ripetere', off: 'Oggi nessuna esecuzione', other: 'Altro', empty: 'vuoto', is: 'è', not: 'non è', and: 'e', or: 'o' },
  nl: { signs: /\b(het|een|van|voor|met|niet|naar|bij|wordt|en|de|om|door|uit|aan|als|dan|te|klant|factuur|bestelling|aanvraag|stuur|controleer|verwerk|beta[a-z]+l|goedkeur\w*|\w+(?:heid|lijk|ering))\b/gi, every: (d) => `Elke ${d}`, wait: (d) => `${d} wachten`, until: (x) => `Wachten tot ${x}`, awaits: (x) => `Wachten op ${x}`, error: 'Bij fout', set: (x) => `${x} instellen`, each: (x) => `Voor elke ${x}`, handle: (x) => `${x} verwerken`, done: 'Klaar', stopped: 'Gestopt', otherwise: 'Anders', again: 'Opnieuw', off: 'Vandaag niet', other: 'Anders', empty: 'leeg', is: 'is', not: 'is niet', and: 'en', or: 'of' },
  ja: { signs: /[\u3040-\u30ff\u4e00-\u9fff]/g, every: (d) => `${d}ごと`, wait: (d) => `${d}待つ`, until: (x) => `${x}まで待つ`, awaits: (x) => `${x}を待つ`, error: 'エラー時', set: (x) => `${x}を設定`, each: (x) => `${x}ごと`, handle: (x) => `${x}を処理`, done: '完了', stopped: '停止', otherwise: 'それ以外', again: '再実行', off: '本日は実行なし', other: 'その他', empty: '空', is: '=', not: '≠', and: 'かつ', or: 'または' },
};
const ENGLISH = { signs: /\b(the|an?|of|to|and|for|with|from|by|is|are|in|on|that|this|if|when)\b/gi, handle: (x) => `Handle ${x}`, otherwise: 'Otherwise', again: 'Again', done: 'Done', other: 'Other', off: 'No run today' };

// The language of these texts, the names of steps and events. English unless another one shows clearly.
export function language(texts) {
  const all = texts.join(' . '), count = (l) => (all.match(l.signs) ?? []).length;
  const [best, n] = Object.entries(LANGUAGES).map(([k, l]) => [k, count(l)]).sort((a, b) => b[1] - a[1])[0];
  // words English shares with it say nothing
  const shared = { nl: /\b(is|in|of)\b/gi, de: /\b(in|an)\b/gi, it: /\b(in|a)\b/gi, es: /\b(a)\b/gi, pt: /\b(a)\b/gi }[best];
  return n >= 2 && n > count(ENGLISH) - (shared ? (all.match(shared) ?? []).length : 0) ? best : 'en';
}
// The other answer to one a decision asks for, so a person who is asked gets both: "approve" has "reject".
const OPPOSITES = 'approve reject|approved rejected|accept reject|accepted rejected|accept decline|yes no|confirm reject|confirmed rejected|agree disagree|pass fail|valid invalid|genehmigen ablehnen|genehmigt abgelehnt|freigeben ablehnen|freigegeben abgelehnt|ja nein|approuver refuser|approuvé refusé|oui non|aprobar rechazar|aprobado rechazado|sí no|aprovar rejeitar|aprovado rejeitado|sim não|approva rifiuta|approvato rifiutato|sì no|goedkeuren afwijzen|goedgekeurd afgewezen|ja nee|承認 却下|はい いいえ'.split('|').map((x) => x.split(' '));
export function opposite(word, lang) {
  const w = word.toLowerCase(), hits = OPPOSITES.flatMap(([a, b]) => (a === w ? [b] : b === w ? [a] : [])), x = lang === 'nl' ? hits.at(-1) : hits[0];
  return x && (/^\p{Lu}/u.test(word) ? x.replace(/^./u, (c) => c.toUpperCase()) : x);
}
const YES = { de: ['ja', 'nein'], fr: ['oui', 'non'], es: ['sí', 'no'], pt: ['sim', 'não'], it: ['sì', 'no'], nl: ['ja', 'nee'], ja: ['はい', 'いいえ'] };
export const words = (lang) => {
  const own = LANGUAGES[lang];
  if (!own) return { ...ENGLISH, lang: 'en' };
  // a condition's own words: "betrag is not hoch"
  const says = (text) => text.replace(/\s+(is not|is|and|or)(?=\s)/gi, (_, w) => ` ${own[{ 'is not': 'not' }[w.toLowerCase()] ?? w.toLowerCase()]}`).replace(/(?<=\S\s+)(empty|missing|null)$/gi, own.empty).replace(/(?<=\s)(empty|missing|null)(?=\s)/gi, own.empty);
  return { ...own, lang, says: (text) => says(text.replace(/\s+is\s+(not\s+)?(true|false)\b/gi, (_, not, x) => `: ${YES[lang][!not === (x.toLowerCase() === 'true') ? 0 : 1]}`)), time: (iso) => units(lang, iso) };
};
// "Monday – Friday", or "Monday, Thursday": the days of the week by number, Sunday first.
export function days(list, lang) {
  const name = (d) => new Intl.DateTimeFormat(lang, { weekday: 'long', timeZone: 'UTC' }).format(new Date(Date.UTC(2023, 0, 1 + d))), run = list.length > 2 && list.every((d, i) => !i || d === list[i - 1] + 1);
  return run ? `${name(list[0])} – ${name(list.at(-1))}` : list.map(name).join(', ');
}
