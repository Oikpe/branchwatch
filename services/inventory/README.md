# Inventory service

A read-only HTTP fixture with synthetic inventory records. Its purpose is to
exercise the routed data plane, not implement a production inventory system.

Build from the repository root before deploying the multi-site lab:

```sh
sudo docker build -t branchwatch-endpoint:0.1 services/inventory
```

The same image supplies the six client containers with curl and iproute2.
The service listens on TCP 8080: `/healthz` returns a health response and
`/api/v1/inventory` returns the fixture records. Requests are logged to stdout
with the client source address by the standard HTTP handler.

The clients and service use `network-mode: none` and a single data-plane
interface, eth1. Branch LANs are 10.30.1.0/24 through 10.30.6.0/24; the service
LAN is 10.30.0.0/24, attached to hub-b eth8. Each subnet uses .1 as its gateway
and .10 as its endpoint. LAN prefixes are advertised in OSPF area 0 through
passive interfaces; no OSPF neighbors are expected on the LANs.

The service is single-homed to hub-b. Branch uplink redundancy does not make
hub-b or the service itself redundant. Authentication, TLS, persistence,
segmentation and monitoring are outside this service fixture. The image is
built locally; its base tag and package versions are not digest-pinned.
