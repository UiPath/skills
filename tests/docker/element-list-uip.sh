#!/bin/sh
# TEST ONLY, not for main: the real uip, plus the `registry catalog` command of UiPath/cli#8232. It also notes the id of
# each solution an upload created, so the experiment's post_run deletes those and nothing that was there before.
real="${REAL_UIP:-/opt/real-uip/uip}"
case " $* " in
  *" --help "*|*" -h "*) ;;
  *" maestro bpmn registry catalog "*) exec node /opt/element-list/element-list.mjs "$@" ;;
  *" solution upload "*)
    out="$("$real" "$@")"; code=$?
    printf '%s\n' "$out"
    printf '%s\n' "$out" | jq -r 'select(.Data.Action? == "Imported") | .Data.SolutionId // empty' 2>/dev/null >> "${CREATED_SOLUTIONS:-/tmp/created-solutions}"
    exit "$code" ;;
esac
# Stands in for a CLI with UiPath/builder-sdk#2614: values are looked up by name again.
export FLOW_SDK_UIP_HOST=0
exec "$real" "$@"
