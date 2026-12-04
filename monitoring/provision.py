#!/usr/bin/env python3
"""Create missing BranchWatch hosts, items and triggers in Zabbix 7.0."""
import json
import os
import urllib.request

URL = 'http://127.0.0.1:8081/api_jsonrpc.php'
GROUP = 'BranchWatch'
BRANCHES = [f'br-{n:02}' for n in range(1, 7)]
HUBS = ['hub-a', 'hub-b']


def api(method, params):
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method,
                       'params': params}).encode()
    req = urllib.request.Request(URL, data=body, headers={
        'Content-Type': 'application/json-rpc',
        'Authorization': 'Bearer ' + os.environ['ZABBIX_API_TOKEN'],
    })
    with urllib.request.urlopen(req, timeout=15) as response:
        result = json.load(response)
    if 'error' in result:
        raise RuntimeError(f'{method}: {result["error"]}')
    return result['result']


def items(host):
    yield 'ospf.full', 'OSPF FULL neighbors', 3, '', False
    if host in HUBS:
        return
    yield 'http.ok', 'Inventory health check (1=OK)', 3, '', False
    yield 'http.code', 'Inventory HTTP status (0=no response)', 3, '', False
    yield 'http.ms', 'Inventory HTTP response time', 0, 'ms', False
    yield 'icmp.loss', 'Inventory ICMP packet loss', 0, '%', False
    yield 'icmp.rtt', 'Inventory ICMP average RTT', 0, 'ms', False
    for iface, role in [('eth1', 'Primary'), ('eth2', 'Backup')]:
        yield f'link.up[{iface}]', f'{role} uplink (1=UP)', 3, '', False
        for direction in ('rx', 'tx'):
            yield (f'link.{direction}[{iface}]', f'{role} {direction.upper()} rate',
                   0, 'Bps', True)
    if host == 'br-02':
        yield 'bfd.up', 'Primary BFD session (1=UP)', 3, '', False


def triggers(host):
    def last(key):
        return f'last(/{host}/{key})'
    count = 7 if host in HUBS else 2
    yield 'OSPF adjacency missing', f'{last("ospf.full")}<{count}', 2
    yield 'Routing metrics stale', f'nodata(/{host}/ospf.full,60s)=1', 3
    if host in HUBS:
        return
    yield 'Inventory API unavailable', f'{last("http.ok")}=0', 4
    yield 'Service metrics stale', f'nodata(/{host}/http.ok,60s)=1', 3
    for iface, role in [('eth1', 'Primary'), ('eth2', 'Backup')]:
        yield f'{role} uplink down', f'{last(f"link.up[{iface}]")}=0', 3
    if host == 'br-02':
        yield 'Primary BFD session down', f'{last("bfd.up")}=0', 3


def main():
    groups = api('hostgroup.get', {'filter': {'name': [GROUP]}})
    groupid = (groups[0]['groupid'] if groups else
               api('hostgroup.create', {'name': GROUP})['groupids'][0])
    for host in HUBS + BRANCHES:
        found = api('host.get', {'filter': {'host': [host]}, 'selectHostGroups': ['groupid']})
        if found:
            hostid = found[0]['hostid']
            if groupid not in [g['groupid'] for g in found[0]['hostgroups']]:
                raise RuntimeError(f'{host}: existing host outside {GROUP}')
        else:
            hostid = api('host.create', {'host': host, 'groups': [{'groupid': groupid}]})['hostids'][0]
        existing = {i['key_']: i for i in api('item.get', {'hostids': [hostid]})}
        new_items = []
        for key, name, value_type, units, rate in items(host):
            if key in existing:
                i = existing[key]
                if int(i['type']) != 2 or int(i['value_type']) != value_type:
                    raise RuntimeError(f'{host}/{key}: incompatible existing item')
                continue
            item = dict(hostid=hostid, name=name, key_=key, type=2,
                        value_type=value_type, units=units, history='7d',
                        trends='30d', trapper_hosts='127.0.0.1')
            if rate:
                item['preprocessing'] = [{'type': 10, 'params': '',
                                          'error_handler': 0, 'error_handler_params': ''}]
            new_items.append(item)
        if new_items:
            api('item.create', new_items)
        names = {t['description'] for t in api('trigger.get', {'hostids': [hostid]})}
        new_triggers = [dict(description=f'{host}: {name}', expression=expr, priority=severity)
                        for name, expr, severity in triggers(host)
                        if f'{host}: {name}' not in names]
        if new_triggers:
            api('trigger.create', new_triggers)
        print(f'{host}: {len(new_items)} items, {len(new_triggers)} triggers created')


if __name__ == '__main__':
    main()
