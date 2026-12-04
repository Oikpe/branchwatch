# Validation record

Validation on the local WSL2 lab, through 4 December 2026. Raw logs are retained in [evidence](../labs/multi-site/evidence/). This record separates the three-branch pilot measurements from the six-branch integration.

| ID | Result | Evidence |
| --- | --- | --- |
| BW-01 | 12/12 successful HTTP requests from six clients | M6 service connectivity log |
| BW-02 | BR02 primary → backup → primary route | M4 experiments, M7 and M9 failover logs |
| BW-03 | HTTP 200 over backup at sampled time | M7 and M9 failover logs |
| BW-04 | 18 positive and 12 negative scenarios passed | M8 baseline/enforced logs, M9 security regression |
| BW-05 | 26/26 directed OSPF FULL entries in six-branch M5 deployment | `m5-routing-converged-2026-12-04-122145.txt` |
| BW-06 | Native Zabbix map changed from normal to fault and back | M9 paired screenshots; exact alert latency not measured |
| BW-07 | Lab destroyed and redeployed on same host; security rules reapplied | M9 readiness and regression evidence; fresh-host installation not tested |

## Silent failure comparison (M4)

[Full method, raw-file index and caveats](../labs/multi-site/evidence/m4-br02-bfd-comparison.md).

| Metric | No BFD | BFD |
| --- | ---: | ---: |
| Trials | 5 | 5 |
| Median route failover | 39.220 s | 2.750 s |
| Route failover range | 36.829–39.840 s | 2.405–2.989 s |
| Median failover ICMP reply gap | 40.944 s | 3.811 s |
| Missing replies | 427/3000 | 109/3000 |

Bidirectional ingress drops simulated a silent primary-link failure without administrative shutdown. These are local userspace observations; clock and probe-pacing differences between cohorts limit timing and loss comparisons. An earlier packet capture recorded a transient inter-hub forwarding loop during failback; the exact FIB update sequence was not observed. BFD did not eliminate failback packet loss.

## Integrated incident (M9)

Administrative BR02 eth1 shutdown with branch firewall enabled. Screenshots capture the CLI and Zabbix together. The terminal reported PASS and both pipeline exit statuses zero.

| Snapshot (WIB) | Route to 10.30.0.10 | HTTP health |
| --- | --- | --- |
| 15:26:12 | eth1 via 10.20.0.9 | 200 |
| 15:26:21 | eth2 via 10.20.0.21 | 200 |
| 15:28:01 | eth1 via 10.20.0.9 | 200 |

During failure the primary map link turned red, Hub A reported missing OSPF adjacency and BR02 showed three problems. After recovery the displayed map was normal. See [failure](screenshots/failover.png) and [recovery](screenshots/recovery.png). These are observation timestamps, not exact failure or recovery event timestamps. Only three HTTP snapshots were taken; uninterrupted service and a sub-10-second HTTP recovery target are not established. Exact Zabbix detection latency and all-branch failure coverage remain unmeasured.

## Known operational limitations

- M5 initial snapshot occurred before convergence; 35/36 initial ICMP replies, followed by BR02 retest 5/5. Cause of the initial loss was not isolated.
- Duplicate collector processes briefly ran during the transition to systemd; historical rate samples in that interval are not a clean baseline. The duplicate was stopped and M8 confirmed one collector.
- 75 submitted items do not independently establish accuracy of every measurement. The collector samples router state and application health, not business transactions or flow identities.
- Security tests cover six directed cross-branch ICMP pairs and each local management IP, not a full penetration test. Firewall policy does not provide L2 isolation.
- Image tags are partly mutable, firewall installation is explicit, and the lab runs on one host. No production HA or SLA claim is made.
