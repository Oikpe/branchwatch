# BR02 silent primary-link failure with BFD

## Scope and configuration

Five trials on 2026-12-03, compared with the five trials in
[m4-br02-silent-no-bfd-baseline.md](m4-br02-silent-no-bfd-baseline.md)
(commit `3fd8501`). Both cohorts use the three-branch WSL2 lab, FRRouting
10.7.1 and Nokia SR Linux 26.7.2-519. The fault is bidirectional ingress
packet dropping on BR02 `eth1` and Hub A `e1-3`, without administrative
link shutdown. The backup route is through Hub B.

Enable `bfdd` only on BR02. Bind profile `br02-primary` to OSPF on `eth1`
with both `ip ospf bfd` and `ip ospf bfd profile br02-primary`. On Hub A,
enable BFD on `ethernet-1/3.0` and subscribe OSPF to failure detection.
The initial 250 ms request was overridden by SR Linux to a minimum of
1,000,000 us in this runtime. The final configuration uses 1000 ms on FRR
and 1,000,000 us on SR Linux in both directions, multiplier 3, without echo
transmission. OSPF costs and hello/dead intervals are unchanged.

Runtime inspection showed both peers UP, SR Linux subscribed protocol
`OSPF-0`, negotiated 1 s intervals and FRR detection timeout 3000 ms.
The configured timeout is not a measured BFD state-transition time.

## Method

Use the same runner as the baseline: `../tests/m4_br02_trial.py --failure silent`.
SHA-256: `23ed643bba08a49f4a2beb7e40f6263aba38d725f62d155f0cfddb8aea84f669`.
Send 600 echo requests from BR02 loopback `10.255.0.12` to Hub A loopback
`10.255.0.1`, nominal interval 0.2 s. Inject the fault after 5 s, retain
both filters for about 60 s, validate the backup path, remove the filters,
and verify primary route and OSPF recovery. The with-BFD batch uses 30 s
cooldowns and captures FRR peer state before and after each run. All five
batch runs completed with the UP checks and primary-endpoint qdisc checks
passing. The state files are retained for review.

Metric definitions follow the baseline report. Route failover is measured
from `SILENT_DROP_END` to the first target route event via eth2; route
failback from `SILENT_CLEAR_END` to the first target route event via eth1.
The full-fault window ends at `SILENT_CLEAR_BEGIN`. Reply gaps are bounded
by successful replies on either side of each missing sequence range. All
these timing differences use runner monotonic receipt timestamps.

## With-BFD results

### Routing timing (seconds)

| Trial | Full-fault window | Route failover | OSPF loss observed | Route failback |
|---|---:|---:|---:|---:|
| T1 | 60.013 | 2.750 | 3.269 | 0.920 |
| T2 | 60.015 | 2.677 | 3.274 | 6.786 |
| T3 | 60.011 | 2.989 | 3.270 | 2.701 |
| T4 | 60.012 | 2.405 | 3.229 | 8.794 |
| T5 | 60.013 | 2.826 | 3.273 | 3.802 |
| Median | 60.013 | 2.750 | 3.270 | 3.802 |
| Range | 60.011–60.015 | 2.405–2.989 | 3.229–3.274 | 0.920–8.794 |

OSPF loss is sampled, not a direct BFD detection timestamp. The difference
between the sampled adjacency event and the route event includes polling
and command latency.

### ICMP and ingress counters

| Trial | TX | RX | Missing | Loss (%) | BR02 ingress drops | Hub A ingress drops |
|---|---:|---:|---:|---:|---:|---:|
| T1 | 600 | 578 | 22 | 3.667 | 36 | 24 |
| T2 | 600 | 579 | 21 | 3.500 | 35 | 24 |
| T3 | 600 | 577 | 23 | 3.833 | 37 | 26 |
| T4 | 600 | 579 | 21 | 3.500 | 33 | 22 |
| T5 | 600 | 578 | 22 | 3.667 | 33 | 25 |
| Total | 3000 | 2891 | 109 | 3.633 | 174 | 121 |

All five ping summaries reported exit status 0 and no positive error count.
Ingress counters include all matching packets, not only ICMP.

| Trial | Failover missing sequences (count) | Failback missing sequences (count) | Failover reply gap (s) | Failback reply gap (s) |
|---|---|---|---:|---:|
| T1 | 26–42 (17) | 323–327 (5) | 3.811 | 1.265 |
| T2 | 26–42 (17) | 352–355 (4) | 3.799 | 1.048 |
| T3 | 26–44 (19) | 331–334 (4) | 4.227 | 1.052 |
| T4 | 26–41 (16) | 360–364 (5) | 3.579 | 1.267 |
| T5 | 26–43 (18) | 337–340 (4) | 4.003 | 1.048 |
| Median | — | — | 3.811 | 1.052 |

