# Deployment and operations

## Prerequisites

A Linux lab host with Docker Engine, Docker Compose v2-compatible CLI, Containerlab, Python 3, Bash, curl, openssl, iproute2, nftables and nsenter (util-linux). For the persistent collector, systemd must be running. Tested on Ubuntu 24.04 under WSL2 with Containerlab 0.83.0, FRR 10.7.1, Nokia SR Linux 26.7.2-519 and Zabbix 7.0.32. Sufficient RAM and access to the configured image registries are required. Commands assume the repository root unless otherwise noted. Root/Docker access is powerful; use a dedicated lab host.

## 1. Network and service

```sh
sudo docker build -t branchwatch-endpoint:0.1 services/inventory
cd labs/multi-site
sudo containerlab deploy -t multi-site.clab.yml
```

Wait for routing convergence and check all eight routers. Both hubs should have seven FULL neighbors, each branch two. BR02 BFD should be up.

```sh
for node in hub-b br-01 br-02 br-03 br-04 br-05 br-06; do
    sudo docker exec "clab-m3-multi-site-$node" vtysh -c 'show ip ospf neighbor'
done
sudo docker exec clab-m3-multi-site-hub-a sr_cli 'show network-instance default protocols ospf neighbor'
sudo docker exec clab-m3-multi-site-br-02 vtysh -c 'show bfd peers'
```

Apply the branch firewall before using the lab. The optional baseline test is only for an isolated lab with no existing policy.

```sh
sudo bash security/policy.sh check && sudo bash security/policy.sh apply
sudo bash security/test-policy.sh enforced
cd ../..
```

Expect `failures=0`. See the security README for rollback.

## 2. Monitoring stack

```sh
cd monitoring
(umask 077; test -e .env || printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
sudo docker compose config --quiet && sudo docker compose up -d
sudo docker compose ps
cd ..
```

Open `http://localhost:8081` on the host (WSL localhost forwarding must work). Fresh Zabbix installations use `Admin` / `zabbix`; change the password. Create a temporary Admin API token under Users → API tokens. Do not store credentials in Git. The database password must be preserved when reusing the volume.

```bash
read -rsp 'Zabbix API token: ' ZABBIX_API_TOKEN
echo
export ZABBIX_API_TOKEN
python3 monitoring/provision.py
python3 monitoring/dashboard.py
unset ZABBIX_API_TOKEN
```

Revoke the provisioning token when finished. Existing named objects are reused, not fully reconciled. After the Zabbix configuration cache refreshes:

```sh
sudo python3 monitoring/collect.py --once
```

A healthy lab should submit 75 values, with zero errors and zero failed submissions. Check Latest data for actual values and freshness. Open Dashboards → BranchWatch - Network Operations. Default Zabbix host agent warnings are separate from BranchWatch.

## 3. Persistent collector

Stop any foreground collector before enabling the service. Run from the repository root:

```sh
sed "s|@PROJECT_ROOT@|$PWD|g" monitoring/branchwatch-collector.service.in |
    sudo tee /etc/systemd/system/branchwatch-collector.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now branchwatch-collector
sudo journalctl -u branchwatch-collector -n 10 --no-pager
```

The collector uses root for local Docker access, requires no API token, and must not run in parallel with a manual collector. It does not start the network or Compose stack automatically.

## 4. Redeploy and stop

For a clean lab redeployment, stop the collector, destroy the lab with cleanup, deploy again, wait for routing to converge, reapply firewall policy and repeat the security regression. Then start the collector. Preserve the monitoring database during this process.

```sh
sudo systemctl stop branchwatch-collector
cd labs/multi-site
sudo containerlab destroy -t multi-site.clab.yml --cleanup
sudo containerlab deploy -t multi-site.clab.yml
```

After convergence:

```sh
sudo bash security/policy.sh check && sudo bash security/policy.sh apply
sudo bash security/test-policy.sh enforced
sudo systemctl start branchwatch-collector
```

For shutdown, stop the collector and destroy the lab, then run `sudo docker compose down` from `monitoring/`. Do not use `down -v` unless intentionally deleting the Zabbix database and history.
