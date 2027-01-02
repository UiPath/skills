// What the outline says about time, read into what the engine takes: how long, when, and how often. Pure text handling.

const UNIT = { second: 'S', sec: 'S', minute: 'M', min: 'M', hour: 'H', hr: 'H', day: 'D', week: 'W', month: 'MO' };
const WORDNUM = {
  a: 1,
  an: 1,
  one: 1,
  two: 2,
  three: 3,
  four: 4,
  five: 5,
  six: 6,
  seven: 7,
  eight: 8,
  nine: 9,
  ten: 10,
};

// "3 days", "an hour", "30 minutes" -> ISO-8601 duration, or null. The engine reads days, hours, minutes and seconds only, and
// a schedule in months besides: a week is 7 days, and a month that is waited for is 30.
const FOREIGN = [
  ['minute', 'minut(?:en|os?|i)|minuto'],
  ['hour', 'stunden?|horas?|heures?|or[ae]|uur|uren'],
  ['day', 'tagen?|tage?|d[ií]as?|jours?|giorn[oi]|dag(?:en)?'],
  ['week', 'wochen?|semanas?|semaines?|settiman[ae]|we(?:ek|ken)'],
  ['month', 'monate?n?|mes(?:es)?|m[êe]s|mois|mes[ei]|maand(?:en)?'],
];
export function duration(said) {
  const text = FOREIGN.reduce(
    (t, [unit, words]) => t.replace(new RegExp(`(\\d+)\\s+(?:${words})(?![\\p{L}])`, 'giu'), `$1 ${unit}`),
    said,
  );
  const m =
    /\b(\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:(?:business|working|calendar|full|more)\s+)?(second|sec|minute|min|hour|hr|day|week|month)s?\b/i.exec(
      text,
    );
  if (!m) return null;
  const n = /^\d+$/.test(m[1]) ? Number(m[1]) : WORDNUM[m[1].toLowerCase()],
    u = UNIT[m[2].toLowerCase()];
  return u === 'MO' ? `P${n * 30}D` : u === 'W' ? `P${n * 7}D` : u === 'D' ? `P${n}D` : `PT${n}${u}`;
}

