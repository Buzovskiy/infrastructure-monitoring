# Security

- Keep actual tokens, chat IDs, passwords, private targets and deployment overrides outside the repository.
- Restrict host-network listeners to loopback or trusted interfaces and firewall rules; do not expose exporters or Alertmanager publicly.
- Use SSH tunneling or an authenticated reverse proxy for dashboards.
- Use local secret files with restrictive permissions; do not log tokens.
- Review screenshots and Git history for production identifiers before publishing.
- Review host mounts and privileges before enabling cAdvisor or Node Exporter.
- Rotate any credential that was accidentally committed; ignoring it does not erase Git history.
