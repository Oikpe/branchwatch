#!/usr/bin/env python3
"""Collect live lab observations; leave missing measurements missing."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from provision import BRANCHES, HUBS, items

ROOT = Path(__file__).resolve().parent
PREFIX = 'clab-m3-multi-site-'
TARGET = '10.30.0.10'


def run(node, *args):
    return subprocess.run(['docker', 'exec', PREFIX + node, *args],
                          capture_output=True, text=True, timeout=12)


def checked(node, *args):
    result = run(node, *args)
    result.check_returncode()
    return result.stdout


def ospf_count(node, output):
    if node == 'hub-a':
        if 'No. of Neighbors:' not in output:
            raise ValueError('unexpected SR Linux OSPF output')
        return len(re.findall(r'^\|\s+ethernet-\S+\s+\S+\s+full\s', output, re.M))
    if output.strip() and 'Neighbor ID' not in output:
        raise ValueError('unexpected FRR OSPF output')
    return len(re.findall(r'^\s*\d+\.\d+\.\d+\.\d+\s+\d+\s+Full/', output, re.M))


def ospf(node):
    if node == 'hub-a':
        output = checked(node, 'sr_cli', 'show network-instance default protocols ospf neighbor')
    else:
        output = checked(node, 'vtysh', '-c', 'show ip ospf neighbor')
    return {'ospf.full': ospf_count(node, output)}


def http(node):
    result = run(node, 'curl', '--noproxy', '*', '-sS', '-o', '/dev/null',
                 '--connect-timeout', '2', '--max-time', '5',
                 '-w', '%{http_code} %{time_total}', f'http://{TARGET}:8080/healthz')
    match = re.fullmatch(r'(\d{3}) (\d+(?:\.\d+)?)', result.stdout.strip())
    if not match or result.returncode in (125, 126, 127):
        raise ValueError(f'curl execution failed: {result.stderr.strip()}')
    code, seconds = int(match[1]), float(match[2])
    values = {'http.ok': int(result.returncode == 0 and code == 200), 'http.code': code}
    if result.returncode == 0:
        values['http.ms'] = round(seconds * 1000, 3)
    return values


def ping(node):
    result = run(node, 'ping', '-n', '-c', '3', '-W', '1', TARGET)
    loss = re.search(r'([\d.]+)% packet loss', result.stdout)
    if not loss:
        raise ValueError(f'no ping statistics: {result.stderr.strip()}')
    values = {'icmp.loss': float(loss[1])}
    rtt = re.search(r'(?:round-trip|rtt) min/avg/max(?:/\w+)? = [\d.]+/([\d.]+)/', result.stdout)
    if rtt:
        values['icmp.rtt'] = float(rtt[1])
    return values


def link(node, iface):
    data = json.loads(checked(node, 'ip', '-j', '-s', 'link', 'show', 'dev', iface))[0]
    stats = data.get('stats64') or data['stats']
    return {f'link.up[{iface}]': int({'UP', 'LOWER_UP'} <= set(data['flags'])),
            f'link.rx[{iface}]': stats['rx']['bytes'],
            f'link.tx[{iface}]': stats['tx']['bytes']}


def bfd(node):
    output = checked(node, 'vtysh', '-c', 'show bfd peers')
    if 'BFD Peers:' not in output:
        raise ValueError('unexpected BFD output')
    peer = re.search(r'peer 10\.20\.0\.9\b[^\n]*interface eth1\b(.*?)(?=\n\s*peer |\Z)', output, re.S)
    return {'bfd.up': int(bool(peer and re.search(r'Status: up\b', peer[1])))}


def collect(host):
    tasks = [(ospf, host)]
    if host in BRANCHES:
        client = host.replace('br-', 'client-')
        tasks += [(http, client), (ping, client), (link, host, 'eth1'), (link, host, 'eth2')]
        if host == 'br-02':
            tasks.append((bfd, host))
    values = {}
    errors = 0
    for fn, *args in tasks:
        try:
            values.update(fn(*args))
        except (ValueError, KeyError, IndexError, subprocess.SubprocessError, OSError) as exc:
            print(f'{host}: {fn.__name__}: {exc}', file=sys.stderr, flush=True)
            errors += 1
    keys = {item[0] for item in items(host)}
    assert values.keys() <= keys
    return [f'{host} {key} {value}' for key, value in values.items()], errors


def cycle():
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(collect, HUBS + BRANCHES))
    lines = [line for rows, _ in results for line in rows]
    errors = sum(errors for _, errors in results)
    if not lines:
        print('No measurements collected', file=sys.stderr)
        return False
    cmd = ['docker', 'compose', 'exec', '-T', 'server', 'zabbix_sender',
           '-z', '127.0.0.1', '-i', '-']
    try:
        sent = subprocess.run(cmd, cwd=ROOT, input='\n'.join(lines) + '\n',
                              text=True, timeout=30, capture_output=True)
        print(time.strftime('%Y-%m-%d %H:%M:%S'), f'values={len(lines)} errors={errors}',
              sent.stdout.strip(), sent.stderr.strip(), flush=True)
        return sent.returncode == 0 and errors == 0
    except (subprocess.SubprocessError, OSError) as exc:
        print(f'sender: {exc}', file=sys.stderr, flush=True)
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--interval', type=int, default=15)
    args = parser.parse_args()
    if args.interval < 10:
        parser.error('interval must be at least 10 seconds')
    while True:
        start = time.monotonic()
        ok = cycle()
        if args.once:
            return 0 if ok else 1
        time.sleep(max(0, args.interval - (time.monotonic() - start)))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
