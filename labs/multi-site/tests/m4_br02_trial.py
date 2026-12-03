import argparse
import re
import shlex
import signal
import subprocess
import threading
import time
from datetime import datetime

NODE = "clab-m3-multi-site-br-02"
HUB_A = "clab-m3-multi-site-hub-a"
SOURCE = "10.255.0.12"
TARGET = "10.255.0.1"

parser = argparse.ArgumentParser()
parser.add_argument("--failure", choices=["link", "silent"], default="link")
args = parser.parse_args()
silent = args.failure == "silent"
probe_count = 600 if silent else 450

origin = time.monotonic_ns()
lock = threading.Lock()
streams = []
owned_qdiscs = []
probe_summary = []


def log(tag, message):
    with lock:
        elapsed = (time.monotonic_ns() - origin) / 1e9
        print(f"{elapsed:12.6f} {tag:8} {message}", flush=True)


def run(args):
    log("COMMAND", shlex.join(args))
    result = subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=5,
    )
    for line in result.stdout.splitlines():
        log("OUTPUT", line)
    log("EXIT", str(result.returncode))
    result.check_returncode()
    return result.stdout


def start_stream(tag, args):
    log("START", shlex.join(args))
    proc = subprocess.Popen(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        start_new_session=True,
    )

    def collect():
        for line in proc.stdout:
            log(tag, line.rstrip())
            if tag == "ICMP" and "packets transmitted" in line:
                probe_summary.append(line.strip())

    reader = threading.Thread(target=collect, daemon=True)
    streams.append((proc, reader))
    reader.start()
    return proc


def namespace(node):
    pid = run(["docker", "inspect", "-f", "{{.State.Pid}}", node]).strip()
    if int(pid) <= 0:
        raise RuntimeError(f"{node} is not running")
    return ["nsenter", "-t", pid, "-n", "--"]


def neighbor_states(output):
    states = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[0] in ("10.255.0.1", "10.255.0.2"):
            states[fields[0]] = fields[2]
    return states.get("10.255.0.1", "absent"), states.get("10.255.0.2", "absent")


def sample_neighbors():
    output = subprocess.check_output(
        ["docker", "exec", NODE, "vtysh", "-c", "show ip ospf neighbor"],
        text=True,
        stderr=subprocess.STDOUT,
        timeout=5,
    )
    primary, backup = neighbor_states(output)
    log("OSPF", f"primary={primary} backup={backup}")
    return primary, backup


def require_neighbors(primary_full):
    primary, backup = sample_neighbors()
    if backup != "Full/-" or (primary == "Full/-") != primary_full:
        raise RuntimeError("Unexpected OSPF adjacency state")


def sample_until(deadline, monitor, probe):
    while time.monotonic() < deadline:
        if monitor.poll() is not None or probe.poll() is not None:
            raise RuntimeError("Measurement process exited early")
        sample_neighbors()
        time.sleep(min(1, max(0, deadline - time.monotonic())))


def snapshot(phase, expected_route):
    log("PHASE", phase)
    selected = run(ns + ["ip", "route", "get", TARGET, "from", SOURCE])
    run([
        "docker", "exec", NODE, "vtysh",
        "-c", "show ip ospf neighbor",
        "-c", f"show ip route {TARGET}/32",
        "-c", "show ip route 10.255.0.13/32",
    ])
    if expected_route not in selected:
        raise RuntimeError(f"{phase}: unexpected forwarding route")


def check_links(endpoints):
    links = [
        run(netns + ["ip", "-o", "link", "show", "dev", device])
        for netns, device in endpoints
    ]
    for link in links:
        flags = link.split("<", 1)[1].split(">", 1)[0].split(",")
        if not {"UP", "LOWER_UP"}.issubset(flags):
            raise RuntimeError("Primary link is not operational")
    br_index = links[0].split(":", 1)[0].strip()
    ha_index = links[1].split(":", 1)[0].strip()
    if (f"eth1@if{ha_index}:" not in links[0]
            or f"e1-3@if{br_index}:" not in links[1]):
        raise RuntimeError("Primary interface mapping mismatch")


def prepare_silent_failure(endpoints):
    check_links(endpoints)
    for netns, device in endpoints:
        qdisc = run(netns + ["tc", "qdisc", "show", "dev", device])
        if len(qdisc.splitlines()) != 1 or not qdisc.startswith("qdisc noqueue 0: root"):
            raise RuntimeError(f"Unexpected existing qdisc on {device}")
    for netns, device in endpoints:
        run(netns + ["tc", "qdisc", "add", "dev", device, "clsact"])
        owned_qdiscs.append((netns, device))


