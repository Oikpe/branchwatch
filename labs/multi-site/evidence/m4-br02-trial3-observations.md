# M4 BR02 Primary-Link Failure - Trial 3

- Date: 2026-12-01
- Environment: Ubuntu 24.04 on WSL2
- Topology: m3-multi-site
- Runner: tests/m4_br02_trial.py
- Evidence: m4-br02-trial3-wsl2-2026-12-01-180259.txt

## Test

Repeat the Trial 2 failure scenario using the updated runner.
Probe count, probe interval, and nominal failure duration
remain unchanged.

## Results

| Metric | Result |
|---|---:|
| Observed local route failover | 11.523 ms |
| Link down to first ICMP reply | 1.090 s |
| Observed local route failback | 11.048 s |
| Route restoration to ICMP reply | 1.040 s |
| Packets transmitted | 450 |
| Packets received | 440 |
| Packet loss | 2.222% |
| Minimum RTT | 0.371 ms |
| Average RTT | 1.777 ms |
| Maximum RTT | 66.253 ms |

Missing sequences: 26-30 and 155-159.

Both OSPF neighbors were FULL in the final snapshot.
The primary route was restored through eth1 with OSPF cost 10.

## Comparison

The same two groups of missing ICMP sequences were observed
in Trials 2 and 3.

Observed route transition and connectivity recovery intervals
were similar across both trials.

The cause of the forwarding interruptions remains unknown.

## Clock Consistency

Wall-clock elapsed time: 90.922119 s.
Monotonic elapsed time: 90.922116 s.

No significant clock discrepancy was observed during the trial.
The exact timing of the reported host standby was not recorded.

## Limitations

- Only two measured trials have been completed.
- Timing represents runner observation time.
- Routing events were collected from BR02 only.
- SIGTERM cleanup has not been independently tested.
- OSPF adjacency validation remains manual.

## Result

Functional PASS.
Additional trials are required to characterize variability.
