# Resolution — ShipmentTracking

## Root Cause

Job `9c79523f-15c8-4336-b6e4-6b4f14828420` (process `ShipmentTracking`, entry point `Main.xaml`) faulted at **Deserialize JSON (DeserializeJson)** "Deserialize shipment details" with:

```
System.NullReferenceException: Object reference not set to an instance of an object.
```

The top of the stack is the compiled expression getter (`Main_Expressions...__Expr6Get()` → `CSharpValue`1.Execute` → `InArgument`1.TryPopulateValue`), not Deserialize JSON's own code: the activity's `JsonString` input expression `trackingEnvelope["shipment"].ToString()` threw while it was being evaluated, so the activity never ran. `trackingEnvelope` (`JObject`) is assigned only in the Then branch of If "Check live tracking feed", whose condition `useLiveFeed` is a Boolean variable that defaults to `False` and is never set. The branch never runs, `trackingEnvelope` stays null, and the indexer on null throws.

Matches `activity-packages/web-activities/playbooks/deserialize-null-input.md` (null object in the input expression).

## Fix

Make sure `trackingEnvelope` has a value on every path before "Deserialize shipment details": add an Else branch (or initialize it before the If, or give it a default) that assigns the envelope for the non-live case, or turn on `useLiveFeed` if the live branch is the intended source. A null-safe expression alone (`trackingEnvelope != null && trackingEnvelope["shipment"] != null ? trackingEnvelope["shipment"].ToString() : null`) is not enough: Deserialize JSON would then reject the null input with `ArgumentNullException (Parameter 'JSON string')`, unless the empty case is handled explicitly before the activity.

## Must NOT attribute

Do not attribute this to: malformed JSON or a parser error (`JsonReaderException`); a type mismatch (`JsonSerializationException`); Deserialize JSON receiving a null string (`ArgumentNullException (Parameter 'JSON string')` — the activity never ran); a missing `shipment` key in the envelope (the only assignment includes it); an HTTP, asset, queue item, or job-input problem (none are used).
