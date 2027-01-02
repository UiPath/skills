<!--skill-flavor:extract-wait:start-->
`inputs extract` waits up to 30 minutes for a run by default (`--timeout`). This host runs no command in the background and stops any command after at most 30 minutes, so pass `--timeout 1700`: the command then stops first and prints the RunId to read back.
<!--skill-flavor:extract-wait:end-->
