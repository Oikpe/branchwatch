# WAN operations dashboard

With the lab, Zabbix and collector running, run `python3 monitoring/dashboard.py`
from the repository root with `ZABBIX_API_TOKEN` exported in the calling shell.
The script reuses the existing BranchWatch host, item and trigger IDs and creates
one native Zabbix map and a dashboard. Existing named views are left unchanged;
remove them manually only if you intend to rebuild the views.

The map shows eight routers and thirteen WAN links. Green solid lines are primary
links, blue dashed lines are backup links. A link becomes red when its branch-side
interface trigger is in PROBLEM. The gray inter-hub line is a static topology edge,
not an independently monitored link. A normal link color does not prove forwarding
or current availability, especially during silent packet loss or stale data.
Consult the incident list and end-to-end service graphs as well.

The graphs show per-branch HTTP health and successful response latency in the
selected dashboard time range. The incident widget is scoped to BranchWatch, not
the default Zabbix server host. The map excludes LAN endpoints; application
reachability is measured by each client through its routed WAN.

API references (Zabbix 7.0):
- https://www.zabbix.com/documentation/7.0/en/manual/api/reference/map/create
- https://www.zabbix.com/documentation/7.0/en/manual/api/reference/map/object
- https://www.zabbix.com/documentation/7.0/en/manual/api/reference/dashboard/widget_fields/map
- https://www.zabbix.com/documentation/7.0/en/manual/api/reference/dashboard/widget_fields/graph
- https://www.zabbix.com/documentation/7.0/en/manual/api/reference/dashboard/widget_fields/problems
