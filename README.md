# BranchWatch

Multi-site network reliability and observability lab built with Containerlab, Nokia SR Linux, FRRouting and Zabbix. The scenario is a company with six branch offices accessing a central inventory service over redundant WAN links. The lab tests whether a routing failure is visible to operations and whether the application remains reachable over the alternate path.

![BranchWatch topology in Zabbix](docs/screenshots/wan-normal.png)

## Lab design

- Eight routers, six LAN clients, one inventory server; 13 WAN links and seven LAN links.
- OSPFv2 area 0 with primary/inter-hub cost 10 and backup cost 100. BFD on BR02's primary link.
- Zabbix 7.0 LTS with 75 items and 41 trigger definitions across eight router hosts; HTTP and ICMP probes originate in the branch LANs.
- Stateful nftables policies isolate branch clients while permitting central service access.

See [architecture](docs/architecture.md) and the [deployment guide](docs/deployment.md).

## Results

| Test | Observed result |
| --- | --- |
| Six-branch OSPF | 26 FULL neighbor entries (13 adjacencies) in the converged M5 lab |
| Inventory access | 12/12 HTTP requests successful, both endpoints from all six LANs |
| Silent primary-link failure (three-branch pilot) | Median local route failover 39.220 s without BFD, 2.750 s with BFD (five trials each) |
| LAN access policy | 18/18 permitted scenarios and 12/12 denied ICMP scenarios passed; drop counters recorded |
| Integrated failover | BR02 route eth1 → eth2 → eth1; HTTP 200 at all three snapshots; Zabbix map showed fault and recovery with firewall enabled |

The BFD comparison is a local route measurement, not an HTTP recovery benchmark. WSL clock and probe-pacing anomalies limit the comparison. See the [experiment report](labs/multi-site/evidence/m4-br02-bfd-comparison.md) and [validation notes](docs/validation.md) for the method, raw evidence and limitations.

### Incident demonstration

Primary uplink down; BR02 uses its backup path while the application responds:

![Controlled primary uplink failure](docs/screenshots/failover.png)

Primary uplink restored; route and monitoring return to normal:

![Recovery](docs/screenshots/recovery.png)

## Run the lab

Follow [deployment.md](docs/deployment.md) to build the local endpoint image, deploy Containerlab, apply the branch firewall, provision Zabbix and run the collector. The dashboard is available on `http://localhost:8081` on the lab host. This repository does not provide a public live service.

## Repository layout

| Path | Contents |
| --- | --- |
| `labs/interop/` | Initial two-router interoperability lab |
| `labs/multi-site/` | WAN and LAN topology, router configurations, experiments and evidence |
| `labs/multi-site/security/` | Firewall rules and positive/negative test scripts |
| `services/inventory/` | Minimal read-only HTTP test service and endpoint image |
| `monitoring/` | Compose stack, API provisioning, collector and dashboard |
| `docs/` | Architecture, deployment, validation and screenshots |

## Scope and limitations

This is a single-host virtual lab, not a production network or a data-center fabric. Hub B and the inventory service are single points of failure. BFD is configured on one link. HTTP snapshot success does not establish continuous availability or a recovery SLA. Monitoring samples at approximately 15-second intervals; short outages can be missed. The inter-hub map edge is static. Firewall rules must be reapplied after lab recreation. The API contains synthetic records and has no authentication or TLS. Image tags are not all digest-pinned; deployment was repeated on the same WSL2 host, not independently reproduced on another machine.
