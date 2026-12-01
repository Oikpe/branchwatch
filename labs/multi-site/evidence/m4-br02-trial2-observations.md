# M4 BR02 Primary-Link Failure - Trial 2

- Date: 2026-12-01
- Environment: Ubuntu 24.04 on WSL2
- Topology: m3-multi-site
- Runner: tests/m4_br02_trial.py
- Original runner revision: 914349b
- Evidence: m4-br02-trial2-wsl2-2026-12-01-134233.txt

## Test

Administratively disable BR02 eth1 for approximately 15 seconds,
then restore it.

Send 450 ICMP probes from 10.255.0.12 to 10.255.0.1 at
200 ms intervals. Record kernel link and route events from
the BR02 network namespace.

## Routing Results

| Phase | Next hop | Interface | OSPF cost to Hub A |
|---|---|---|---:|
| Baseline | 10.20.0.9 | eth1 | 10 |
| Failure | 10.20.0.21 | eth2 | 110 |
| Restored | 10.20.0.9 | eth1 | 10 |

The Hub B adjacency remained FULL in all snapshots.
Both BR02 neighbors were FULL in the final snapshot.

## Timing

| Observation | Elapsed time |
|---|---:|
| Primary link down | 5.079808 s |
| Backup route event | 5.090251 s |
| First subsequent ICMP reply | 6.155747 s |
| Primary link up | 20.081192 s |
| Primary route restored | 31.130905 s |
| ICMP reply after second interruption | 32.235670 s |

Derived intervals:

- Observed local route failover: approximately 10.4 ms.
- Link down to first subsequent ICMP reply: 1.076 s.
- Observed local route failback: 11.050 s.
- Primary route restoration to subsequent ICMP reply: 1.105 s.

## Packet Loss

- Transmitted: 450
- Received: 440
- Lost: 10 (2.222%)
- Missing sequences: 26-30 and 155-159.
- Minimum RTT: 0.504 ms.
- Average RTT: 1.142 ms.
- Maximum RTT: 17.348 ms.

Missing sequences were verified against the complete reply log.

| Interruption | Missing sequences | Gap between successful replies |
|---|---|---:|
| Failover | 26-30 | 1.227 s |
| Failback | 155-159 | 1.228 s |

## Findings

Local kernel route replacement occurred before ICMP
connectivity recovered.

A second interruption was observed around primary route
restoration. Successful replies were observed over the backup
path before the primary route was restored.

The Linux kernel route metric remained 20 across both route
transitions. The OSPF cost changed from 10 to 110 and back
to 10, as reported by FRRouting.

The cause of the forwarding interruptions has not been
isolated.

## Limitations

- One measured trial is insufficient for a reproducibility claim.
- Monotonic timestamps represent runner observation time,
  not internal SPF or packet-level hardware timestamps.
- The ICMP sampling interval limits outage measurement resolution.
- Routing events were collected from BR02 only.
- The original runner does not enforce all acceptance criteria.
- Interface restoration is best-effort under process interruption.
- Results apply to a single-host virtualized lab.

## Result

Functional PASS based on manual evidence review.
Performance reproducibility remains unverified.
