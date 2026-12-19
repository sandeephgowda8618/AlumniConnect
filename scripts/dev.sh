#!/usr/bin/env bash
# Runs the whole application on a Mac without Docker: scripts/dev.sh start | stop | status
# "start stores" runs only MySQL and Neo4j, for example to upgrade the database first.
#
# Uses backend/.env, overridden by ~/.alumniconnect/dev.env when that file exists.
# Neo4j is expected in ~/.alumniconnect/neo4j. If ~/.alumniconnect/mysql exists, that
# project-only MySQL (port 33070) is started too; otherwise your own server must be running.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOME_DIR="$HOME/.alumniconnect"
RUN="$HOME_DIR/run"
NEO4J="${NEO4J_HOME_DIR:-$HOME_DIR/neo4j}"
PYTHON="$ROOT/backend/.venv/bin/python"
MYSQL_BIN="${MYSQL_BIN:-/opt/homebrew/opt/mysql/bin}"
mkdir -p "$RUN"
if [ -f "$HOME_DIR/dev.env" ]; then . "$HOME_DIR/dev.env"; fi

alive() { [ -f "$RUN/$1.pid" ] && kill -0 "$(cat "$RUN/$1.pid")" 2>/dev/null; }
answers() { curl -sf -o /dev/null --max-time 5 "$1"; }
listening() { nc -z 127.0.0.1 "$1" 2>/dev/null; }

wait_for() { # name, seconds, command...
  local name=$1 left=$2; shift 2
  until "$@"; do
    left=$((left - 1))
    if [ "$left" -le 0 ]; then echo "  $name did not start. See $RUN/$name.log"; exit 1; fi
    sleep 1
  done
  echo "  $name is running"
}

launch() { # name, port or -, directory, command...
  local name=$1 port=$2 dir=$3; shift 3
  if alive "$name"; then return; fi
  if [ "$port" != - ] && listening "$port"; then
    echo "  Port $port is already used by another program, so $name was not started"; exit 1
  fi
  (cd "$dir" && exec nohup "$@" >"$RUN/$name.log" 2>&1 </dev/null) &
  echo $! >"$RUN/$name.pid"
}

start() {
  if [ -d "$HOME_DIR/mysql" ] && ! listening 33070; then
    nohup "$MYSQL_BIN/mysqld" --no-defaults --datadir="$HOME_DIR/mysql" --port=33070 \
      --bind-address=127.0.0.1 --socket="$HOME_DIR/mysql.sock" --mysqlx=OFF --log-bin-trust-function-creators=1 \
      --pid-file="$HOME_DIR/mysql.pid" --log-error="$RUN/mysql.log" >/dev/null 2>&1 </dev/null &
    wait_for mysql 40 listening 33070
  fi
  listening 6379 || { echo "  Redis is not running. Start it with: brew services start redis"; exit 1; }
  if ! listening 7687; then
    "$NEO4J/bin/neo4j" start >"$RUN/neo4j.log" 2>&1
    wait_for neo4j 60 listening 7687
  fi
  if [ "${1:-}" = stores ]; then return; fi
  (cd "$ROOT/backend" && "$PYTHON" -m app.db.migrate --check >/dev/null 2>&1) || {
    echo "  The database needs an upgrade. Back it up, then in backend/ run: python -m app.db.migrate"; exit 1
  }
  launch backend 8000 "$ROOT/backend" "$PYTHON" -m uvicorn app.main:app --port 8000
  launch worker - "$ROOT/backend" "$PYTHON" -m app.workers.outbox_worker
  launch frontend 3000 "$ROOT/frontend" node_modules/.bin/next dev --port 3000
  wait_for backend 40 answers http://127.0.0.1:8000/health/ready
  wait_for frontend 60 answers http://127.0.0.1:3000/login
  status
}

stop_pid() { # name, pid: ask it to exit, then wait so a restart cannot collide with it
  local left=60
  kill "$2" 2>/dev/null || return 0
  while kill -0 "$2" 2>/dev/null; do
    left=$((left - 1))
    if [ "$left" -le 0 ]; then echo "  $1 (process $2) is still shutting down"; return 0; fi
    sleep 0.5
  done
  echo "  $1 stopped"
}

stop() {
  for name in frontend worker backend; do
    if alive "$name"; then stop_pid "$name" "$(cat "$RUN/$name.pid")"; fi
    rm -f "$RUN/$name.pid"
  done
  if [ -x "$NEO4J/bin/neo4j" ] && listening 7687; then
    "$NEO4J/bin/neo4j" stop >/dev/null 2>&1 && echo "  neo4j stopped"
  fi
  if [ -f "$HOME_DIR/mysql.pid" ]; then stop_pid "project mysql" "$(cat "$HOME_DIR/mysql.pid")"; fi
  echo "  Redis was left running because other programs may use it"
}

status() {
  for item in "redis 6379" "neo4j 7687" "backend 8000" "frontend 3000"; do
    set -- $item
    if listening "$2"; then echo "  up    $1 (port $2)"; else echo "  down  $1 (port $2)"; fi
  done
  if alive worker; then echo "  up    worker"; else echo "  down  worker"; fi
  echo "  API health: $(curl -s --max-time 5 http://127.0.0.1:8000/health/ready || echo unavailable)"
  echo "  Open http://localhost:3000 (API docs: http://localhost:8000/docs)"
}

case "${1:-}" in
  start | stop | status) "$@" ;;
  *) echo "Usage: scripts/dev.sh start | stop | status"; exit 2 ;;
esac
