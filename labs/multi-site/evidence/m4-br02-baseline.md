# BR02 Primary-Link Failure Baseline

- Test date: 2026-12-01
- Environment: Ubuntu 24.04 on WSL2
- Topology: m3-multi-site
- Routing: OSPFv2
- Failure type: administrative link shutdown

## Method

Disable BR02 eth1 for approximately 15 seconds and restore it.
Send 450 ICMP probes from 10.255.0.12 to 10.255.0.1 at
200 ms intervals.

Collect kernel link and route notifications from BR02 and
record OSPF routing snapshots before, during, and after
the failure.

Trial 2 used the runner preserved in commit 914349b.
Trial 3 used the improved runner preserved in 0b3e124.
Trials 4 through 6 followed the same measurement procedure.

Trial 1 is excluded from quantitative aggregation because
it used a different measurement method.

Two completed runs were labelled Trial 6. Both are retained
and identified below as T6a and T6b.

## Evidence Index

| Trial | Evidence filename |
|---|---|
| T2 | m4-br02-trial2-wsl2-2026-12-01-134233.txt |
| T3 | m4-br02-trial3-wsl2-2026-12-01-180259.txt |
| T4 | m4-br02-trial4-wsl2-2026-12-01-181423.txt |
| T5 | m4-br02-trial5-wsl2-2026-12-01-182205.txt |
| T6a | m4-br02-trial6-wsl2-2026-12-01-182541.txt |
| T6b | m4-br02-trial6-wsl2-2026-12-01-185439.txt |

## Timing Results

All intervals are derived from runner monotonic timestamps.

- Route failover: link down to backup route notification.
- ICMP recovery: link down to first subsequent successful reply.
- Route failback: link up to primary route notification.

| Trial | Route failover (ms) | ICMP recovery (s) | Route failback (s) |
|---|---:|---:|---:|
| T2 | 10.443 | 1.076 | 11.050 |
| T3 | 11.523 | 1.090 | 11.048 |
| T4 | 11.258 | 1.067 | 12.002 |
| T5 | 10.397 | 1.147 | 12.030 |
| T6a | 11.232 | 1.028 | 10.957 |
| T6b | 11.039 | 1.197 | 12.061 |

## Packet Loss

| Trial | Sent | Received | Lost | Loss (%) | Avg RTT (ms) |
|---|---:|---:|---:|---:|---:|
| T2 | 450 | 440 | 10 | 2.222 | 1.142 |
| T3 | 450 | 440 | 10 | 2.222 | 1.777 |
| T4 | 450 | 444 | 6 | 1.333 | 1.410 |
| T5 | 450 | 444 | 6 | 1.333 | 1.585 |
| T6a | 450 | 441 | 9 | 2.000 | 1.442 |
| T6b | 450 | 441 | 9 | 2.000 | 1.431 |
| Total | 2700 | 2650 | 50 | 1.852 | - |

## Missing Sequences

| Trial | Failover | Failback |
|---|---|---|
| T2 | 26-30 | 155-159 |
| T3 | 26-30 | 155-159 |
| T4 | 26-30 | 160 |
| T5 | 25-29 | 157 |
| T6a | 26-29 | 152-156 |
| T6b | 26-30 | 157-160 |

A total of 29 packets were lost around failover and 21
around failback.

Missing sequences were checked against the complete ICMP
reply logs.

## Aggregate Timing

| Metric | Minimum | Median | Maximum |
|---|---:|---:|---:|
| Route failover (ms) | 10.397 | 11.136 | 11.523 |
| ICMP recovery (s) | 1.028 | 1.083 | 1.197 |
| Route failback (s) | 10.957 | 11.526 | 12.061 |

These values are descriptive results, not guaranteed
convergence times.

## Clock Consistency

| Trial | Wall-clock elapsed (s) | Monotonic elapsed (s) |
|---|---:|---:|
| T2 | 91.094516 | 91.094491 |
| T3 | 90.922119 | 90.922116 |
| T4 | 90.967919 | 90.967915 |
| T5 | 90.831291 | 92.374393 |
| T6a | 90.005244 | 92.583155 |
| T6b | 90.118601 | 92.761727 |

T5, T6a, and T6b show discrepancies between wall-clock
and monotonic elapsed time.

The cause has not been established. All runs are retained,
but aggregate timing results should be treated as exploratory.

For comparison, the three clock-consistent runs produced
median local failover of 11.258 ms and median ICMP recovery
of approximately 1.076 s.

## Routing Validation

| Destination | Primary cost | Backup cost | Restored cost |
|---|---:|---:|---:|
| Hub A loopback | 10 | 110 | 10 |
| BR03 loopback | 20 | 120 | 20 |

All six runs restored the primary route via 10.20.0.9
on eth1.

The Hub B adjacency was FULL in the backup snapshots.
Both BR02 adjacencies were FULL in all final snapshots.

## Findings

Local route replacement consistently preceded recovery
of end-to-end ICMP connectivity.

Failover losses were concentrated in groups of four or
five packets. Failback losses varied between one and
five packets.

The cause of the forwarding interruptions remains
unidentified. Packet capture across the affected path
is required before selecting a corrective action.

## Limitations

- Six runs on a single virtualized host.
- One administrative link failure scenario.
- No application-level availability measurements.
- Routing notifications collected from BR02 only.
- Runner timestamps include observation latency.
- ICMP sampling limits outage measurement resolution.
- Clock discrepancies in three runs remain unresolved.
- No BFD comparison has been performed.

## Result

Functional PASS for all six measured runs.

The baseline establishes repeatable routing recovery
under the tested conditions. It does not establish
production network performance or a service-level
availability guarantee.
