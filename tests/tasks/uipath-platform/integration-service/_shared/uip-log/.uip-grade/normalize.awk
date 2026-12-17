# Rewrites each line of .uip-cmdlog (one uip run, arguments joined by spaces)
# as "uip <positionals> :: <options>". Global options before "is" move to the
# option part, so "uip --output json is connections create --help" becomes
# "uip is connections create :: --output json --help". An option takes the next
# word as its value unless it has "=", is a known flag, or the next word starts
# with "-". --config takes every following KEY=VALUE word.
BEGIN {
  split("--all-folders --byoa --force-refresh --no-browser --no-wait --refresh --help -h --version -v --yes -y", f, " ")
  for (i in f) flag[f[i]] = 1
}
$1 == "uip" {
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
