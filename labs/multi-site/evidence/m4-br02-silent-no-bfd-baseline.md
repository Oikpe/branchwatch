# BR02 silent primary-link failure without BFD

## Scope

Five completed trials on 2026-12-02 and 2026-12-03, using the three-branch
multi-site lab under WSL2. The primary link connects BR02 (FRRouting) `eth1`
to Hub A (Nokia SR Linux) `e1-3` (`ethernet-1/3.0` in SR Linux). The backup
path is through Hub B. OSPF hello/dead intervals are 10/40 s on the primary
BR02 interface. BFD is not enabled for this baseline.

This experiment tests bidirectional packet loss with carrier retained, unlike
the administrative link-down experiment in `m4-br02-baseline.md`. It measures
routing and ICMP reachability, not application availability.

## Method

- Runner: `../tests/m4_br02_trial.py --failure silent`.
- Runner SHA-256: `23ed643bba08a49f4a2beb7e40f6263aba38d725f62d155f0cfddb8aea84f669`.
- Probe: BR02 loopback `10.255.0.12` to Hub A loopback `10.255.0.1`,
  600 echo requests, nominal interval 0.2 s, 5 s before fault injection.
- Attach `clsact` to both primary-link endpoints after verifying their reciprocal
  interface indices, operational flags and initial `noqueue` state. Install
  ingress `matchall action drop` on each endpoint, in BR02 then Hub A order.
- Hold the fault for approximately 60 s after both filters are installed.
  Check backup route and link flags at approximately 50 s into the fault.
  Read both ingress counters before removing the owned qdiscs in reverse order.
- Collect BR02 netlink link/route events and poll OSPF neighbors approximately
  once per second during the failure and recovery. Confirm final primary
  route and both FULL adjacencies, original qdisc state and probe count.
- T1 used the Dec 2 deployment. T2–T5 used the Dec 3 fresh deployment.
  T3–T5 were run sequentially with 30 s cooldowns between those trials.

### Metric definitions

All differences below use the runner's monotonic receipt timestamps.

- Fault window: `SILENT_CLEAR_BEGIN - SILENT_DROP_END` (both filters installed,
  before either removal starts). This is the confirmed full-fault window;
  `SILENT_CLEAR_END - SILENT_DROP_END` also includes the removal interval.
- Route failover: first target route event via `10.20.0.21 dev eth2` minus
  `SILENT_DROP_END`.
- Adjacency loss: first sampled primary `absent` minus `SILENT_DROP_END`.
- ICMP recovery: first successful reply following the initial missing sequence
  range minus `SILENT_DROP_END`.
- Route failback: first target route event via `10.20.0.9 dev eth1` minus
  `SILENT_CLEAR_END`.
- Reply gap: successful reply timestamp after a missing sequence range minus
  successful reply timestamp before that range. This brackets an observed
  interruption, not an exact continuous outage duration.

## Results

### Routing and reachability timing (seconds)

| Trial | Full-fault window | Route failover | Adjacency loss observed | ICMP recovery | Route failback |
|---|---:|---:|---:|---:|---:|
| T1 | 60.006 | 36.829 | 37.398 | 37.863 | 6.981 |
| T2 | 60.013 | 39.840 | 39.973 | 40.943 | 10.022 |
| T3 | 60.005 | 38.217 | 38.761 | 39.242 | 8.339 |
| T4 | 60.011 | 39.220 | 39.572 | 40.743 | 9.391 |
| T5 | 60.010 | 39.690 | 40.695 | 40.942 | 9.833 |
| Median | 60.010 | 39.220 | 39.572 | 40.743 | 9.391 |
| Range | 60.005–60.013 | 36.829–39.840 | 37.398–40.695 | 37.863–40.943 | 6.981–10.022 |

The sampled adjacency loss can appear later than the route event because the
neighbor state is polled, not streamed. A sampled time beyond 40 s does not
establish an OSPF timer violation.

### ICMP and ingress counters