def remove_qdiscs():
    failures = []
    for netns, device in reversed(owned_qdiscs[:]):
        try:
            run(netns + ["tc", "qdisc", "del", "dev", device, "clsact"])
            owned_qdiscs.remove((netns, device))
        except Exception as exc:
            failures.append(f"{device}: {exc}")
    if failures:
        raise RuntimeError("Qdisc cleanup failed: " + "; ".join(failures))


def terminate(signum, _frame):
    raise SystemExit(128 + signum)


signal.signal(signal.SIGTERM, terminate)
restore_required = False

try:
    log("CLOCK", datetime.now().astimezone().isoformat())
    log("MODE", args.failure)
    ns = namespace(NODE)
    snapshot("BASELINE", "via 10.20.0.9 dev eth1")
    if silent:
        require_neighbors(primary_full=True)
        endpoints = [(ns, "eth1"), (namespace(HUB_A), "e1-3")]
        prepare_silent_failure(endpoints)

    monitor = start_stream(
        "NETLINK", ns + ["stdbuf", "-oL", "ip", "-o", "-ts", "monitor", "link", "route"],
    )
    probe = start_stream(
        "ICMP", ns + ["stdbuf", "-oL", "ping", "-n", "-D", "-O",
                      "-I", SOURCE, "-i", "0.2", "-c", str(probe_count), TARGET],
    )
    time.sleep(5)
    if monitor.poll() is not None or probe.poll() is not None:
        raise RuntimeError("Measurement process exited early")

    if silent:
        log("EVENT", "SILENT_DROP_BEGIN")
        for netns, device in endpoints:
            run(netns + ["tc", "filter", "add", "dev", device, "ingress",
                         "protocol", "all", "matchall", "action", "drop"])
        log("EVENT", "SILENT_DROP_END")
        restore_at = time.monotonic() + 60
        sample_until(restore_at - 10, monitor, probe)
        snapshot("BACKUP", "via 10.20.0.21 dev eth2")
        require_neighbors(primary_full=False)
        check_links(endpoints)
        sample_until(restore_at, monitor, probe)
        for netns, device in endpoints:
            stats = run(netns + ["tc", "-s", "filter", "show", "dev", device, "ingress"])
            if not re.search(r"\bdropped [1-9][0-9]*\b", stats):
                raise RuntimeError(f"No recorded ingress drops on {device}")
        log("EVENT", "SILENT_CLEAR_BEGIN")
        remove_qdiscs()
        log("EVENT", "SILENT_CLEAR_END")
        for netns, device in endpoints:
            qdisc = run(netns + ["tc", "qdisc", "show", "dev", device])
            if len(qdisc.splitlines()) != 1 or not qdisc.startswith("qdisc noqueue 0: root"):
                raise RuntimeError(f"Unexpected qdisc after cleanup on {device}")
        check_links(endpoints)
        deadline = time.monotonic() + 100
        while probe.poll() is None:
            if monitor.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError("Recovery monitoring failed or timed out")
            sample_neighbors()
            time.sleep(1)
    else:
        restore_required = True
        log("EVENT", "PRIMARY_DOWN_BEGIN")
        run(ns + ["ip", "link", "set", "dev", "eth1", "down"])
        log("EVENT", "PRIMARY_DOWN_END")
        restore_at = time.monotonic() + 15
        time.sleep(10)
        snapshot("BACKUP", "via 10.20.0.21 dev eth2")
        time.sleep(max(0, restore_at - time.monotonic()))
        log("EVENT", "PRIMARY_UP_BEGIN")
        run(ns + ["ip", "link", "set", "dev", "eth1", "up"])
        log("EVENT", "PRIMARY_UP_END")
        restore_required = False

    status = probe.wait(timeout=100)
    log("ICMP", f"exit status: {status}")
    if status != 0:
        raise RuntimeError(f"ICMP probe exited with status {status}")
    streams[-1][1].join(timeout=3)
    if silent and (len(probe_summary) != 1 or not probe_summary[0].startswith(f"{probe_count} packets transmitted,")):
        raise RuntimeError("Unexpected ICMP transmitted count")
    if monitor.poll() is not None:
        raise RuntimeError("Route monitor exited early")
    snapshot("FINAL", "via 10.20.0.9 dev eth1")
    if silent:
        require_neighbors(primary_full=True)
    log("CLOCK", datetime.now().astimezone().isoformat())
finally:
    try:
        if owned_qdiscs:
            remove_qdiscs()
        if restore_required:
            run(ns + ["ip", "link", "set", "dev", "eth1", "up"])
            log("CLEANUP", "Primary interface restored")
    finally:
        for proc, reader in streams:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            reader.join(timeout=3)
