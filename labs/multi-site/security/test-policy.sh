#!/usr/bin/env bash
set -euo pipefail
mode=${1:-}
case "$mode" in baseline|enforced) ;; *) echo 'Usage: test-policy.sh baseline|enforced' >&2; exit 2;; esac
[[ $EUID == 0 ]] || { echo 'Run with sudo' >&2; exit 2; }
prefix=clab-m3-multi-site-
failures=0
ping_test() {
    local node=$1 dest=$2 expected=$3 out rc=0
    out=$(docker exec "$node" ping -n -c 2 -W 1 "$dest" 2>&1) || rc=$?
    printf '%s\n' "$out"
    if [[ $expected == allow && $rc == 0 ]] && grep -q ' 0% packet loss' <<< "$out"; then
        echo 'PASS: reachable'
    elif [[ $expected == deny && $rc == 1 ]] && grep -q '100% packet loss' <<< "$out"; then
        echo 'PASS: no replies'
    else
        echo "FAIL: expected $expected (exit $rc)"
        failures=$((failures+1))
    fi
}
expected=allow
[[ $mode != enforced ]] || expected=deny
date -Is
echo "=== $mode ==="
for n in {1..6}; do
    client="${prefix}client-0$n"
    router="${prefix}br-0$n"
    other=$((n % 6 + 1))
    mgmt=$(docker inspect -f '{{(index .NetworkSettings.Networks "clab").IPAddress}}' "$router")
    [[ $mgmt =~ ^172\.20\.20\.[0-9]+$ ]]
    echo "=== BR0$n: inventory HTTP ==="
    for path in healthz api/v1/inventory; do
        if code=$(docker exec "$client" curl --noproxy '*' -fsS --max-time 5 -o /dev/null -w '%{http_code}' "http://10.30.0.10:8080/$path") && [[ $code == 200 ]]; then
            echo "PASS: $path HTTP $code"
        else
            echo "FAIL: $path HTTP $code"
            failures=$((failures+1))
        fi
    done
    echo "=== BR0$n: inventory ICMP ==="
    ping_test "$client" 10.30.0.10 allow
    echo "=== BR0$n: cross-branch BR0$other ==="
    ping_test "$client" "10.30.$other.10" "$expected"
    echo "=== BR0$n: local router management $mgmt ==="
    ping_test "$client" "$mgmt" "$expected"
    if [[ $mode == enforced ]]; then
        pid=$(docker inspect -f '{{.State.Pid}}' "$router")
        nsenter -t "$pid" -n -- nft list table inet branchwatch
    fi
done
echo "failures=$failures"
[[ $failures == 0 ]]
