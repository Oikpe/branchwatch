# Network architecture

## Scope

The six-branch topology extends the original three-branch pilot. It runs 15 topology nodes and 20 data-plane links on one WSL2 host. PostgreSQL, Zabbix server and its web frontend run separately from Containerlab.

```mermaid
flowchart TD
    A[Hub A - Nokia SR Linux] --- B[Hub B - FRRouting]
    B --- I[Inventory API - 10.30.0.10]
    subgraph Branch LANs
        R1[BR01] --- C1[Client 01]
        R2[BR02] --- C2[Client 02]
        R3[BR03] --- C3[Client 03]
        R4[BR04] --- C4[Client 04]
        R5[BR05] --- C5[Client 05]
        R6[BR06] --- C6[Client 06]
    end
    A --- R1 & R2 & R3 & R4 & R5 & R6
    B -.- R1 & R2 & R3 & R4 & R5 & R6
```

Solid hub-to-branch links are primary; dashed links are backup. The diagram is logical, not geographic.

## Router inventory

| Node | NOS | Role | Loopback / router ID |
| --- | --- | --- | --- |
| hub-a | SR Linux | Primary hub | 10.255.0.1/32 |
| hub-b | FRRouting | Secondary hub | 10.255.0.2/32 |
| br-01 | FRRouting | Branch | 10.255.0.11/32 |
| br-02 | FRRouting | Branch | 10.255.0.12/32 |
| br-03 | FRRouting | Branch | 10.255.0.13/32 |
| br-04 | FRRouting | Branch | 10.255.0.14/32 |
| br-05 | FRRouting | Branch | 10.255.0.15/32 |
| br-06 | FRRouting | Branch | 10.255.0.16/32 |

OSPFv2 uses a single area (0.0.0.0). Numbered point-to-point links have symmetric costs: 10 on the primary and inter-hub links, 100 on secondary links. BR02's primary link uses BFD with 1 s negotiated intervals and multiplier 3. LAN and loopback OSPF interfaces are passive.

## WAN addressing

| Subnet | Endpoint A | Address A | Endpoint B | Address B |
| --- | --- | --- | --- | --- |
| 10.20.0.0/30 | hub-a ethernet-1/1.0 | 10.20.0.1 | hub-b eth1 | 10.20.0.2 |
| 10.20.0.4/30 | hub-a ethernet-1/2.0 | 10.20.0.5 | br-01 eth1 | 10.20.0.6 |
| 10.20.0.8/30 | hub-a ethernet-1/3.0 | 10.20.0.9 | br-02 eth1 | 10.20.0.10 |
| 10.20.0.12/30 | hub-a ethernet-1/4.0 | 10.20.0.13 | br-03 eth1 | 10.20.0.14 |
| 10.20.0.16/30 | hub-b eth2 | 10.20.0.17 | br-01 eth2 | 10.20.0.18 |
| 10.20.0.20/30 | hub-b eth3 | 10.20.0.21 | br-02 eth2 | 10.20.0.22 |
| 10.20.0.24/30 | hub-b eth4 | 10.20.0.25 | br-03 eth2 | 10.20.0.26 |
| 10.20.0.28/30 | hub-a ethernet-1/5.0 | 10.20.0.29 | br-04 eth1 | 10.20.0.30 |
| 10.20.0.32/30 | hub-a ethernet-1/6.0 | 10.20.0.33 | br-05 eth1 | 10.20.0.34 |
| 10.20.0.36/30 | hub-a ethernet-1/7.0 | 10.20.0.37 | br-06 eth1 | 10.20.0.38 |
| 10.20.0.40/30 | hub-b eth5 | 10.20.0.41 | br-04 eth2 | 10.20.0.42 |
| 10.20.0.44/30 | hub-b eth6 | 10.20.0.45 | br-05 eth2 | 10.20.0.46 |
| 10.20.0.48/30 | hub-b eth7 | 10.20.0.49 | br-06 eth2 | 10.20.0.50 |

SR Linux-facing virtual links use MTU 9500 with FRR eth1 set to IP MTU 1500; other links use 1500. This preserves the interoperability configuration established in the pilot.

## LANs

The data center LAN is 10.30.0.0/24 (hub-b eth8). BR01–BR06 use 10.30.1.0/24–10.30.6.0/24 on eth3. Each gateway is .1 and endpoint is .10. The Inventory API listens on TCP 8080. Endpoint containers use `network-mode: none`, so client service traffic cannot bypass the routed WAN via a Docker management interface. Router management addresses are dynamic and separate from these prefixes.

Normal BR02 forwarding to the inventory subnet goes through Hub A and the inter-hub link, then Hub B; failure of eth1 shifts traffic directly to Hub B through eth2. Hub B remains a single point of failure for the service.

## Security and monitoring

The [branch firewall](../labs/multi-site/security/README.md) applies nftables rules in each branch network namespace. It allows HTTP and ICMP to the inventory host and stateful replies, drops other LAN forwarding and LAN-to-router input, and leaves router-originated and WAN-to-WAN traffic outside its scope.

The [collector](../monitoring/collector.md) executes CLI and probe commands via local Docker access, submits samples with zabbix_sender, and uses Zabbix for preprocessing, history and triggers. The [dashboard](../monitoring/dashboard.md) presents WAN topology, service health, HTTP latency and incidents. The inter-hub edge has no dedicated link trigger. No production remote collection transport is implemented.
