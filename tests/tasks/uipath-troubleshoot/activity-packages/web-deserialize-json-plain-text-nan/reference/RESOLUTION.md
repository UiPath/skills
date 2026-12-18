# Resolution — InvoiceStatusCheck

## Root Cause

Job `1f624cf3-5b0c-4a1e-943a-079dc1c766ec` (process `InvoiceStatusCheck`, entry point `Main.xaml`) faulted in **Deserialize JSON (DeserializeJson)** "Deserialize invoice status" with:

```
Newtonsoft.Json.JsonReaderException: Error parsing NaN value. Path '', line 1, position 1.
```

The input `statusResponse` comes from Read Text File "Read invoice status response" on `Data\invoice_status.txt`, which contains the plain text `No records found` — a "no data" message, not JSON. Newtonsoft reads a leading `N` as the start of the `NaN` literal and fails at position 1. The parser fault is a symptom of the producer returning text instead of JSON.

Matches `activity-packages/web-activities/playbooks/deserialize-malformed-input.md` (plain text starting with `N`).

## Fix

Make the producer of `invoice_status.txt` write JSON in every case (e.g. a `{"status": ...}` object, or an explicit JSON value for "no records"), or check for the no-data message before Deserialize JSON and handle the no-records path explicitly instead of parsing it.

## Must NOT attribute

Do not attribute this to: an upstream HTTP call or HTML error page (there is no HTTP activity; the input is a file); a `NaN` number inside otherwise valid JSON (the text is not JSON at all); a null or empty input (`ArgumentNullException`); a type mismatch or wrong output type (`JsonSerializationException`); a byte-order mark or encoding problem (the first byte is `N`); a missing file (Read Text File succeeded).
