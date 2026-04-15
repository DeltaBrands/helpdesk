#!/usr/bin/env bash
# ============================================================================
# Delta Brands Helpdesk — Extended Health Check (both stacks)
# ============================================================================
# Checks container status, HTTP ping, DB, Redis, per-app DocType probes,
# disk usage, RQ queue depth, scheduler status, recent errors — for both
# the original (frappe-*) and full (frappe-full-*) stacks.
#
# Usage:
#   ./deployment/scripts/health-check-full.sh                 # both stacks, colored
#   ./deployment/scripts/health-check-full.sh --stack full    # full stack only
#   ./deployment/scripts/health-check-full.sh --json          # JSON to stdout
#   NO_COLOR=1 ./deployment/scripts/health-check-full.sh      # no colors
#
# Exit code: 0 if no FAIL, 1 otherwise. Warnings do not fail.
# ============================================================================

set -o pipefail

# ---------------- Configuration ----------------

STACK_FILTER="both"       # both | original | full
OUTPUT_MODE="text"        # text | json
VERBOSE="${VERBOSE:-0}"

ORIGINAL_SITE="${ORIGINAL_SITE:-helpdesk.deltabrands.internal}"
ORIGINAL_URL="${ORIGINAL_URL:-https://helpdesk.deltabrands.internal}"
FULL_SITE="${FULL_SITE:-delta.internal}"
FULL_URL="${FULL_URL:-https://delta.internal:8443}"

DISK_WARN_PCT=80
DISK_FAIL_PCT=95
QUEUE_WARN=1000
QUEUE_FAIL=5000
LOG_ERROR_WARN=10

# ---------------- Arg parsing ----------------
while [[ $# -gt 0 ]]; do
  case "$1" in
    --stack) STACK_FILTER="$2"; shift 2;;
    --stack=*) STACK_FILTER="${1#*=}"; shift;;
    --json) OUTPUT_MODE="json"; shift;;
    --verbose|-v) VERBOSE=1; shift;;
    -h|--help)
      sed -n '2,20p' "$0"; exit 0;;
    *) echo "Unknown arg: $1" >&2; exit 2;;
  esac
done

# ---------------- Colors ----------------
if [[ -z "${NO_COLOR:-}" && "$OUTPUT_MODE" == "text" && -t 1 ]]; then
  C_GREEN="\033[32m"; C_YELLOW="\033[33m"; C_RED="\033[31m"
  C_BOLD="\033[1m"; C_RESET="\033[0m"
else
  C_GREEN=""; C_YELLOW=""; C_RED=""; C_BOLD=""; C_RESET=""
fi

# ---------------- Tally ----------------
declare -i PASS_COUNT=0 WARN_COUNT=0 FAIL_COUNT=0 TOTAL=0
RESULTS_JSON="[]"

_record() {
  local status="$1" name="$2" msg="$3"
  TOTAL=$((TOTAL + 1))
  case "$status" in
    PASS) PASS_COUNT=$((PASS_COUNT + 1));;
    WARN) WARN_COUNT=$((WARN_COUNT + 1));;
    FAIL) FAIL_COUNT=$((FAIL_COUNT + 1));;
  esac
  if [[ "$OUTPUT_MODE" == "text" ]]; then
    local color="$C_GREEN"
    [[ "$status" == "WARN" ]] && color="$C_YELLOW"
    [[ "$status" == "FAIL" ]] && color="$C_RED"
    printf "  [${color}%-4s${C_RESET}] %-45s %s\n" "$status" "$name" "$msg"
  fi
  # Append to JSON
  local entry
  entry=$(printf '{"status":"%s","check":"%s","message":"%s"}' \
          "$status" "${name//\"/\\\"}" "${msg//\"/\\\"}")
  RESULTS_JSON=$(python3 -c "
import json, sys
arr=json.loads(sys.argv[1])
arr.append(json.loads(sys.argv[2]))
print(json.dumps(arr))" "$RESULTS_JSON" "$entry")
}

# ---------------- Helpers ----------------
_retry() {
  # _retry CMD ARGS...  — up to 3 attempts with 2s backoff
  local tries=0 max=3
  while (( tries < max )); do
    if "$@"; then return 0; fi
    tries=$((tries + 1))
    sleep 2
  done
  return 1
}

_check_container() {
  local name="$1"
  docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null | grep -q "true"
}

_check_http() {
  local url="$1"
  # -k: allow self-signed; -s: silent; -o /dev/null: discard body; -w: output code
  local code
  code=$(curl -sk -o /dev/null -w "%{http_code}" --max-time 10 "$url/api/method/ping" 2>/dev/null)
  [[ "$code" == "200" ]]
}

