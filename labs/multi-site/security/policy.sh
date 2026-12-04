#!/usr/bin/env bash
# Apply only to the six branch router network namespaces.
set -euo pipefail
mode=${1:-check}
case "$mode" in check|apply|remove) ;; *) echo 'Usage: policy.sh check|apply|remove' >&2; exit 2;; esac
[[ $EUID == 0 ]] || { echo 'Run with sudo' >&2; exit 2; }
for cmd in docker nsenter nft ip; do command -v "$cmd" >/dev/null; done
prefix=clab-m3-multi-site-br-
declare -a pids
for n in {1..6}; do
    pid=$(docker inspect -f '{{.State.Pid}}' "${prefix}0$n")
    [[ $pid =~ ^[1-9][0-9]*$ ]]
    [[ $(readlink "/proc/$pid/ns/net") != "$(readlink /proc/self/ns/net)" ]]
    nsenter -t "$pid" -n -- ip -4 -o addr show dev eth3 | grep -F " 10.30.$n.1/24 " >/dev/null
    pids[$n]=$pid
done

rules() {
    local n=$1 pid=${pids[$1]}
    if nsenter -t "$pid" -n -- nft list table inet branchwatch >/dev/null 2>&1; then
        echo 'delete table inet branchwatch'
    fi
    cat <<RULES
table inet branchwatch {
    chain input {
        type filter hook input priority filter; policy accept;
        iifname "eth3" counter drop
    }
    chain forward {
        type filter hook forward priority filter; policy accept;
        iifname "eth3" oifname { "eth1", "eth2" } ip saddr 10.30.$n.0/24 ip daddr 10.30.0.10 tcp dport 8080 ct state { new, established } counter accept
        iifname "eth3" oifname { "eth1", "eth2" } ip saddr 10.30.$n.0/24 ip daddr 10.30.0.10 icmp type echo-request counter accept
        iifname "eth3" counter drop
        iifname { "eth1", "eth2" } oifname "eth3" ip saddr 10.30.0.10 ip daddr 10.30.$n.0/24 ct state established counter accept
        iifname { "eth1", "eth2" } oifname "eth3" ip daddr 10.30.$n.0/24 ct state related counter accept
        oifname "eth3" counter drop
    }
}
RULES
}

if [[ $mode == remove ]]; then
    for n in {1..6}; do
        if nsenter -t "${pids[$n]}" -n -- nft list table inet branchwatch >/dev/null 2>&1; then
            nsenter -t "${pids[$n]}" -n -- nft delete table inet branchwatch
        fi
        echo "BR0$n: policy absent"
    done
    exit 0
fi

# Validate every batch before changing any branch.
for n in {1..6}; do
    rules "$n" | nsenter -t "${pids[$n]}" -n -- nft -c -f -
    echo "BR0$n: check OK"
done
if [[ $mode == apply ]]; then
    for n in {1..6}; do
        rules "$n" | nsenter -t "${pids[$n]}" -n -- nft -f -
        echo "BR0$n: applied"
    done
fi