The missing sequence counts reconcile with every ping summary: 87 missing
replies around failover and 22 around failback.

## Comparison with the no-BFD baseline

| Metric | Without BFD | With BFD |
|---|---:|---:|
| Trials | 5 | 5 |
| Median route failover (s) | 39.220 | 2.750 |
| Route failover range (s) | 36.829–39.840 | 2.405–2.989 |
| Median route failback (s) | 9.391 | 3.802 |
| Median failover reply gap (s) | 40.944 | 3.811 |
| Median failback reply gap (s) | 1.058 | 1.052 |
| Total missing replies | 427 | 109 |
| Aggregate loss (%) | 14.233 | 3.633 |
| Failover missing replies | 406 | 87 |
| Failback missing replies | 21 | 22 |

Observed median route failover was 92.99% lower and median failover reply
gap was 90.69% lower with BFD. The number of missing replies was 74.47%
lower (318 fewer probes). These are descriptive comparisons of the two
cohorts, not calibrated performance guarantees or causal effect estimates.
The failback interruption remains: the two cohorts have similar failback
reply gaps and missing counts. BFD is not a forwarding-loop prevention
mechanism. The cause of these particular failback losses was not established
by packet capture in these trials.

## Timing and limitations

| Trial | Monotonic elapsed (s) | Wall elapsed (s) | Wall minus monotonic (s) | Ping reported time (s) |
|---|---:|---:|---:|---:|
| T1 | 124.175 | 121.012 | -3.163 | 119.862 |
| T2 | 124.063 | 121.641 | -2.421 | 119.850 |
| T3 | 123.883 | 120.770 | -3.114 | 120.015 |
| T4 | 123.960 | 120.883 | -3.077 | 120.018 |
| T5 | 123.923 | 120.874 | -3.049 | 120.035 |

- The WSL2 clock discrepancy persists. A separate nominal 60 s sleep
  measured 60.011739 s monotonic, 58.480209 s monotonic raw, 58.363354 s
  realtime and 58.596919 s Windows Stopwatch (including invocation overhead).
  Its cause remains unresolved; the NTP-isolation result was not recorded.
  Do not correct the trial timestamps using a single inferred clock ratio.
- Ping reported duration differs between cohorts: 140.925–142.453 s without
  BFD versus 119.850–120.035 s with BFD. Nominal probe settings are identical,
  but actual pacing is not. Missing counts and loss percentages should not
  be interpreted as equal-rate outage-duration estimates.
- The baseline spans two deployments; with-BFD trials use a separate
  deployment. Cooldown conditions also differ in the baseline. This is not
  a randomized experiment.
- Filters are installed and removed sequentially. Snapshot checks cannot
  prove continuous carrier state at both endpoints. Netlink and ping timing
  use userspace receipt timestamps; adjacency sampling is roughly 1 s.
- BFD state snapshots bracket trials rather than directly measure detection.
  The benchmark covers one primary link and ICMP, not all branches or actual
  API service availability. No production SLA is established.

## Disposition

The five with-BFD runs completed with backup route selection, primary route
restoration, both OSPF adjacencies FULL and clean primary endpoint qdiscs.
The batch's FRR pre/post peer-UP checks passed. The comparison establishes
functional BFD-assisted recovery in this lab and a substantial observed
reduction in failover time. No additional timer tuning is required for the
MVP. Retain the unresolved clock limitation and failback interruption;
validate application recovery and monitoring alerts during later integration.

## Raw evidence

| Trial | Experiment log | FRR pre/post state log |
|---|---|---|
| T1 | `m4-br02-silent-with-bfd-trial1-2026-12-03-222903.txt` | `m4-br02-bfd-state-trial1-2026-12-03-222903.txt` |
| T2 | `m4-br02-silent-with-bfd-trial2-2026-12-03-223133.txt` | `m4-br02-bfd-state-trial2-2026-12-03-223133.txt` |
| T3 | `m4-br02-silent-with-bfd-trial3-2026-12-03-223404.txt` | `m4-br02-bfd-state-trial3-2026-12-03-223404.txt` |
| T4 | `m4-br02-silent-with-bfd-trial4-2026-12-03-223634.txt` | `m4-br02-bfd-state-trial4-2026-12-03-223634.txt` |
| T5 | `m4-br02-silent-with-bfd-trial5-2026-12-03-223905.txt` | `m4-br02-bfd-state-trial5-2026-12-03-223905.txt` |