// A date in digits or in words, "until" and a time with it -> { date } when that is all it says, or null. A date with no time is its
// start; `day` tells the caller so. Times are UTC, like a schedule's, unless the text gives an offset.
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
export function moment(text) {
  const month = `(${MONTHS.join('|')})[a-z]*\\.?`,
    day = '(\\d{1,2})(?:st|nd|rd|th)?';
  const m = new RegExp(
    `^(?:(?:until|by|at|on)\\s+)?(?:(\\d{4})-(\\d{2})-(\\d{2})|${day}\\s+${month},?\\s+(\\d{4})|${month}\\s+${day},?\\s+(\\d{4}))(?:(?:T|,?\\s+(?:at\\s+)?)(\\d{1,2})(?::(\\d{2}))?(?::(\\d{2})(?:\\.\\d+)?)?\\s*(am|pm)?\\s*(z|utc|gmt|[+-]\\d{2}:\\d{2})?)?$`,
    'i',
  ).exec(text.trim());
  if (!m) return null;
  const two = (x) => String(x).padStart(2, '0'),
    [y, mo, d] = m[1]
      ? [m[1], Number(m[2]), Number(m[3])]
      : m[4]
        ? [m[6], MONTHS.indexOf(m[5].toLowerCase()) + 1, Number(m[4])]
        : [m[9], MONTHS.indexOf(m[7].toLowerCase()) + 1, Number(m[8])];
  const h = m[10] === undefined ? 0 : (Number(m[10]) % (m[13] ? 12 : 100)) + (/pm/i.test(m[13] ?? '') ? 12 : 0),
    at = `${y}-${two(mo)}-${two(d)}T${two(h)}:${m[11] ?? '00'}:${m[12] ?? '00'}`,
    real = new Date(`${at}Z`);
  if (Number.isNaN(real.getTime()) || real.toISOString().slice(0, 19) !== at) return null;
  return { date: `${at}${/^[+-]/.test(m[14] ?? '') ? m[14] : 'Z'}`, ...(m[10] === undefined ? { day: true } : {}) };
}
// "03:00 UTC", "deadline 5 pm": the next time the clock says so, from when the process gets there -> { date, clock, utc }, or null.
export function nextClock(text) {
  const m =
    /^(?:(?:the|until|by|before|at|deadline)\s+)*(?:(\d{1,2}):(\d{2})\s*(am|pm)?|(\d{1,2})\s*(am|pm)|(noon|midnight))\s*(z|utc|gmt)?$/i.exec(
      text.trim(),
    );
  if (!m) return null;
  const half = (m[3] ?? m[5] ?? '').toLowerCase(),
    said = Number(m[1] ?? m[4] ?? (/noon/i.test(m[6]) ? 12 : 0)),
    h = half ? (said % 12) + (half === 'pm' ? 12 : 0) : said,
    min = Number(m[2] ?? 0),
    at = (h * 60 + min) * 6e4;
  if (h > 23 || min > 59 || (half && (said < 1 || said > 12))) return null;
  return {
    date: `=js:new Date((Math.floor((new Date().getTime() - ${at}) / 864e5) + 1) * 864e5 + ${at}).toISOString()`,
    clock: `${String(h).padStart(2, '0')}:${String(min).padStart(2, '0')}`,
    utc: !!m[7],
  };
}
export const COUNT = { ...WORDNUM, other: 2, second: 2, third: 3, fourth: 4 };
const DAYS = ['sunday', 'monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday'];
const DAY = '(?:sun|mon|tue|wed|thu|fri|sat)(?:day|sday|nesday|rsday|urday|s|rs?)?s?';
const WORKING = '(?:week|business|working|work) ?days?';
const dayOf = (x) => DAYS.findIndex((d) => d.startsWith(x.slice(0, 3)));
// The days of the week in "Monday to Friday", "Mon-Fri", "Monday and Thursday", "every working day", Sunday being 0.
function weekdays(t) {
  const out = new Set();
  if (new RegExp(`\\b${WORKING}\\b`).test(t)) [1, 2, 3, 4, 5].forEach((d) => out.add(d));
  if (/\bweekends?\b/.test(t)) [0, 6].forEach((d) => out.add(d));
  const rest = t.replace(
    new RegExp(`\\b(${DAY})\\s*(?:-|to|through|thru|until|till)\\s*(${DAY})\\b`, 'g'),
    (_, a, b) => {
      for (let d = dayOf(a), n = (dayOf(b) - d + 7) % 7; n >= 0; n--, d = (d + 1) % 7) out.add(d);
      return ' ';
    },
  );
  for (const m of rest.matchAll(new RegExp(`\\b${DAY}\\b`, 'g'))) out.add(dayOf(m[0]));
  return [...out].sort();
}
const ORDER = { first: 1, '1st': 1, second: 2, '2nd': 2, third: 3, '3rd': 3, fourth: 4, '4th': 4, last: 'last' };
const NOW = 'new Date()',
  IN = (days) => `new Date(new Date().getTime() + ${days * 864e5})`,
  two = (n) => String(n).padStart(2, '0');

