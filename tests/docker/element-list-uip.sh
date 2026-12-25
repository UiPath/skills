#!/bin/sh
# TEST ONLY, not for main: the real uip, plus the `registry catalog` command of UiPath/cli#8232.
case " $* " in
  *" --help "*|*" -h "*) ;;
  *" maestro bpmn registry catalog "*) exec node /opt/element-list/element-list.mjs "$@" ;;
esac
exec "${REAL_UIP:-/opt/real-uip/uip}" "$@"
