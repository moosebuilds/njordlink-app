#!/bin/sh
# Viam starts the reader with this. The first start fetches what it needs, so the box has to be online for that one.
set -e
here=$(cd "$(dirname "$0")" && pwd)
python="${VIAM_MODULE_DATA:-$here}/python"
if ! cmp -s "$here/requirements.txt" "$python/fetched.txt"; then
  python3 -m venv --clear "$python" >&2
  "$python/bin/pip" install --quiet --disable-pip-version-check -r "$here/requirements.txt" >&2
  cp "$here/requirements.txt" "$python/fetched.txt"
fi
exec "$python/bin/python" "$here/main.py" "$@"
