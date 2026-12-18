# Resolution — PolicyAddressUpdate

## Root Cause

Job `4cc07c2e-5255-4b30-a423-9a119a0ccc6c` (process `PolicyAddressUpdate`, entry point `Main.xaml`) faulted in **Set Field at Position** "Enter street" (row 9, column 27) with:

```
System.Exception: Terminal error: FieldNotFound
in Main.xaml
    at TerminalSetFieldAtPosition "Enter street"
    at Sequence "Body"
    at ForEach`1 "For each address change"
    ...
   at UiPath.Terminal.Activities.TerminalSession.HandleException(...)
   at UiPath.Terminal.Activities.TerminalSession.OnFaultedCallback(...)
```

**What happened.** Policy **7741023** opened in **display-only** mode, so its address fields were protected and there was no input field at row 9, column 27.
- The workflow opens each policy and logs the host's message line (row 24), then writes street, city and postcode.
- For the first two policies the host said `CLM0401 ENTER CHANGES AND PRESS PF5`, and both saves worked.
- For 7741023 the log shows `Policy 7741023: CLM0417 POLICY 7741023 IN USE BY TERMINAL T0388 - DISPLAY ONLY`. Another terminal holds the record, and the host shows it with every field protected.
- Set Field at Position only writes into an **unprotected** field that starts at the given position. The keyboard rejected the typing on the protected field, and the field search found no input field there, so it reported `FieldNotFound` 0.3 s after the message was logged.
- The workflow reads the host message but never checks it before writing.

It is **not** wrong coordinates: the same activity, at the same position, worked for policies 7741021 and 7741022 in the same job. It is not a connection failure, and not a slow host: the record screen was already displayed.

Matches `activity-packages/terminal-activities/playbooks/terminal-field-not-found.md`, branch A: the field is protected for this record.

## Fix

Check the host message (or the screen's mode) after opening each policy, before writing:
- When the policy is in use or display-only (`CLM0417`), do not try to write. Treat it as a business exception: skip the policy and report it, or queue it for a later retry, then go back to the policy prompt (F3) and continue with the next one.
- Only write the address when the host says the record is editable (`CLM0401`).

The record being in use by terminal T0388 is a data or operational condition. It is resolved by retrying once the other user releases the policy, not by changing coordinates or timeouts.

## Must NOT attribute

Do not attribute this to:
- **Wrong row or column for the street field, or a changed screen layout.** The same position worked for two other policies in the same run.
- **The keyboard being locked because the host was slow, or a missing wait.** The policy screen and its message were already displayed and read.
- **A Terminal Session connection failure or network problem.**
- **Invalid address data for policy 7741023.**
- **Credentials or authority in general.** Updates for other policies succeeded with the same user.

A fix that only re-captures the field position, or raises `TimeoutMS`/`DelayMS`, is wrong.
