#!/usr/bin/env python3
"""Create the BranchWatch WAN map and operational dashboard in Zabbix 7.0."""
from provision import api, BRANCHES, HUBS, GROUP

MAP = 'BranchWatch - Dual-hub WAN'
DASHBOARD = 'BranchWatch - Network Operations'
COLORS = ['2878B5', 'E07A26', '26976C', '8657B5', 'C34D62', '657687']


def one(rows, name):
    if len(rows) != 1:
        raise RuntimeError(f'{name}: expected one object, found {len(rows)}')
    return rows[0]


def create_map(hosts, triggers):
    existing = api('map.get', {'filter': {'name': [MAP]}, 'selectSelements': 'extend',
                               'selectLinks': 'extend'})
    if existing:
        found = one(existing, MAP)
        if len(found['selements']) != 8 or len(found['links']) != 13:
            raise RuntimeError(f'{MAP}: existing map has unexpected topology; inspect before editing')
        print(f'Map already exists: {found["sysmapid"]} (unchanged)')
        return found['sysmapid']
    icons = api('image.get', {'output': ['imageid', 'name'], 'filter': {'imagetype': 1}})
    by_name = {i['name'].lower(): i['imageid'] for i in icons}
    icon = next((by_name[name] for name in ('router_(64)', 'router_(48)', 'router_(32)')
                 if name in by_name), None)
    if icon is None:
        raise RuntimeError('Default Router_(64/48/32) icon not found; inspect image.get results')
    ids = {host: str(n) for n, host in enumerate(HUBS + BRANCHES, 1)}
    positions = {'hub-a': (468, 20), 'hub-b': (468, 300)}
    positions.update({host: (55 + 165*n, 160) for n, host in enumerate(BRANCHES)})
    elements = [dict(selementid=ids[host], elementtype=0,
                     elements=[{'hostid': hosts[host]}], iconid_off=icon,
                     iconid_on=icon, use_iconmap=0, x=positions[host][0],
                     y=positions[host][1], label=host + (' / SR Linux' if host == 'hub-a' else ' / FRR'),
                     label_location=0) for host in HUBS + BRANCHES]
    links = []
    for host in BRANCHES:
        for hub, role, color, style in [('hub-a', 'Primary', '24865B', 0),
                                         ('hub-b', 'Backup', '3578B0', 4)]:
            links.append(dict(selementid1=ids[hub], selementid2=ids[host],
                              color=color, drawtype=style,
                              linktriggers=[{'triggerid': triggers[f'{host}: {role} uplink down'],
                                             'color': 'D62728', 'drawtype': 2}]))
    links.append(dict(selementid1=ids['hub-a'], selementid2=ids['hub-b'],
                      color='777777', drawtype=3))
    # Put the inter-hub line behind branch links. It is not individually monitored.
    links.insert(0, links.pop())
    mapid = api('map.create', dict(name=MAP, width=1000, height=410, label_type=0,
                                   highlight=1, selements=elements, links=links))['sysmapids'][0]
    print(f'Created map {mapid}: 8 routers, 13 links, 12 link indicators')
    return mapid


def field(kind, name, value):
    return dict(type=kind, name=name, value=value)


def widget(kind, name, x, y, width, height, fields):
    return dict(type=kind, name=name, x=x, y=y, width=width, height=height,
                fields=[field(0, 'rf_rate', 10)] + fields)


def graph(name, key, ref, itemids, x, staircase=False):
    fields = [field(1, 'reference', ref), field(0, 'ds.0.dataset_type', 0),
              field(0, 'source', 1)]
    for n, host in enumerate(BRANCHES):
        fields += [field(4, f'ds.0.itemids.{n}', itemids[host, key]),
                   field(1, f'ds.0.color.{n}', COLORS[n])]
    if staircase:
        fields.append(field(0, 'ds.0.type', 2))
    return widget('svggraph', name, x, 9, 36, 5, fields)


def create_dashboard(mapid, groupid, itemids):
    existing = api('dashboard.get', {'filter': {'name': [DASHBOARD]}})
    if existing:
        dashboardid = one(existing, DASHBOARD)['dashboardid']
        print(f'Dashboard already exists: {dashboardid} (unchanged)')
        return dashboardid
    widgets = [widget('map', 'WAN topology | green primary, blue backup, red fault, gray inter-hub',
                      0, 0, 72, 9, [field(8, 'sysmapid.0', mapid), field(1, 'reference', 'BWMAP')]),
               graph('Inventory health (1 = OK)', 'http.ok', 'BWOKS', itemids, 0, True),
               graph('Inventory HTTP response time', 'http.ms', 'BWLAT', itemids, 36),
               widget('problems', 'BranchWatch incidents', 0, 14, 72, 5,
                      [field(2, 'groupids.0', groupid), field(0, 'show', 1)])]
    dashboardid = api('dashboard.create', dict(name=DASHBOARD,
                      pages=[dict(name='WAN operations', widgets=widgets)]))['dashboardids'][0]
    print(f'Created dashboard {dashboardid}: {len(widgets)} widgets')
    return dashboardid


def main():
    groupid = one(api('hostgroup.get', {'filter': {'name': [GROUP]}}), GROUP)['groupid']
    hosts = {h['host']: h['hostid'] for h in api('host.get', {'groupids': [groupid],
             'output': ['hostid', 'host'], 'filter': {'host': HUBS + BRANCHES}})}
    if set(hosts) != set(HUBS + BRANCHES):
        raise RuntimeError('Run provision.py before creating the dashboard')
    triggers = {t['description']: t['triggerid'] for t in api('trigger.get',
                {'hostids': list(hosts.values()), 'output': ['triggerid', 'description']})}
    itemids = {(host, i['key_']): i['itemid'] for host in BRANCHES
               for i in api('item.get', {'hostids': [hosts[host]], 'output': ['itemid', 'key_'],
                                       'filter': {'key_': ['http.ok', 'http.ms']}})}
    for host in BRANCHES:
        for key in ('http.ok', 'http.ms'):
            if (host, key) not in itemids:
                raise RuntimeError(f'Missing item {host}/{key}')
        for role in ('Primary', 'Backup'):
            if f'{host}: {role} uplink down' not in triggers:
                raise RuntimeError(f'Missing {host} {role} trigger')
    mapid = create_map(hosts, triggers)
    dashboardid = create_dashboard(mapid, groupid, itemids)
    print(f'http://127.0.0.1:8081/zabbix.php?action=dashboard.view&dashboardid={dashboardid}')


if __name__ == '__main__':
    main()