| Trial | TX | RX | Missing | Loss (%) | Host unreachable records | BR02 ingress drops | Hub A ingress drops |
|---|---:|---:|---:|---:|---:|---:|---:|
| T1 | 600 | 520 | 80 | 13.333 | 55 | 65 | 57 |
| T2 | 600 | 513 | 87 | 14.500 | 60 | 63 | 59 |
| T3 | 600 | 513 | 87 | 14.500 | 59 | 68 | 60 |
| T4 | 600 | 514 | 86 | 14.333 | 60 | 64 | 60 |
| T5 | 600 | 513 | 87 | 14.500 | 60 | 64 | 60 |
| Total | 3000 | 2573 | 427 | 14.233 | 294 | 324 | 296 |

Ingress counters include all matched traffic, not only ICMP. Host unreachable
records are not additional missing probes. All five ping summaries report exit
status 0, which establishes neither zero loss nor uninterrupted reachability.

| Trial | Failover missing sequences (count) | Failback missing sequences (count) | Failover reply gap (s) | Failback reply gap (s) |
|---|---|---|---:|---:|
| T1 | 26–101 (76) | 244–247 (4) | 37.928 | 1.054 |
| T2 | 26–108 (83) | 249–252 (4) | 40.974 | 1.065 |
| T3 | 25–106 (82) | 246–250 (5) | 39.409 | 1.281 |
| T4 | 25–106 (82) | 245–248 (4) | 40.944 | 1.057 |
| T5 | 25–107 (83) | 247–250 (4) | 41.117 | 1.058 |
| Median | — | — | 40.944 | 1.058 |

All 427 missing replies fall in the two observed interruption periods: 406
around failover, 21 around failback. The earlier administrative-failure
capture established an inter-hub forwarding loop in one separate run; the
present logs alone do not establish the cause of silent-failure failback loss.

## Measurement limitations

| Trial | Monotonic elapsed (s) | Wall elapsed (s) | Wall minus monotonic (s) | Ping reported time (s) |
|---|---:|---:|---:|---:|
| T1 | 146.153 | 141.602 | -4.551 | 141.425 |
| T2 | 149.143 | 143.911 | -5.232 | 142.453 |
| T3 | 149.231 | 141.806 | -7.425 | 140.925 |
| T4 | 149.806 | 143.732 | -6.074 | 142.253 |
| T5 | 149.744 | 142.136 | -7.607 | 142.152 |

- Wall and monotonic elapsed times disagree in every trial. The cause has not
  been established. Retain both measurements; do not treat monotonic timing
  as independently calibrated elapsed time or mix clock domains.
- The probe uses a nominal 200 ms interval. The actual run is longer than
  the nominal 120 s, and missing-probe counts cannot be converted into outage
  seconds by multiplying by 0.2. The local host-unreachable errors may affect
  probe pacing; their exact origin and mechanism require further evidence.
- Netlink and ICMP timestamps used for durations are userspace log receipt
  times. Neighbor polling has approximately one-second resolution plus command
  latency. Sub-second BFD results require particular caution.
- Filter installation and removal are sequential, not atomic. Installation
  takes 4.186–20.565 ms and removal 4.214–15.330 ms in these runs. These are
  event-bracket durations, not individual filter activation timestamps.
- Carrier state is verified at snapshots and BR02 link monitoring is recorded;
  the snapshots alone cannot prove continuous carrier state at both endpoints.
- Deployment and cooldown conditions are not identical across all five runs.
  These are descriptive lab observations, not a production SLA or statistical
  proof of improvement.

## Disposition

Functional baseline accepted: backup route selected, primary route restored,
both adjacencies FULL at completion, ingress drops on both endpoints and
cleanup verified. The observed recovery is much longer than the project's
10 s service-recovery target, but these ICMP tests are not service acceptance
measurements. Keep the original runner and raw files unchanged for comparison.
Before attributing improvement to BFD, verify the effective BFD configuration
and session state on both peers, check clock behavior, and repeat with the
same failure injection and probe method. BFD is not a fix for forwarding loops.

## Raw evidence

- `m4-br02-silent-no-bfd-trial1-2026-12-02-145618.txt`
- `m4-br02-silent-no-bfd-trial2-2026-12-03-094935.txt`
- `m4-br02-silent-no-bfd-trial3-2026-12-03-100039.txt`
- `m4-br02-silent-no-bfd-trial4-2026-12-03-100330.txt`
- `m4-br02-silent-no-bfd-trial5-2026-12-03-100622.txt`