// "every day at 08:00", "Mondays at 9am", "every 2 weeks", "on the 1st at 6:00", "the last Friday of the month" ->
// { period, time, weekday, monthDay, month, utc, ok }, with `days` or `only` (an expression) when it starts more often than it runs, since
// one repeating interval cannot name such days; { date } for one that runs once; { why } when it cannot be read or kept. ok is false
// when the interval is a reading of something loose, which the caller reports.
export function schedule(text) {
  let t = ` ${text
    .toLowerCase()
    .replace(/[–—]/g, '-')
    .replace(/\b([ap])\.\s?m\b\.?/g, '$1m')} `;
  const utc = /\b(utc|gmt)\b|\d\s?z\b/.test(t),
    often = /\b(every|each|per|daily|nightly|hourly|\w*weekly|fortnightly|monthly|quarterly|yearly|annually)\b/.test(t);
  if (!often)
    for (const m of t.matchAll(/\S+/g)) {
      const once = moment(t.slice(m.index));
      if (once) return { ...once, ok: true, utc };
    }

  // ---- the time of day ----
  const TIME = '(\\d{1,2})(?:[:.h](\\d{2})(?::\\d{2})?|h)?\\s*(am|pm)?';
  const clockOf = (h, m, half) => {
    const n = (Number(h) % (half ? 12 : 100)) + (half === 'pm' ? 12 : 0);
    return n < 24 && Number(m ?? 0) < 60 ? `${two(n)}:${m ?? '00'}` : null;
  };
  let from = null,
    until = null;
  t = t.replace(
    new RegExp(`\\b(?:between|from)\\s+${TIME}\\s*(?:and|to|until|till|-)\\s*${TIME}\\b`),
    (all, a, b, c, d, e, f) => {
      from = clockOf(a, b, c ?? (f && Number(a) <= Number(d) ? f : undefined));
      until = clockOf(d, e, f);
      return from && until ? ' ' : all;
    },
  );
  const times = new Set();
  t = t
    .replace(/\b(?:at\s+)?noon\b/g, () => (times.add('12:00'), ' '))
    .replace(/\b(?:at\s+)?midnight\b/g, () => (times.add('00:00'), ' '));
  t = t.replace(
    new RegExp(
      `\\b(?:at\\s+)?(\\d{1,2})(?:[:.h](\\d{2})(?::\\d{2})?\\s*(am|pm)?|h|\\s*(am|pm))\\b|\\bat\\s+(\\d{1,2})\\b(?!\\s*(?:st|nd|rd|th|minutes?|hours?|days?)\\b)`,
      'g',
    ),
    (all, h, m, x, y, bare) => {
      const at = clockOf(h ?? bare, m, x ?? y);
      if (!at) return all;
      times.add(at);
      return ' ';
    },
  );
  if (times.size > 1)
    return {
      why: `one line holds one time of day; write a "when" line for each, one right after the other, with the steps under the last`,
    };
  let time = [...times][0] ?? null;
  // a part of the day is no time: the one taken for it is reported
  if (!time)
    time = /\b(nightly|nights?)\b/.test(t)
      ? '00:00'
      : /\bmornings?\b/.test(t)
        ? '08:00'
        : /\bevenings?\b/.test(t)
          ? '18:00'
          : null;

  // ---- the days it runs on ----
  const out = { time, weekday: null, monthDay: null, utc, ok: true },
    only = [];
  const skip = /\b(?:except|excluding|but not|other than|apart from)\b(.*)$/.exec(t),
    not = skip ? weekdays(skip[1]) : [];
  if (skip) t = t.slice(0, skip.index);
  let week = weekdays(t);
  if (skip && !not.length) return { why: 'the days it leaves out cannot be read; name days of the week' };
  if (not.length) week = (week.length ? week : [0, 1, 2, 3, 4, 5, 6]).filter((d) => !not.includes(d));
  const unit = /\bquarter/.test(t) ? 'quarter' : /\b(year|annual)/.test(t) ? 'year' : 'month',
    months = { month: 1, quarter: 3, year: 12 }[unit],
    starts = { quarter: '[0,3,6,9]', year: '[0]' }[unit];
  const daily = (js) => ({ ...out, period: 'P1D', only: js });
  const inMonth = /\b(month|quarter|year|monthly|quarterly|yearly|annually)\b/.test(t);
  // "the first Monday of the month", "every last working day of the month"
  const nth = new RegExp(`\\b(${Object.keys(ORDER).join('|')})\\s+(${DAY}|${WORKING})\\b`).exec(t);
  if (nth && (inMonth || !/\b(every|each)\s+(second|2nd|third|3rd|fourth|4th)\b/.test(t))) {
    const n = ORDER[nth[1]],
      working = new RegExp(`^${WORKING}$`).test(nth[2]);
    if (unit !== 'month' || (working && ![1, 'last'].includes(n)) || (!working && week.length > 1))
      return {
        why: 'a day counted like this can be kept for one day of the week in a month, such as "the first Monday of every month"',
      };
    if (!working)
      return {
        ...out,
        period: 'P7D',
        weekday: dayOf(nth[2]),
        only:
          n === 'last'
            ? `${IN(7)}.getUTCMonth() !== ${NOW}.getUTCMonth()`
            : `Math.ceil(${NOW}.getUTCDate() / 7) === ${n}`,
      };
    const isWorking = `${NOW}.getUTCDay() % 6 !== 0`;
    return daily(
      n === 1
        ? `${isWorking} && (${NOW}.getUTCDate() === 1 || (${NOW}.getUTCDate() < 4 && ${NOW}.getUTCDay() === 1))`
        : `${isWorking} && (${IN(1)}.getUTCDate() === 1 || (${NOW}.getUTCDay() === 5 && ${IN(3)}.getUTCDate() < 4))`,
    );
  }
  if (/\b(last day|end)\s+of\b|\b(month|quarter|year)[ -]end\b/.test(t) && inMonth)
    return daily(`${IN(1)}.getUTCDate() === 1${starts ? ` && ${starts}.indexOf(${IN(1)}.getUTCMonth()) >= 0` : ''}`);
  // a day of the month: "the 1st and 15th", "first day of every month", "day 5", "every year on 15 January"
  const named = new RegExp(
    `\\b(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?(${MONTHS.join('|')})[a-z]*\\b|\\b(${MONTHS.join('|')})[a-z]*\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?\\b`,
  ).exec(t);
  if (named)
    return often && Number(named[1] ?? named[4]) < 32
      ? { ...out, period: 'P12M', month: MONTHS.indexOf(named[2] ?? named[3]), monthDay: Number(named[1] ?? named[4]) }
      : { why: 'say the year too when it runs once, as YYYY-MM-DD, or "every year on" when it repeats' };
  const dates = [];
  t = t.replace(
    /\b(?:first|1st)\s+(?:day\s+)?(?=of\b)|\bfirst day\b|\b(?:beginning|start)\s+(?=of\b)/g,
    () => (dates.push(1), ' '),
  );
  t = t.replace(
    new RegExp(
      `\\b(?:(\\d{1,2})(?:st|nd|rd|th)|day (\\d{1,2}))\\b(?!\\s+(?:second|minute|hour|week|month|quarter|year|${DAY})s?\\b)(\\s+day\\b)?`,
      'g',
    ),
    (all, a, b, day, at) => {
      if (day && !/^\s+of\b/.test(t.slice(at + all.length))) return all;
      dates.push(Number(a ?? b));
      return ' ';
    },
  );

  // ---- how often ----
  const iso = (n, u) =>
    /^(second|minute|hour)$/.test(u)
      ? `PT${n}${u[0].toUpperCase()}`
      : u === 'month'
        ? `P${n}M`
        : u === 'quarter'
          ? `P${3 * n}M`
          : u === 'year'
            ? `P${12 * n}M`
            : u === 'day'
              ? `P${n}D`
              : `P${n * (u === 'fortnight' ? 14 : 7)}D`;
  const per =
      /\b(once|twice|(\d+|two|three|four|six|eight|ten|twelve) times)\s+(?:a|an|per|each|every)\s+(hour|day|week|month|quarter|year)\b/.exec(
        t,
      ),
    n =
      per &&
      (per[1] === 'once' ? 1 : per[1] === 'twice' ? 2 : Number(WORDNUM[per[2]] ?? (per[2] === 'twelve' ? 12 : per[2])));
  const every = per
    ? null
    : new RegExp(
        `\\b(?:every|each)\\s+(?:(\\d+)(?:st|nd|rd|th)?\\s+|(${Object.keys(COUNT).join('|')})\\s+)?(second|minute|min|hour|day|night|morning|evening|week|month|fortnight|quarter|year|${DAY})s?\\b`,
      ).exec(t);
  const count = Number(every?.[1] ?? COUNT[every?.[2]] ?? 1),
    word = { min: 'minute', night: 'day', morning: 'day', evening: 'day' }[every?.[3]] ?? every?.[3],
    onDay = every && dayOf(word) >= 0 && !/^(second|month)$/.test(word);
  let period = every ? iso(count, onDay ? 'week' : word) : null;
  if (n > 1) {
    const whole = { hour: 60, day: 24 }[per[3]];
    if (!whole || whole % n) return { why: `"${per[0].trim()}" does not say when; name the days or the interval` };
    period = `PT${whole / n}${per[3] === 'hour' ? 'M' : 'H'}`;
    out.ok = false;
  } else if (n) period = iso(1, per[3]);
  if (/\b(bi-?weekly|fortnightly)\b/.test(t)) {
    period = 'P14D';
    out.ok = !/bi-?weekly/.test(t);
  }
  period ??= /\bhourly\b/.test(t)
    ? 'PT1H'
    : /\b(daily|nightly)\b/.test(t)
      ? 'P1D'
      : /\bweekly\b/.test(t)
        ? 'P7D'
        : /\b(monthly|quarterly|yearly|annually)\b/.test(t)
          ? `P${months}M`
          : null;
  const several = /^(P7D|P1D)$/.test(period ?? 'P1D');

  if (dates.length) {
    if (dates.some((d) => d < 1 || d > 31) || week.length || /^PT/.test(period ?? ''))
      return { why: 'days of the month and days of the week or hours do not go together on one line' };
    if (dates.length > 1)
      return months > 1
        ? { why: 'several days fit a month, not a quarter or a year' }
        : daily(`[${dates}].indexOf(${NOW}.getUTCDate()) >= 0`);
    return {
      ...out,
      period: /M$/.test(period ?? '') ? period : `P${months}M`,
      monthDay: dates[0],
      ...(unit === 'year' ? { month: 0 } : {}),
    };
  }
  if (week.length === 7) week = [];
  if (from) {
    if (!/^PT/.test(period ?? ''))
      return { why: 'a span of hours needs an interval, such as "every hour between 9:00 and 17:00"' };
    const h = (x) => Number(x.slice(0, 2)),
      wraps = h(until) < h(from),
      hour = `${NOW}.getUTCHours()`;
    only.push(
      `(${hour} >= ${h(from)} ${wraps ? '||' : '&&'} (${hour} < ${h(until)} || (${hour} === ${h(until)} && ${NOW}.getUTCMinutes() <= ${Number(until.slice(3))})))`,
    );
    out.time = from;
  } else if (/\b(business|office|working|opening) hours\b/.test(t))
    return { why: 'say which hours, such as "every hour between 9:00 and 17:00"' };
  if (week.length) {
    if (/^PT/.test(period ?? '')) out.days = week;
    else if (week.length === 1 && /^P\d+D$/.test(period ?? 'P7D')) {
      period = period && period !== 'P1D' ? period : 'P7D';
      out.weekday = week[0];
    } else if (week.length > 1 && several) {
      period = 'P1D';
      out.days = week;
    } else return { why: 'days of the week go with weeks, such as "every Monday" or "every 2 weeks on Friday"' };
  }
  // a time and nothing more is taken as every day, and said to be
  if (!period && time) {
    period = 'P1D';
    out.ok = false;
  }
  if (!period) return { why: null };
  return { ...out, period, ...(only.length ? { only: only.join(' && ') } : {}) };
}
// An event that is only time passing, though no time is given: "deadline passes", "nudge is due", "no answer in time". What someone
// does to a deadline or a reminder, such as moving or sending it, is an event of its own.
const PASSES =
  /\b(due|overdue|deadlines?|time ?(?:out|limit|is up|runs? out|passes|has passed)|timers?|reminders?|nudges?|expir(?:es?|ed|y)|too (?:long|late)|in time|plazo|vencimiento|prazo|frist|d[ée]lai|[ée]ch[ée]ance|scadenza)\b|^no (?:answer|reply|response)\b/iu;
