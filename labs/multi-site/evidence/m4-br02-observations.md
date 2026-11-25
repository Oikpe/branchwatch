# M4 BR02 Primary-Link Failure — Trial 1

Date: 2026-11-25
Topology: m3-multi-site

## Test

Administratively disable BR02 eth1, then restore it.
Continuous ICMP probe from 10.255.0.12 to 10.255.0.1
at 0.5-second intervals.

## Observations

- Before failure: Hub A and Hub B neighbors FULL.
- Primary route to Hub A: via 10.20.0.9, eth1, metric 10.
- After eth1 down: Hub A adjacency lost; Hub B remained FULL.
- Backup route to Hub A: via 10.20.0.21, eth2, metric 110.
- After eth1 up: both neighbors returned to FULL.
- Primary route restored via eth1, metric 10.

## ICMP Sequence Analysis

- Observed sequence range: 0–782.
- Replies recorded: 779.
- Missing sequences: 185–186 and 217–218.
- Total missing: 4 of 783 sequence positions (~0.51%).

## Limitations

The ping summary was not captured.
Per-packet timestamps were not recorded.
The missing replies cannot be assigned conclusively
to failover or failback.
OSPF convergence time was not measured.
