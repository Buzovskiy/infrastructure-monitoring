# Blackbox Exporter

Phase 2 monitors one IPv4 Docker application. The sidecar shares the application's network namespace via container ID, but not its filesystem or environment. It binds only to the selected application bridge IP on port 9115, with no published port. Prometheus on the host scrapes that address directly; Docker FORWARD/NAT failure can therefore leave the scrape path working while the outbound probes fail. Host INPUT rules or broken bridge connectivity can still break scraping.

## Security and prerequisites

Use a trusted, root-controlled deployment directory outside a web document root. The reconciliation script controls Docker and must not run as root from a user-writable checkout. Port 9115 must be unused in the application namespace. The exporter has no authentication in this initial version: peers with access to the bridge IP can invoke probes (including arbitrary reachable targets). Use only on a trusted bridge; do not expose it to untrusted peers or public routing. No firewall rules are changed. If this condition is not met, configure authentication or network restrictions before deployment.

Docker Engine, Compose v2 and Python 3.7+ are required. The Docker embedded resolver is normally 127.0.0.11 on user-defined bridges; override dns_resolver locally if needed. Sharing the namespace does not reproduce application-specific proxies, DNS settings, certificates or Python HTTP client behavior.

## Configure

```sh
mkdir -p config/local
cp config/blackbox.example.json config/local/blackbox.json
chmod 600 config/local/blackbox.json
docker inspect --format '{{json .NetworkSettings.Networks}}' YOUR_CONTAINER
```

Edit config/local/blackbox.json. Set container to its stable Docker container name. If it has multiple IPv4 networks, set network to the desired network name; otherwise leave network empty. Use a non-sensitive scope label. The config and generated discovery files are ignored by Git.

```sh
docker compose config --quiet
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
python3 scripts/reconcile-blackbox.py
docker compose kill -s SIGHUP prometheus
```

The script uses a separate Compose project so the main stack can be managed independently. It checks the container ID, running state, network namespace inode and IP, recreates only the exporter when needed and atomically updates file-based service discovery. Missing applications or reconciliation failures publish failed scrape targets on 127.0.0.1:1 rather than silently removing targets. Reconciliation is eventual, not instantaneous. The script does not restart or modify the application.

## Verify

```sh
docker ps --filter label=com.docker.compose.project=infrastructure-monitoring-blackbox
curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=probe_success' | python3 -m json.tool
curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=up' | python3 -m json.tool
```

After at least one scrape interval, expect four probe_success samples and healthy scrape targets. The Telegram probe checks HTTPS reachability without credentials; accepted redirects and 404 do not verify authenticated bot operations. DNS tests an explicit A query against the configured resolver; TCP tests 1.1.1.1:443. Google checks external HTTPS. A failure may be specific to an endpoint and does not by itself prove an internet-wide outage.

## Automatic reconciliation

Only enable the timer from a root-controlled checkout at /opt/infrastructure-monitoring (including all parent directories). If using a different trusted directory, edit WorkingDirectory and ExecStart accordingly. Do not run two Prometheus instances on the same port. When relocating an existing Compose project, preserve its project name and named volume; never use down -v.

```sh
install -m 644 systemd/infrastructure-blackbox.service /etc/systemd/system/
install -m 644 systemd/infrastructure-blackbox.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now infrastructure-blackbox.timer
systemctl start infrastructure-blackbox.service
systemctl list-timers infrastructure-blackbox.timer
journalctl -u infrastructure-blackbox.service -n 30 --no-pager
```

To disable automatic reconciliation: systemctl disable --now infrastructure-blackbox.timer. To remove the sidecar, stop the timer first and remove only the container carrying the infrastructure-monitoring-blackbox Compose project label. Remove local discovery files only if intentionally disabling monitoring; otherwise leave failed targets visible.

Alerts are evaluated in Prometheus after two minutes of continuous failure, but Telegram delivery is not yet configured. Test failures in a disposable application namespace first, never by modifying production iptables.

## References

- https://github.com/prometheus/blackbox_exporter
- https://prometheus.io/docs/guides/multi-target-exporter/
