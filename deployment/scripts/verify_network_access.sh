#!/usr/bin/env bash
# ============================================================================
# Delta Helpdesk — Network Access Verification
# ============================================================================
# Verifies that the helpdesk is reachable from:
#   1. LAN — local network HTTPS (https://helpdesk.deltabrands.internal)
#   2. Tailscale — via subnet router for US-office peer-to-peer VPN access
#
# Does NOT change anything — read-only verifier. Intended to be run:
#   - On the TR server host itself (confirms local loopback + LAN routing)
#   - From any Tailscale-connected device (confirms VPN reachability)
#   - From the us-gw Raspberry Pi (confirms subnet-router advertisement)
#
# References:
#   deployment/docs/LAN-SETUP.md
#   deployment/docs/tailscale-us-office-setup.md
#   deployment/docs/TAILSCALE-KURULUM.md
#
# Usage:
#   ./deployment/scripts/verify_network_access.sh              # full checks
#   ./deployment/scripts/verify_network_access.sh --lan-only
#   ./deployment/scripts/verify_network_access.sh --vpn-only
#   ./deployment/scripts/verify_network_access.sh --json
# ============================================================================

set -o pipefail

TARGET_HOST="${TARGET_HOST:-helpdesk.deltabrands.internal}"
TARGET_URL="${TARGET_URL:-https://${TARGET_HOST}}"
FULL_TARGET_URL="${FULL_TARGET_URL:-https://delta.internal:8443}"
US_GW_TAILSCALE_NAME="${US_GW_TAILSCALE_NAME:-us-gw}"

MODE="all"            # all | lan-only | vpn-only
OUTPUT="text"         # text | json

while [[ $# -gt 0 ]]; do
  case "$1" in
    --lan-only) MODE="lan-only"; shift;;
    --vpn-only) MODE="vpn-only"; shift;;
    --json) OUTPUT="json"; shift;;
    -h|--help) sed -n '2,22p' "$0"; exit 0;;
    *) echo "unknown: $1" >&2; exit 2;;
  esac
done

if [[ -z "${NO_COLOR:-}" && "$OUTPUT" == "text" && -t 1 ]]; then
  C_GREEN="\033[32m"; C_YELLOW="\033[33m"; C_RED="\033[31m"
  C_BOLD="\033[1m"; C_RESET="\033[0m"
else
  C_GREEN=""; C_YELLOW=""; C_RED=""; C_BOLD=""; C_RESET=""
fi

declare -i PASS=0 WARN=0 FAIL=0
RESULTS="[]"

_record() {
  local status="$1" name="$2" msg="$3"
  case "$status" in
    PASS) PASS=$((PASS+1));;
    WARN) WARN=$((WARN+1));;
    FAIL) FAIL=$((FAIL+1));;
  esac
  if [[ "$OUTPUT" == "text" ]]; then
    local color="$C_GREEN"
    [[ "$status" == "WARN" ]] && color="$C_YELLOW"
    [[ "$status" == "FAIL" ]] && color="$C_RED"
    printf "  [${color}%-4s${C_RESET}] %-40s %s\n" "$status" "$name" "$msg"
  fi
  local entry
  entry=$(printf '{"status":"%s","check":"%s","message":"%s"}' \
          "$status" "${name//\"/\\\"}" "${msg//\"/\\\"}")
  RESULTS=$(python3 -c "
import json, sys
arr=json.loads(sys.argv[1])
arr.append(json.loads(sys.argv[2]))
print(json.dumps(arr))" "$RESULTS" "$entry")
}

# ---------------- LAN checks ----------------
_lan_checks() {
  [[ "$OUTPUT" == "text" ]] && echo -e "\n${C_BOLD}-- LAN Access --${C_RESET}"

  # DNS resolution (hosts or mDNS or local DNS)
  if getent hosts "$TARGET_HOST" >/dev/null 2>&1; then
    local ip
    ip=$(getent hosts "$TARGET_HOST" | awk '{print $1}')
    _record "PASS" "DNS resolves $TARGET_HOST" "$ip"
  else
    _record "WARN" "DNS resolves $TARGET_HOST" "not resolvable (add to /etc/hosts or router DNS — see dns/ROUTER-DNS.md)"
  fi

  # ICMP ping to host (optional — may be blocked by firewall)
  if command -v ping >/dev/null && ping -c 1 -W 2 "$TARGET_HOST" >/dev/null 2>&1; then
    _record "PASS" "ICMP ping $TARGET_HOST" "responds"
  else
    _record "WARN" "ICMP ping $TARGET_HOST" "no response (firewall may block ICMP; not critical)"
  fi

  # HTTPS ping endpoint
  local code
  code=$(curl -sk -o /dev/null -w "%{http_code}" --max-time 10 "${TARGET_URL}/api/method/ping" 2>/dev/null)
  if [[ "$code" == "200" ]]; then
    _record "PASS" "HTTPS ping $TARGET_URL" "200"
  else
    _record "FAIL" "HTTPS ping $TARGET_URL" "HTTP $code"
  fi

  # Full-stack ping
  code=$(curl -sk -o /dev/null -w "%{http_code}" --max-time 10 "${FULL_TARGET_URL}/api/method/ping" 2>/dev/null)
  if [[ "$code" == "200" ]]; then
    _record "PASS" "HTTPS ping $FULL_TARGET_URL" "200"
  else
    _record "WARN" "HTTPS ping $FULL_TARGET_URL" "HTTP $code (full stack optional)"
  fi

  # Certificate validity (mkcert local CA)
  local cert_out
  cert_out=$(echo | openssl s_client -servername "$TARGET_HOST" -connect "${TARGET_HOST}:443" 2>/dev/null | openssl x509 -noout -dates 2>/dev/null)
  if [[ -n "$cert_out" ]]; then
    local expiry
    expiry=$(echo "$cert_out" | grep notAfter | cut -d= -f2)
    _record "PASS" "TLS cert $TARGET_HOST" "expires $expiry"
  else
    _record "WARN" "TLS cert $TARGET_HOST" "could not read (expected if client does not trust mkcert CA)"
  fi
}

