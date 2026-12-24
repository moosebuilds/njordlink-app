#!/bin/sh
# Viam starts this. The first time, it fetches what main.py needs, so the box has to be online then.
cd "$(dirname "$0")" || exit 1
kit="${VIAM_MODULE_DATA:-$PWD}/kit"
if ! cmp -s requirements.txt "$kit/requirements.txt"; then
  python3 -m venv --clear "$kit" && "$kit/bin/pip" install --quiet -r requirements.txt \
    && cp requirements.txt "$kit/requirements.txt" || exit 1
fi
exec "$kit/bin/python" main.py "$@"