const DONE_TO =
  /\b(chang\w*|exten\w*|moved?|sets?|sent|sends?|request\w*|cancel\w*|answer(?:ed|s)|confirm\w*|agreed|approv\w*|reject\w*)\b/i;
export const passes = (text) => PASSES.test(text) && !DONE_TO.test(text);
// A time is said here, readable or not.
export const saysTime = (text) => /\d/.test(text);
// A start whose line says nothing about when it runs, such as "payroll day arrives": the request gave no time. A number, or a word
// for how often in any language, says there was one.
const SAYS_WHEN =
  /[\d\u0080-\uffff]|\b(every|each|per|first|last|next|daily|\w*weekly|monthly|yearly|once|twice|end of|cada|tod[ao]s?|diari\w*|semanal\w*|mensual\w*|mensal\w*|jede[nrsm]?|alle|\w*lich|chaque|tous|toutes|quotidien\w*|hebdomadaire\w*|mensuel\w*|ogni|tutt[ie]|giornalier\w*|settimanal\w*|mensil\w*|elke?|iedere?|dagelijks\w*|wekelijks\w*|maandelijks\w*)\b/i;
export const untimed = (s) => {
  const at = schedule(s.trigger);
  return !at.period && !at.date && !at.why && !SAYS_WHEN.test(s.trigger);
};
// Why a line that starts the process on a schedule cannot be used, or null.
export function unreadable(s) {
  const at = schedule(s.trigger);
  return at.period || at.date || untimed(s)
    ? null
    : `line ${s.n} "${s.src}": ${at.why ?? 'no schedule in it that can be read'}. Say it in English in this line, such as "every day at 08:00", "every Monday to Friday at 08:00", "every 2 weeks on Friday", "on the 1st of every month at 06:00" or a date as YYYY-MM-DD; when the request gives no time, leave the time out`;
}

