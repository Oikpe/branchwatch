# Branch LAN access policy

Each FRR branch has a dedicated `inet branchwatch` nftables table in its
network namespace. The Ubuntu host's nft executable is used through
`nsenter -n`; no host firewall or FRR routing configuration is replaced.

LAN ingress (`eth3`) permits IPv4 HTTP to 10.30.0.10:8080 and ICMP echo
requests to that same host. WAN replies to the branch LAN must belong to
established inventory connections or related IPv4 traffic. Other LAN
forwarding and LAN-to-router input are dropped. Router-originated and
WAN-to-WAN traffic are outside this policy. IPv6 LAN forwarding is not
supported. This policy does not implement L2 isolation, TLS, or a general
production firewall.

From `labs/multi-site` with the lab running:

```sh
sudo bash security/test-policy.sh baseline
sudo bash security/policy.sh check
sudo bash security/policy.sh apply
sudo bash security/test-policy.sh enforced
```

The baseline assumes no BranchWatch policy has been installed. The test
covers both HTTP endpoints, service ICMP, six directed inter-branch ICMP
pairs, and each branch's own router management IP. Review deny counters
alongside test results. The management address is discovered at runtime.

Every apply checks all six rulesets before changing any branch; replacement
is atomic per namespace, not across all six. If an apply fails, inspect
output and use `sudo bash security/policy.sh remove` to remove this policy
from the running lab. Existing unrelated nftables tables remain untouched.

Rules live in container network namespaces and disappear on recreation.
After every clean Containerlab deployment, explicitly run `policy.sh apply`
again before exposing the lab to clients. This step is part of deployment,
not automatic Containerlab startup enforcement.
