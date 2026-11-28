# Architecture

The stack is intended for one Linux host. Prometheus and Alertmanager use host networking so Docker bridge forwarding/NAT failures do not necessarily prevent alert delivery. The network probe must share the target application's network namespace, not merely an unrelated bridge. Prometheus must be able to scrape the probe over a restricted local path; that path will be validated during implementation.

```mermaid
flowchart LR
  A[Application network namespace] --> B[Network probe]
  B -->|metrics scraped locally| P[Prometheus on host network]
  P --> M[Alertmanager on host network]
  M --> T[Telegram API]
  P --> G[Grafana]
  N[Node Exporter] --> P
  C[cAdvisor] --> P
```

Host-network containers still depend on Docker and host availability. An independent external heartbeat service is planned to detect total host or internet outages. Alert delivery is not guaranteed when Telegram itself is unavailable.
