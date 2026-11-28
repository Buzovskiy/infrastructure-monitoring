#!/usr/bin/env python3
"""Reconcile a single Blackbox sidecar with a Docker application's network namespace."""
import argparse
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "infrastructure-monitoring-blackbox"
UNAVAILABLE = "127.0.0.1:1"


def docker(*args, env=None, check=True):
    result = subprocess.run(["docker", *args], env=env, check=False,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            universal_newlines=True, timeout=180)
    if check and result.returncode:
        raise RuntimeError("Docker command {!r} failed (exit {}): {}".format(
            result.args, result.returncode,
            result.stderr.strip() or result.stdout.strip() or "(no output)"))
    return result


def inspect(name):
    result = docker("inspect", "--type", "container", name, check=False)
    if result.returncode:
        if "No such" in result.stderr:
            return None
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)[0]


def compose(*args, env=None, check=True):
    return docker("compose", "-p", PROJECT, "-f",
                  str(ROOT / "blackbox/compose.yml"), *args, env=env, check=check)


def atomic_json(path, data):
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if path.exists() and path.read_text() == payload:
        return
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".sd-")
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(payload)
            os.fchmod(stream.fileno(), 0o644)
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def publish(cfg, address):
    folder = ROOT / "prometheus/file_sd"
    scope = cfg["scope"]
    common = {"scope": scope}
    atomic_json(folder / "exporter-application.json",
                [{"targets": [address], "labels": common}])
    probes = [
        ("tcp_connect", "1.1.1.1:443", "tcp"),
        ("dns_telegram", cfg["dns_resolver"], "dns"),
        ("telegram_https", "https://api.telegram.org/", "telegram"),
        ("http_2xx", "https://www.google.com/", "https"),
    ]
    atomic_json(folder / "probes-application.json", [
        {"targets": [target], "labels": dict(common, module=module,
          probe=probe, exporter_address=address)}
        for module, target, probe in probes
    ])


def namespace(container):
    return os.readlink("/proc/{}/ns/net".format(container["State"]["Pid"]))


def select_ip(container, network):
    networks = container["NetworkSettings"]["Networks"] or {}
    if network:
        if network not in networks:
            raise RuntimeError("Configured Docker network is missing")
        networks = {network: networks[network]}
    addresses = [item["IPAddress"] for item in networks.values()
                 if item.get("IPAddress")]
    if len(addresses) != 1:
        raise RuntimeError("Select exactly one IPv4 Docker network in local config")
    address = ipaddress.ip_address(addresses[0])
    if address.version != 4 or address.is_loopback:
        raise RuntimeError("Expected a non-loopback IPv4 address")
    return str(address)


def current_sidecar():
    result = docker("ps", "-a",
                    "--filter", "label=com.docker.compose.project=" + PROJECT,
                    "--filter", "label=com.docker.compose.service=blackbox",
                    "--filter", "label=com.docker.compose.oneoff=False",
                    "--format", "{{.ID}}")
    ids = result.stdout.split()
    if len(ids) > 1:
        raise RuntimeError("Multiple Blackbox sidecars found; inspect manually")
    return inspect(ids[0]) if ids else None


def reconcile(cfg):
    env = dict(os.environ, PROBE_CONTAINER_ID="unavailable", PROBE_IP="127.0.0.1")
    try:
        app = inspect(cfg["container"])
        if not app or not app["State"]["Running"]:
            publish(cfg, UNAVAILABLE)
            old = current_sidecar()
            if old and old["State"]["Running"]:
                docker("stop", old["Id"])
            print("Application unavailable; publishing failed scrape targets")
            return
        ip = select_ip(app, cfg.get("network", ""))
        env.update(PROBE_CONTAINER_ID=app["Id"], PROBE_IP=ip)
        old = current_sidecar()
        matches = (old and old["State"]["Running"]
                   and old["HostConfig"]["NetworkMode"] == "container:" + app["Id"]
                   and namespace(old) == namespace(app)
                   and "--web.listen-address={}:9115".format(ip) in old["Config"]["Cmd"])
        if not matches:
            publish(cfg, UNAVAILABLE)
            compose("up", "-d", "--no-deps", "--force-recreate", "blackbox", env=env)
        else:
            # Apply changed Compose settings without recreating an unchanged service.
            compose("up", "-d", "--no-deps", "blackbox", env=env)
        fresh = inspect(cfg["container"])
        sidecar = current_sidecar()
        if (not fresh or not fresh["State"]["Running"] or fresh["Id"] != app["Id"]
                or select_ip(fresh, cfg.get("network", "")) != ip
                or not sidecar or not sidecar["State"]["Running"]
                or namespace(fresh) != namespace(sidecar)):
            raise RuntimeError("Application network changed during reconciliation")
        publish(cfg, ip + ":9115")
        print("Blackbox targets reconciled")
    except Exception:
        publish(cfg, UNAVAILABLE)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path,
                        default=ROOT / "config/local/blackbox.json")
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", cfg["scope"]):
        raise ValueError("Invalid scope")
    if not cfg["container"] or not cfg["dns_resolver"]:
        raise ValueError("Container and DNS resolver are required")
    with open("/run/lock/" + PROJECT + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        reconcile(cfg)


if __name__ == "__main__":
    main()
