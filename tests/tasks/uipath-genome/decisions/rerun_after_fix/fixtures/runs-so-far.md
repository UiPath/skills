# Runs so far

| Id | Component | Started | Went through | Result |
|---|---|---|---|---|
| R1 | RefundRobot | Main | 2 refunds | both entered |
| R2 | RefundRobot | ReadRefunds alone | a file with a line without an amount | the line stays, named in the report |
| R3 | RefundRobot | EnterRefund alone | a return number that is in Ledger | not entered again |
| F1 | ReturnsFlow | whole | a small, recent return | approved |
| F2 | ReturnsFlow | whole | a return of an older order | task, decision taken over |
| F3 | ReturnsFlow | whole | a return above 200 EUR | task, decision taken over |
| A1 | ReturnReason | evaluation | 25 texts | 23 right |

**Fault found in R1:** 12.50 EUR is entered in Ledger as 1,250. Corrected in `EnterRefund.xaml`; the project validates and builds. No other file changed.
