#!/bin/sh
# TEST ONLY, not for main: the real uip, plus the `registry catalog` command of UiPath/cli#8232. It also notes the id of
# each solution an upload created, so the experiment's post_run deletes those and nothing that was there before, and when
# each call began, how long it took and how it ended, with the words of its command.
real="${REAL_UIP:-/opt/real-uip/uip}"
began="$(date +%s%3N)"
words=""
for a in "$@"; do
  case "$a" in -*|*[!a-z-]*) break ;; esac
  words="$words $a"
done
note() { printf '%s %s %s%s\n' "$began" "$(( $(date +%s%3N) - began ))" "$1" "$words" >> "${UIP_TIMES:-/tmp/uip-times}" 2>/dev/null; }
case " $* " in
  *" --help "*|*" -h "*) ;;
  *" maestro bpmn registry catalog "*) node /opt/element-list/element-list.mjs "$@"; code=$?; note "$code"; exit "$code" ;;
  *" solution upload "*)
    out="$("$real" "$@")"; code=$?
    printf '%s\n' "$out"
    printf '%s\n' "$out" | jq -r 'select(.Data.Action? == "Imported") | .Data.SolutionId // empty' 2>/dev/null >> "${CREATED_SOLUTIONS:-/tmp/created-solutions}"
    note "$code"; exit "$code" ;;
esac
# Stands in for a CLI with UiPath/builder-sdk#2614: connections can be read again.
export FLOW_SDK_UIP_HOST=0
exec 3<&0  # a command in the background would read nothing
"$real" "$@" <&3 3<&- & pid=$!
trap 'kill "$pid" 2>/dev/null; note 143; exit 143' TERM INT HUP
wait "$pid"; code=$?
note "$code"
exit "$code"