// The start's ISO-8601 repeating interval, from the first matching day at the stated time (UTC), or { date } for one that runs once.
// What was read loosely, and the time zone, are added to `times` so the user checks them.
export function cycle(sch, start, times) {
  if (sch.date) {
    if (!sch.utc && !/[+-]\d{2}:\d{2}$/.test(sch.date)) times.push(`"${start}" runs once, at ${sch.date}`);
    return { date: sch.date };
  }
  const said = [];
  if (!sch.ok) {
    const m = /^P(T?)(\d+)([SMHDW])$/.exec(sch.period),
      u = { S: 'second', M: m[1] ? 'minute' : 'month', H: 'hour', D: 'day', W: 'week' }[m[3]];
    said.push(`runs every ${m[2] === '1' ? u : `${m[2]} ${u}s`}`);
  }
  let out = `R/${sch.period}`;
  if (sch.time || sch.weekday != null || sch.monthDay != null) {
    const time = sch.time ?? '00:00',
      d = new Date();
    d.setUTCHours(0, 0, 0, 0);
    if (sch.weekday != null) d.setUTCDate(d.getUTCDate() + ((sch.weekday - d.getUTCDay() + 7) % 7));
    if (sch.monthDay != null) {
      // the next month it falls in, and has that day
      const fits = (m) => (sch.month != null ? m === sch.month : sch.period !== 'P3M' || m % 3 === 0),
        today = d.getUTCDate();
      let m = d.getUTCMonth() + (today > sch.monthDay ? 1 : 0);
      d.setUTCDate(1);
      for (; ; m++) {
        d.setUTCFullYear(new Date().getUTCFullYear(), m, 1);
        const last = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
        if (fits(d.getUTCMonth()) && last >= sch.monthDay) break;
      }
      d.setUTCDate(sch.monthDay);
    }
    if (!sch.utc) said.push(`at ${time} UTC`);
    out = `R/${d.toISOString().slice(0, 10)}T${time}:00Z/${sch.period}`;
  }
  if (said.length) times.push(`"${start}" ${said.join(', ')}`);
  return out;
}
