
import shlex
import subprocess
import threading
import time
from datetime import datetime

NODE = "clab-m3-multi-site-br-02"
SOURCE = "10.255.0.12"
TARGET = "10.255.0.1"

origin = time.monotonic_ns()
lock = threading.Lock()
streams = []


def log(tag, message):
    with lock:
        elapsed = (time.monotonic_ns() - origin) / 1e9
        print(f"{elapsed:12.6f} {tag:8} {message}", flush=True)


def run(args, check=True):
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
    if check:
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

    reader = threading.Thread(target=collect, daemon=True)
    streams.append((proc, reader))
    reader.start()
    return proc


pid = subprocess.check_output(
    ["docker", "inspect", "-f", "{{.State.Pid}}", NODE],
    text=True,
).strip()

if int(pid) <= 0:
    raise SystemExit("BR02 is not running")

ns = ["nsenter", "-t", pid, "-n", "--"]
route = ns + ["ip", "route", "get", TARGET, "from", SOURCE]


def snapshot(phase):
    log("PHASE", phase)
    selected = run(route, check=False)
    run([
        "docker", "exec", NODE, "vtysh",
        "-c", "show ip ospf neighbor",
        "-c", f"show ip route {TARGET}/32",
        "-c", "show ip route 10.255.0.13/32",
    ])
    return selected


restore_required = False

try:
    log("CLOCK", datetime.now().astimezone().isoformat())
    baseline = snapshot("BASELINE")

    if "via 10.20.0.9 dev eth1" not in baseline:
        raise RuntimeError("Unexpected baseline route")

    monitor = start_stream(
        "NETLINK",
        ns + ["stdbuf", "-oL", "ip", "-o", "-ts",
              "monitor", "link", "route"],
    )

    probe = start_stream(
        "ICMP",
        ns + ["stdbuf", "-oL", "ping", "-n", "-D", "-O",
              "-I", SOURCE, "-i", "0.2", "-c", "450", TARGET],
    )

    time.sleep(5)

    if monitor.poll() is not None or probe.poll() is not None:
        raise RuntimeError("Measurement process exited early")

    restore_required = True
    log("EVENT", "PRIMARY_DOWN_BEGIN")
    run(ns + ["ip", "link", "set", "dev", "eth1", "down"])
    log("EVENT", "PRIMARY_DOWN_END")

    restore_at = time.monotonic() + 15
    time.sleep(10)
    snapshot("BACKUP")
    time.sleep(max(0, restore_at - time.monotonic()))

    log("EVENT", "PRIMARY_UP_BEGIN")
    run(ns + ["ip", "link", "set", "dev", "eth1", "up"])
    log("EVENT", "PRIMARY_UP_END")
    restore_required = False

    log("ICMP", f"exit status: {probe.wait(timeout=100)}")

    if monitor.poll() is not None:
        raise RuntimeError("Route monitor exited early")

    snapshot("FINAL")
    log("CLOCK", datetime.now().astimezone().isoformat())

finally:
    try:
        if restore_required:
            subprocess.run(
                ns + ["ip", "link", "set", "dev", "eth1", "up"],
                check=True,
                timeout=5,
            )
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
