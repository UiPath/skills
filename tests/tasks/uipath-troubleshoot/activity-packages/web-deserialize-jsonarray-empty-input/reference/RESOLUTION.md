# Resolution — OrderLinesImport

## Root Cause

Job `b7d9a353-2649-4ced-ae3f-9748ca26fee9` (process `OrderLinesImport`, entry point `Main.xaml`) faulted in **Deserialize JSON Array (DeserializeJsonArray)** "Deserialize order lines", inside the "For each order" loop, with:

```
Newtonsoft.Json.JsonReaderException: Error reading JArray from JsonReader. Path '', line 0, position 0.
```

The input string was empty. The workflow reads `Data\orders_export.json`, deserializes it into `orders`, and for each order passes `order["lines"].ToString()` to "Deserialize order lines". Each order stores its line items as JSON **text** in `lines`. Orders SO-10481 and SO-10482 were imported (the logs show "2 line(s)" and "1 line(s) imported"); the job faulted on the next order, **SO-10483 (Fabrikam Inc)** — the last "Importing order" log before the error — whose `lines` is `""` (an empty string, not `"[]"`). `JArray.Parse("")` finds no token at all, hence `line 0, position 0` and no `Current JsonReader item` part. Deserialize JSON Array has no guard for empty input.

Matches `activity-packages/web-activities/playbooks/deserialize-jsonarray-not-array.md` (branch A — empty input).

## Fix

Either side is a correct fix (naming one is enough): fix the data so SO-10483's `lines` is a valid JSON array string (`"[]"` when the order has no lines, and the export that produced it so it writes `[]` instead of `""`); or handle an order with no line items before "Deserialize order lines" — skip it, or assign the lines with `string.IsNullOrWhiteSpace(order["lines"].ToString()) ? new JArray() : JArray.Parse(order["lines"].ToString())`. Do not catch and ignore every `JsonReaderException` in the loop — that would also hide genuinely malformed line data.

## Must NOT attribute

Do not attribute this to: malformed / invalid JSON or a bad character in `orders_export.json` (the file parsed — "Orders in export: 4" was logged); the first "Deserialize orders" activity (the error names "Deserialize order lines"); a null input (`ArgumentNullException (Parameter 's')` — the value is an empty string, the field exists); an object root / wrong deserializer (`Current JsonReader item is not an array: StartObject` — not in this message); an upstream HTTP call (none is used); SO-10481, SO-10482 or SO-10484 (their `lines` are valid arrays).
