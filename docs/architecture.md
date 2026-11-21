
# Network Architecture

## Scope

BranchWatch models a multi-site enterprise WAN with redundant
connectivity between branch offices and two aggregation hubs.

The initial topology consists of three branches and two hubs.
The target topology consists of six branches.

## Design

- Primary hub: Nokia SR Linux
- Secondary hub: FRRouting
- Branch routers: FRRouting
- Routing protocol: OSPFv2, area 0
- WAN links: numbered point-to-point interfaces

Each branch has a connection to both hubs. An additional
inter-hub link provides an alternate path between the hubs.

## Routing policy

| Link | OSPF cost |
| Inter-hub | 10 |
| Primary branch uplink | 10 |
| Secondary branch uplink | 100 |

Costs are configured consistently at both ends of each link.
Path selection follows the lowest cumulative OSPF cost.

## Router inventory

| Node | Network OS | Role | Loopback / Router ID |
| hub-a | SR Linux | Primary hub | 10.255.0.1/32 |
| hub-b | FRRouting | Secondary hub | 10.255.0.2/32 |
| br-01 | FRRouting | Branch | 10.255.0.11/32 |
| br-02 | FRRouting | Branch | 10.255.0.12/32 |
| br-03 | FRRouting | Branch | 10.255.0.13/32 |

## WAN addressing

All transit links use /30 subnets from 10.20.0.0/24.
Branch uplinks use eth1 for the primary path and eth2
for the secondary path.

| Subnet | Node A | Interface A | Address A | Node B | Interface B | Address B |
| 10.20.0.0/30 | hub-a | ethernet-1/1.0 | 10.20.0.1 | hub-b | eth1 | 10.20.0.2 |
| 10.20.0.4/30 | hub-a | ethernet-1/2.0 | 10.20.0.5 | br-01 | eth1 | 10.20.0.6 |
| 10.20.0.8/30 | hub-a | ethernet-1/3.0 | 10.20.0.9 | br-02 | eth1 | 10.20.0.10 |
| 10.20.0.12/30 | hub-a | ethernet-1/4.0 | 10.20.0.13 | br-03 | eth1 | 10.20.0.14 |
| 10.20.0.16/30 | hub-b | eth2 | 10.20.0.17 | br-01 | eth2 | 10.20.0.18 |
| 10.20.0.20/30 | hub-b | eth3 | 10.20.0.21 | br-02 | eth2 | 10.20.0.22 |
| 10.20.0.24/30 | hub-b | eth4 | 10.20.0.25 | br-03 | eth2 | 10.20.0.26 |

## MTU

All routed WAN interfaces use an IP MTU of 1500 bytes.

SR Linux-facing links retain a larger virtual link MTU,
with the FRR interface MTU explicitly set to 1500.

This follows the interoperability baseline, where a mismatched
IP MTU prevented OSPF adjacency from reaching FULL state.

Applying a physical port MTU of 1500 on SR Linux also caused
its routed subinterface to become operationally down.

The multi-site implementation must validate these settings
on every SR Linux-facing link.

## Design constraints

- All nodes run within a single virtualized host.
- Physical hardware failures are outside the current test scope.
- The initial deployment uses a single OSPF area.
- Branch LANs and monitoring are not yet implemented.

## Status

Design proposed. Multi-site deployment and validation pending.

The two-router FRR/SR Linux interoperability baseline was
validated in commit 53184d9.
