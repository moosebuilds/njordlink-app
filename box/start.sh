#!/bin/sh
# Lay the pretend wires and plugs, then start Viam's program as a real box does.
if [ ! -s /box-keys/viam.json ]; then
  echo "This box has no key yet. Run: docker compose run --rm tools setup" >&2
  exit 1
fi

# The picked connectors that have a plug of their own, one "id port" a line. No picks file means none.
plugs=$(python3 - <<'PY'
import json, re, sys
from pathlib import Path
try:
    picks = Path("/box-keys/picks.json")
    ids = json.loads(picks.read_text(encoding="utf-8"))["connectors"] if picks.exists() else []
    if not isinstance(ids, list):
        raise ValueError("connectors isn't a list")
    for one in ids:
        if not re.fullmatch("[a-z0-9][a-z0-9_-]*", one):
            raise ValueError("%r isn't a connector" % one)
        port = json.loads(Path("/box/connectors", one, "connector.json").read_text(encoding="utf-8"))["port"]
        if port is not None and not re.fullmatch(r"/dev/\w+|(127\.0\.0\.1|localhost):\d{1,5}", port):
            raise ValueError("%s has no proper port" % one)
        if port:
            print(one, port)
except Exception as problem:
    sys.exit("The list of what's picked can't be read, so the box won't guess: %s: %s\n"
             "Run setup again, with --with and the connectors you want." % (type(problem).__name__, problem))
PY
) || exit 1

# No wires, no box: a box that carried on alone would keep handing out its last figures. The same goes for each plug.
trap 'exit 1' TERM
play() {
  what=$1; shift
  "$@"
  echo "$what stopped, so the box is stopping too." >&2
  # More than once, because Viam's program can't hear it while it's starting.
  while kill $$ 2>/dev/null; do sleep 5; done
}
play "The pretend wires" python3 -u /box/wires.py &
while read -r id port; do
  [ -z "$id" ] || play "The pretend $id" python3 -u "/box/connectors/$id/pretend.py" --port "$port" &
done <<EOF
$plugs
EOF
sleep 1
exec viam-server -config /box-keys/viam.json