_check_redis() {
  local container="$1"
  # Accept either PONG (no auth) or NOAUTH (auth-enabled hardened Redis) —
  # both indicate the process is alive and responding.
  local out
  out=$(docker exec "$container" redis-cli ping 2>&1)
  [[ "$out" == *PONG* || "$out" == *NOAUTH* ]]
}

_check_mariadb() {
  local container="$1"
  docker exec "$container" mariadb-admin --silent ping 2>/dev/null
}

_doctype_probe() {
  local backend="$1" site="$2" app="$3" doctype="$4"
  # Query count; any error → FAIL. Count == 0 is OK (empty table).
  local out
  out=$(docker exec "$backend" bench --site "$site" mariadb \
        -e "SELECT COUNT(*) FROM \`tab${doctype}\`" 2>&1 | tail -1)
  if [[ "$out" =~ ^[0-9]+$ ]]; then
    _record "PASS" "[$app] DocType $doctype" "count=$out"
  else
    _record "FAIL" "[$app] DocType $doctype" "${out:0:100}"
  fi
}

_disk_check() {
  local backend="$1"
  local out pct size
  out=$(docker exec "$backend" df -h /home/frappe/frappe-bench 2>/dev/null | tail -1)
  pct=$(echo "$out" | awk '{print $5}' | tr -d '%')
  size=$(echo "$out" | awk '{print $3}')

  if ! [[ "$pct" =~ ^[0-9]+$ ]]; then
    _record "WARN" "[$backend] disk usage" "could not parse df output"
    return
  fi
  if (( pct >= DISK_FAIL_PCT )); then
    _record "FAIL" "[$backend] disk usage" "${pct}% used (${size})"
  elif (( pct >= DISK_WARN_PCT )); then
    _record "WARN" "[$backend] disk usage" "${pct}% used (${size})"
  else
    _record "PASS" "[$backend] disk usage" "${pct}% used (${size})"
  fi
}

_queue_depth() {
  local backend="$1" site="$2"
  local depth
  depth=$(docker exec "$backend" bench --site "$site" mariadb \
          -e "SELECT COUNT(*) FROM \`tabRQ Job\` WHERE status='queued'" 2>/dev/null | tail -1)
  if ! [[ "$depth" =~ ^[0-9]+$ ]]; then
    _record "WARN" "[$backend] queue depth" "could not query"
    return
  fi
  if (( depth >= QUEUE_FAIL )); then
    _record "FAIL" "[$backend] queue depth" "$depth queued"
  elif (( depth >= QUEUE_WARN )); then
    _record "WARN" "[$backend] queue depth" "$depth queued"
  else
    _record "PASS" "[$backend] queue depth" "$depth queued"
  fi
}

_scheduler_status() {
  local backend="$1" site="$2"
  local out
  out=$(docker exec "$backend" bench --site "$site" scheduler status 2>&1 | tr '\n' ' ')
  if echo "$out" | grep -qi "scheduler is enabled"; then
    _record "PASS" "[$backend] scheduler" "enabled"
  else
    _record "WARN" "[$backend] scheduler" "${out:0:80}"
  fi
}

_recent_errors() {
  local backend="$1"
  local log_path="/home/frappe/frappe-bench/logs/web.error.log"
  local count
  count=$(docker exec "$backend" bash -c \
    "[ -f $log_path ] && tail -200 $log_path | grep -cE 'ERROR|CRITICAL' || echo 0" \
    2>/dev/null | tail -1)
  if [[ "$count" =~ ^[0-9]+$ ]]; then
    if (( count >= LOG_ERROR_WARN )); then
      _record "WARN" "[$backend] recent errors" "$count in last 200 lines"
    else
      _record "PASS" "[$backend] recent errors" "$count"
    fi
  else
    _record "WARN" "[$backend] recent errors" "could not read log"
  fi
}

# ---------------- Stack checks ----------------

_check_stack_original() {
  [[ "$OUTPUT_MODE" == "text" ]] && echo -e "\n${C_BOLD}-- Original Stack (frappe-*) --${C_RESET}"

  # Containers
  local containers=(
    frappe-mariadb frappe-redis-cache frappe-redis-queue frappe-redis-socketio
    frappe-backend frappe-frontend frappe-websocket
    frappe-queue-short frappe-queue-long frappe-scheduler
  )
  for c in "${containers[@]}"; do
    if _check_container "$c"; then
      _record "PASS" "container $c" "running"
    else
      _record "FAIL" "container $c" "not running"
    fi
  done

  # HTTP
  if _retry _check_http "$ORIGINAL_URL"; then
    _record "PASS" "[original] HTTP ping" "$ORIGINAL_URL/api/method/ping"
  else
    _record "WARN" "[original] HTTP ping" "unreachable from host (LAN/DNS may be required)"
  fi

  # DB + Redis
  if _check_mariadb frappe-mariadb; then _record "PASS" "[original] mariadb" "ping ok"
  else _record "FAIL" "[original] mariadb" "ping failed"; fi

  for r in frappe-redis-cache frappe-redis-queue frappe-redis-socketio; do
    if _check_redis "$r"; then _record "PASS" "[original] $r" "PONG"
    else _record "FAIL" "[original] $r" "no pong"; fi
  done

  # Per-app DocType probes
  _doctype_probe frappe-backend "$ORIGINAL_SITE" "frappe"   "DocType"
  _doctype_probe frappe-backend "$ORIGINAL_SITE" "erpnext"  "Customer"
  _doctype_probe frappe-backend "$ORIGINAL_SITE" "helpdesk" "HD Ticket"

  _disk_check frappe-backend
  _queue_depth frappe-backend "$ORIGINAL_SITE"
  _scheduler_status frappe-backend "$ORIGINAL_SITE"
  _recent_errors frappe-backend
}

