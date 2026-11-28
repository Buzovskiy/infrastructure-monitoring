# Infrastructure Monitoring

A Linux/Docker observability project focused on detecting container-level DNS and internet connectivity failures and delivering alerts independently of Docker bridge egress.

## Status

Phase 1: Prometheus self-monitoring configuration. External probes, alerts, exporters and CI are not yet implemented. Production deployment has not been verified.

## Quick start (Linux host)

Check available memory, disk space and port 9090 before starting. Docker Engine and Docker Compose v2 are required.

```sh
docker compose config --quiet
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
docker compose up -d prometheus
docker compose ps
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=up'
```

Allow at least one scrape interval (30 seconds) for the self-monitoring query to return a sample. Access the UI from your workstation using SSH forwarding:

```sh
ssh -N -L 9090:127.0.0.1:9090 user@your-server
```

Then open http://localhost:9090/targets. Do not expose port 9090 publicly.

See [Prometheus setup](docs/prometheus.md), [architecture](docs/architecture.md) and [security](docs/security.md).

## Roadmap

1. Prometheus self-monitoring configuration (implemented).
2. Blackbox Exporter and application-network probes.
3. Alertmanager and Telegram delivery.
4. Grafana, Node Exporter and cAdvisor.
5. Custom Python exporter, tests and configuration validation.
6. External heartbeat and incident simulations.

Keep real credentials and infrastructure identifiers out of Git.
