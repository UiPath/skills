# Extract document value forms

How each annotation value is written, by its field's type. The node's extractor (ZeroShot) is told these rules and its output is put into these forms, and an annotation is scored against that output, so a right reading in the wrong form scores as wrong. Every rule about a value's form lives in this file: change a rule here, nowhere else.

Quoted rules are ZeroShot's prompt text, word for word, from idp-workflows `src/pipelines/common/extraction/field_formats.py` and `extraction/zero_shot/zero_shot_extraction.py`. When the extractor's text changes, update the quote and the form below it together.

## Find a field's type

Read it from the field in `schema.json`'s `outputSchema`, in this order:

1. `format`: `verbatim`, `decimal`, `monetary`, `timestamp`, `date` or `date-time`.
2. `enum`, or `anyOf` of one-value `enum`s: a choice. `synonyms`, when present, maps an option to other words a document may print for it.
3. `type`: `boolean`, `integer` or `number`.
4. Anything else is text.

The field's `description` is its instructions, and `schema.json`'s `prompt` is the node's prompt, which the extractor is given as "User instructions (authoritative)". Where either disagrees with a rule in this file, follow it.

## Rules for every value

The extractor is told:

> Do not infer, calculate, combine, or default a value unless the user prompt or field description explicitly requests it. For an explicitly requested derivation, derive only from supplied document content and use an empty verbatim string.

It is also told to set a field the document does not state to null. In an annotation, an absent value is `null`.

## Forms by type

### `verbatim`

> Extract the text exactly as it appears in the document (verbatim).

Write the text as printed: same spelling, case and punctuation. Do not correct it.

### `decimal`

> Write the number exactly as the document prints it: keep every decimal place, add none, and drop digit grouping. If the document shows '12', write '12'; if it shows '10.00', write '10.00', not '10'.

Write digits with `.` as the decimal separator and no grouping, whatever the document prints: `1.939,82` is `1939.82`, `1,200` is `1200`. Keep a minus sign.

### `monetary`

> Output as '<amount> <ISO 4217 currency code>' (e.g. '2300.68 USD', '30000 USD', or '191.00 GBP'), without currency symbols or digit grouping. Preserve the amount exactly as written in the document: never remove or add decimal places or trailing zeros — if the document shows '1.00', output '1.00', not '1'; if it shows '10.50', output '10.50', not '10.5'; if it shows '30,000', output '30000', not '30000.00'. Never output a currency symbol.

Write `<AMOUNT> <CODE>`: the amount as for `decimal`, one space, then a three-letter ISO 4217 code. Never a symbol, never the amount alone. Find the code in this order; a higher rule beats a lower one:

1. A currency code printed with the amount itself.
2. A currency or symbol mapping in this field's instructions, another field's instructions, or the node's prompt.
3. The document's currency, settled once per document: named outright, or, when no currency is named, implied by the country the parties' addresses place the document in. A `$` on a Canadian invoice is `CAD`.
4. The symbol printed with the amount: `$` is `USD`, `£` is `GBP`, `€` is `EUR`, `¥` is `JPY`.
5. `USD`, when nothing indicates the currency. Record a judgement call.

This is the order ZeroShot applies: it reads the document's currency before extracting, and ranks only printed codes and the user's instructions above it.

### Dates: `timestamp`, `date`, `date-time`

`timestamp`:

> Write the date as ISO 8601. Use 'X' for any component the document does not state, for example '2024-XX-XX'. When a written date is ambiguous, read two-part dates as month/year and three-part dates as day/month/year.

`date`:

> Write the date as YYYY-MM-DD, with no time of day. Give a value only when the document states or implies the whole date, its day, month and year. When the written date leaves out its year, infer the year for that date from other information in the document. Otherwise leave it null. When a written date is ambiguous, read three-part dates as day/month/year.

`date-time` has no rule of its own.

| Format | Whole date | Date with a printed time | Partial date |
|---|---|---|---|
| `timestamp` | `<YEAR>-<MONTH>-<DAY>` | `<YEAR>-<MONTH>-<DAY>T<HH>:<MM>:<SS>` | `X` for each missing part: `<YEAR>-<MONTH>-XX`, `<YEAR>-XX-XX` |
| `date` | `<YEAR>-<MONTH>-<DAY>` | The date only | `null`, unless the year is missing and the document implies it |
| `date-time` | `<YEAR>-<MONTH>-<DAY>` | `<YEAR>-<MONTH>-<DAY>T<HH>:<MM>:<SS>` | `null` |

- Always write ISO, never the printed form. ZeroShot writes every whole date as ISO with a `T00:00:00Z` time when none was printed; a date written without a time is scored as that day at any time, so `<YEAR>-<MONTH>-<DAY>` matches it.
- Write a time only when the document prints one, as printed, with an offset only when one is printed. Times are compared exactly, and offsets are not converted.
- A partial date matches only the same partial date: `<YEAR>-<MONTH>-XX` never matches a whole date.
- **A date means what the document means.** The extractor is told to read an ambiguous three-part date as day, month, year. Ground truth is the date the document states: on a document that writes month first, such as a US paystub, the first number is the month. Decide the order once per document, from a date that settles it (a day above 12) or from the country, and record a judgement call when nothing settles it.

### Choice

Write one of the field's options exactly as listed: same spelling and case. When the document prints a word that `synonyms` lists for an option, write the option. When no option fits what the document states, write `null` and record a judgement call.

### `boolean`, `integer`, `number`

A boolean is `true` or `false`, a JSON boolean. An integer or a number is a JSON number, without quotes, grouping or unit, and within the field's `minimum` and `maximum` when it declares them.

### Text

Any other field: the value as the document states it, with single spaces and no line breaks.

## Check every value

Before the checks in the annotation guide, go through every filled value of every document in scope against its field's type:

1. **Decimal separator.** No amount, decimal or monetary value holds `,` as a decimal separator or digit grouping. A `,` followed by other than exactly three digits is a decimal comma: `1939,82` is `1939.82`.
2. **Currency.** Every monetary value ends in a space and a three-letter ISO 4217 code, and holds no symbol.
3. **Dates.** Every date is ISO, in its format's row of the table above. No printed form remains (`<DAY>.<MONTH>.<YEAR>`, `<MONTH>/<DAY>/<YEAR>`, a month name). Its day and month follow the order you settled for the document.
4. **Choices.** Every choice value is one of the field's options, exactly as listed.
5. **Types.** Booleans are `true` or `false`, numbers are JSON numbers within their bounds, text has no line break.

Fix each value that fails from the document. A value you cannot put into its form is a judgement call: report it.