_check_stack_full() {
  [[ "$OUTPUT_MODE" == "text" ]] && echo -e "\n${C_BOLD}-- Full Stack (frappe-full-*) --${C_RESET}"

  local containers=(
    frappe-full-mariadb frappe-full-redis-cache frappe-full-redis-queue
    frappe-full-redis-socketio frappe-full-backend frappe-full-frontend
    frappe-full-websocket frappe-full-queue-short frappe-full-queue-long
    frappe-full-scheduler
  )
  for c in "${containers[@]}"; do
    if _check_container "$c"; then
      _record "PASS" "container $c" "running"
    else
      _record "FAIL" "container $c" "not running"
    fi
  done

  if _retry _check_http "$FULL_URL"; then
    _record "PASS" "[full] HTTP ping" "$FULL_URL/api/method/ping"
  else
    _record "WARN" "[full] HTTP ping" "unreachable from host (LAN/DNS may be required)"
  fi

  if _check_mariadb frappe-full-mariadb; then _record "PASS" "[full] mariadb" "ping ok"
  else _record "FAIL" "[full] mariadb" "ping failed"; fi

  for r in frappe-full-redis-cache frappe-full-redis-queue frappe-full-redis-socketio; do
    if _check_redis "$r"; then _record "PASS" "[full] $r" "PONG"
    else _record "FAIL" "[full] $r" "no pong"; fi
  done

  _doctype_probe frappe-full-backend "$FULL_SITE" "frappe"   "DocType"
  _doctype_probe frappe-full-backend "$FULL_SITE" "erpnext"  "Customer"
  _doctype_probe frappe-full-backend "$FULL_SITE" "helpdesk" "HD Ticket"
  _doctype_probe frappe-full-backend "$FULL_SITE" "crm"      "CRM Lead"
  _doctype_probe frappe-full-backend "$FULL_SITE" "hrms"     "Employee"
  _doctype_probe frappe-full-backend "$FULL_SITE" "insights" "Insights Dashboard"
  _doctype_probe frappe-full-backend "$FULL_SITE" "builder"  "Builder Page"

  _disk_check frappe-full-backend
  _queue_depth frappe-full-backend "$FULL_SITE"
  _scheduler_status frappe-full-backend "$FULL_SITE"
  _recent_errors frappe-full-backend
}

# ---------------- Main ----------------

if [[ "$OUTPUT_MODE" == "text" ]]; then
  echo "============================================================"
  echo "  Delta Helpdesk — Extended Health Check"
  echo "  stack=$STACK_FILTER  $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "============================================================"
fi

case "$STACK_FILTER" in
  both)     _check_stack_original; _check_stack_full;;
  original) _check_stack_original;;
  full)     _check_stack_full;;
  *) echo "Invalid --stack: $STACK_FILTER" >&2; exit 2;;
esac

if [[ "$OUTPUT_MODE" == "json" ]]; then
  python3 -c "
import json, sys
results = json.loads(sys.argv[1])
print(json.dumps({
    'stack': sys.argv[2],
    'total': len(results),
    'pass': sum(1 for r in results if r['status']=='PASS'),
    'warn': sum(1 for r in results if r['status']=='WARN'),
    'fail': sum(1 for r in results if r['status']=='FAIL'),
    'results': results,
}, indent=2))" "$RESULTS_JSON" "$STACK_FILTER"
else
  echo "------------------------------------------------------------"
  printf "  %bPASS=%d%b  %bWARN=%d%b  %bFAIL=%d%b   total=%d\n" \
    "$C_GREEN" "$PASS_COUNT" "$C_RESET" \
    "$C_YELLOW" "$WARN_COUNT" "$C_RESET" \
    "$C_RED" "$FAIL_COUNT" "$C_RESET" \
    "$TOTAL"
  echo "============================================================"
fi

(( FAIL_COUNT > 0 )) && exit 1 || exit 0
