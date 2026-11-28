# Infrastructure Monitoring

A Linux/Docker observability project focused on detecting container-level DNS and internet connectivity failures and delivering alerts independently of Docker bridge egress.

## Status

Initial scaffold only. Services, alerts, exporters and CI are not yet implemented or deployed.

## Planned stack

- Prometheus and Alertmanager on the host network, with restricted listeners.
- Blackbox Exporter and a Python network checker in the monitored application's network namespace.
- Grafana, Node Exporter and cAdvisor for visualization and infrastructure metrics.
- Telegram notifications and optional external heartbeat monitoring.

See [architecture](docs/architecture.md) and [security](docs/security.md).

## Roadmap

1. Configure Prometheus, Blackbox Exporter and Alertmanager.
2. Validate DNS and HTTPS probes from the application network and alert delivery from the host.
3. Add Grafana, Node Exporter and cAdvisor.
4. Implement custom Python exporter, tests and configuration validation.
5. Document incident simulations and deployment.

Do not deploy this scaffold as-is. Keep real credentials and infrastructure identifiers out of Git.