# ---------------- VPN (Tailscale subnet router) checks ----------------
_vpn_checks() {
  [[ "$OUTPUT" == "text" ]] && echo -e "\n${C_BOLD}-- VPN (Tailscale Subnet Router) --${C_RESET}"

  if ! command -v tailscale >/dev/null 2>&1; then
    _record "WARN" "tailscale CLI" "not installed on this host (run from Tailscale-connected device)"
    return
  fi

  # tailscaled status
  if tailscale status >/dev/null 2>&1; then
    _record "PASS" "tailscaled status" "running and logged in"
  else
    _record "FAIL" "tailscaled status" "not running or not logged in (tailscale up)"
    return
  fi

  # Locate us-gw in peer list
  if tailscale status 2>/dev/null | grep -q "$US_GW_TAILSCALE_NAME"; then
    local line
    line=$(tailscale status | grep "$US_GW_TAILSCALE_NAME" | head -1)
    _record "PASS" "subnet router peer $US_GW_TAILSCALE_NAME" "${line:0:80}"
  else
    _record "WARN" "subnet router peer $US_GW_TAILSCALE_NAME" "not seen in tailscale status (expected on US-office gateway)"
  fi

  # Ping the subnet router
  if tailscale ping --timeout 5s "$US_GW_TAILSCALE_NAME" >/dev/null 2>&1; then
    _record "PASS" "tailscale ping $US_GW_TAILSCALE_NAME" "reachable"
  else
    _record "WARN" "tailscale ping $US_GW_TAILSCALE_NAME" "no reply (US gateway may be offline)"
  fi

  # Subnet advertisement (run on us-gw only)
  local advertised
  advertised=$(tailscale status --json 2>/dev/null | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
    peer = d.get('Self', {})
    routes = peer.get('PrimaryRoutes') or peer.get('AllowedIPs') or []
    print(','.join(str(r) for r in routes) if routes else '')
except Exception as exc:
    print('')
" 2>/dev/null)
  if [[ -n "$advertised" ]]; then
    _record "PASS" "advertised routes (self)" "$advertised"
  else
    _record "WARN" "advertised routes (self)" "none — run tailscale up --advertise-routes=... on us-gw (see tailscale-us-office-setup.md)"
  fi

  # HTTPS via Tailscale IP (best-effort — requires accept-routes on client)
  local code
  code=$(curl -sk -o /dev/null -w "%{http_code}" --max-time 10 "${TARGET_URL}/api/method/ping" 2>/dev/null)
  if [[ "$code" == "200" ]]; then
    _record "PASS" "HTTPS via VPN $TARGET_URL" "200"
  else
    _record "WARN" "HTTPS via VPN $TARGET_URL" "HTTP $code (requires DNS + accept-routes on client)"
  fi
}

# ---------------- Main ----------------
[[ "$OUTPUT" == "text" ]] && {
  echo "============================================================"
  echo "  Delta Helpdesk — Network Access Verification"
  echo "  target=$TARGET_HOST  mode=$MODE  $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "============================================================"
}

case "$MODE" in
  all)       _lan_checks; _vpn_checks;;
  lan-only)  _lan_checks;;
  vpn-only)  _vpn_checks;;
esac

if [[ "$OUTPUT" == "json" ]]; then
  python3 -c "
import json, sys
arr=json.loads(sys.argv[1])
print(json.dumps({
    'mode': sys.argv[2],
    'total': len(arr),
    'pass': sum(1 for r in arr if r['status']=='PASS'),
    'warn': sum(1 for r in arr if r['status']=='WARN'),
    'fail': sum(1 for r in arr if r['status']=='FAIL'),
    'results': arr,
}, indent=2))" "$RESULTS" "$MODE"
else
  echo "------------------------------------------------------------"
  printf "  %bPASS=%d%b  %bWARN=%d%b  %bFAIL=%d%b\n" \
    "$C_GREEN" "$PASS" "$C_RESET" \
    "$C_YELLOW" "$WARN" "$C_RESET" \
    "$C_RED" "$FAIL" "$C_RESET"
  echo "============================================================"
fi

(( FAIL > 0 )) && exit 1 || exit 0
