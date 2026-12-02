# BR02 Forwarding Interruption Investigation

Date: 2026-12-02
Baseline commit: 08facac
Topology: m3-multi-site

## Objective

Investigate the packet loss observed during primary-link
failure and restoration in the BR02 baseline experiments.

## Capture Method

Capture traffic from the BR02 and Hub B network namespaces
using tcpdump 4.99.4 and LINUX_SLL2.

The capture filter includes ARP, OSPF, and ICMP traffic
between 10.255.0.12 and 10.255.0.1.

The existing M4 trial runner was used without modification.

| Node | Interface | Index | Peer |
|---|---|---:|---|
| BR02 | eth1 | 11 | Hub A |
| BR02 | eth2 | 19 | Hub B |
| Hub B | eth1 | 15 | Hub A |
| Hub B | eth3 | 18 | BR02 |

## Capture Integrity

| Node | Captured packets | Kernel drops |
|---|---:|---:|
| BR02 | 981 | 0 |
| Hub B | 932 | 0 |

Both PCAP files were readable.

## Experiment Result

- ICMP identifier: 42496
- Transmitted: 450
- Received: 441
- Lost: 9 (2%)
- Mean RTT: 1.942 ms
- Missing sequences: 26-30 and 154-157

Both OSPF adjacencies and the primary route were restored
by the final routing snapshot.

## Failover

Sequences 26-30 were observed leaving BR02 eth2,
entering Hub B eth3, and leaving Hub B eth1 toward Hub A.

No matching echo replies were observed at either
capture node.

Sequence 31 completed successfully over the backup path.

The exact location and cause of the failover losses
remain unresolved.

## Failback

Sequences 154-157 left BR02 through eth1.

The corresponding echo replies repeatedly entered and
left Hub B through eth1, the inter-hub interface.

| Sequence | IPv4 ID | Ingress | Egress | TTL |
|---|---:|---:|---:|---|
| 154 | 61446 | 32 | 32 | 64-1 |
| 155 | 61496 | 32 | 32 | 64-1 |
| 156 | 61507 | 32 | 32 | 64-1 |
| 157 | 61510 | 32 | 32 | 64-1 |

For each sequence, all 64 observations retained the
same IPv4 ID and showed consecutive TTL decrements.

Sequence 154 was observed on the inter-hub link from
13:35:56.788626 to 13:35:56.791214, an interval of 2.588 ms.

This interval describes one looping packet, not the
duration of the entire forwarding inconsistency.

Sequence 158 completed successfully over the primary path.

## Reproduction

From this evidence directory:

    tcpdump -nn -tttt -e -v -r hub-b.pcap \
      'icmp and src host 10.255.0.1 and dst host 10.255.0.12 and icmp[0] = 0 and icmp[4:2] = 42496 and icmp[6:2] = 154'

Repeat for sequences 155, 156, and 157.

The interface index must be interpreted using
hub-b-interfaces.txt rather than the host interface names.

## Assessment

A transient forwarding loop between Hub A and Hub B
was confirmed on the return path during failback.

The packet observations are consistent with a temporary
disagreement between the hubs' forwarding states.

The precise order and timing of their FIB updates were
not recorded.

## Limitations

- One instrumented diagnostic run.
- No capture from inside Hub A.
- ICMP Time Exceeded messages were not verified.
- Failover loss mechanism remains unresolved.
- Wall-clock and monotonic elapsed times differ by
  approximately 1.762 seconds.
- No corrective configuration has been evaluated.

## Disposition

Preserve the captures and retain the microloop as a
known limitation of the current topology during
reconvergence.

Do not modify OSPF timers based solely on this experiment.

## Reference

RFC 5715, A Framework for Loop-Free Convergence,
Sections 1 and 2.
https://www.rfc-editor.org/rfc/rfc5715.html
