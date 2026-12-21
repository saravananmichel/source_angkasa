#!/usr/bin/env sh
set -eu
image="${1:?image name required}"
container="$(docker run --rm -d "$image")"
trap 'docker stop "$container" >/dev/null 2>&1 || true' EXIT INT TERM
docker exec "$container" nginx -t
i=0
until docker exec "$container" wget -qO- http://127.0.0.1:8080/healthz | grep -q '^OK$'; do
  i=$((i+1))
  if [ "$i" -ge 15 ]; then
    docker logs "$container"
    exit 1
  fi
  sleep 1
done
docker exec "$container" wget -qO- http://127.0.0.1:8080/ | grep -q 'ANGKASA Membership 360'
docker exec "$container" wget -qO- http://127.0.0.1:8080/app.js | grep -q 'function render'
docker exec "$container" wget -q -O /dev/null http://127.0.0.1:8080/logo.webp
docker exec "$container" wget -q -O /dev/null http://127.0.0.1:8080/sample-1.png
echo "Cloud Run demo container smoke checks passed."
