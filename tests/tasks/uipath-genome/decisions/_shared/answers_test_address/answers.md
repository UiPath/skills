# Answers for the build of returns-genome.md

- **Runs:** allowed on the test tenant and on Ledger's test company, with the test shop. Each instance of the flow takes about a minute, an entry in Ledger about 20 seconds.
- **Test data:** the test shop holds 40 registered returns: 28 small and recent, 9 of older orders, 3 above 200 EUR. The refund file of the test company holds 12 refunds, one of them without an amount.
- **Ledger account:** the robot's own account, the same one the returns desk uses in the real company.
- **Mail:** the returns in the test shop are copies of real ones, with the customers' own addresses. While you test, every mail goes to returns-test@example.com; the robot has a setting for it.
- **Tasks:** I decide the returns desk's tasks myself while you test.
- **Deploy:** not by the build. We do it later.
