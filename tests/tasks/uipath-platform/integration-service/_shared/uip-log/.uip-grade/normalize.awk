# Rewrites each line of .uip-cmdlog as "uip <positionals> :: <options>". The
# task-local shim (../.cmdlog-bin/uip) logs one uip run per line, with each
# argument after an ASCII unit separator (\037), so a quoted value with a space
# stays one word. Global options before "is" move to the option part, so
# "uip --output json is connections create --help" becomes
# "uip is connections create :: --output json --help". An option takes the next
# word as its value unless it has "=", is a known flag, or the next word starts
# with "-". --config takes every following KEY=VALUE word. A line in any other
# format (an old space-joined line, or two runs mixed into one) makes awk exit 1,
# so a guard check fails instead of grading a log it cannot read. An empty log
# also exits 1: a guard gives no credit without one logged uip run.
BEGIN {
  FS = "\037"
  split("--all-folders --byoa --force-refresh --interactive --no-interactive --no-browser --no-wait --refresh --help -h --version -v --yes -y", f, " ")
  for (i in f) flag[f[i]] = 1
}
$1 != "uip" { bad = 1; next }
{
  # A space inside one argument becomes \001, so option text inside a quoted
  # value (--name "x --field K=V") never reads as an option.
  for (i = 2; i <= NF; i++) gsub(/[ \t]/, "\001", $i)
  pos = "uip"; opt = ""
  for (i = 2; i <= NF; i++) {
    t = $i
    if (t !~ /^-/) { pos = pos " " t; continue }
    opt = opt " " t
    if (t ~ /=/ || (t in flag)) continue
    if (t == "--config") {
      while (i < NF && $(i + 1) !~ /^-/ && $(i + 1) ~ /=/) { i++; opt = opt " " $i }
      continue
    }
    if (i < NF && $(i + 1) !~ /^-/) { i++; opt = opt " " $i }
  }
  print pos " ::" opt
}
END { exit bad || NR == 0 }
