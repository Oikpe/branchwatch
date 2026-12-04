# BranchWatch monitoring

Run from the repository root after the lab and Compose stack are up.
Export a temporary Zabbix API token and run `python3 monitoring/provision.py`
without sudo. Provisioning creates missing objects, not updates or deletes;
existing items must have compatible types. It does not change the built-in
Zabbix server host.

Run `sudo python3 monitoring/collect.py --once` for a smoke test after
Zabbix refreshes its configuration cache. Run `sudo python3 monitoring/collect.py`
for a foreground collector (Ctrl+C to stop). Do not run two collectors at once.
The collector needs local Docker access but does not need an API token.
It sends values via the sender inside the Zabbix server container over loopback.

Each branch's HTTP and ICMP checks originate in its LAN client, targeting
10.30.0.10. HTTP availability checks `/healthz` (HTTP 200), not business
transactions. Uplink state requires administrative UP and LOWER_UP flags.
Interface rates are calculated from cumulative byte counters by Zabbix's
change-per-second preprocessing; at least two samples are needed. Traffic
includes all interface traffic, including routing control traffic. No capacity
or utilization percentage is inferred. OSPF FULL counts use the lab's CLI
output format; BFD tracks BR02's primary peer. These are sampled states, not
subsecond failure measurements. Failed commands omit measurements; failed HTTP
connections with a valid curl status are recorded as unavailable. No RTT or
HTTP duration is fabricated when a response cannot be measured. Stale-data
triggers cover HTTP availability and OSPF counts. Rate/latency history may retain
an older value when new measurements are absent; inspect timestamps.

Default sampling interval is 15 seconds, or longer if a cycle overruns.
An outage between samples may be missed. A single failed HTTP check raises a
problem; this lab policy is intentionally sensitive and not a production SLA.
All polling runs on one trusted lab host through Docker, not a production
remote monitoring transport. Hub interface counters and detailed neighbor
identity checks are not collected in this version.
