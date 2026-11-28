# Prometheus: phase 1

Prometheus pulls metrics over HTTP, stores timestamped samples in its local time-series database (TSDB), and evaluates PromQL queries and alert rules. It scrapes its own /metrics endpoint every 30 seconds in this phase.

## Deployment choices

- Pin the image to Prometheus v3.13.5 (LTS).
- Use Linux host networking so the monitoring process is not dependent on Docker bridge NAT for its own network access.
- Listen only on 127.0.0.1:9090. No published ports or privileged mode are needed.
- Persist metrics in the named prometheus_data volume.
- Retain blocks for up to 7 days or 1 GB, whichever limit is reached first. This is not a hard filesystem quota: WAL, head data and temporary files require additional disk space.
- Rotate container logs at approximately 10 MB per file, up to three files.
- No CPU or memory hard limit is assumed yet; measure resource usage and tune after deployment.

## Preflight

```sh
free -h
df -h
ss -ltn 'sport = :9090'
docker compose version
docker compose config --quiet
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

If port 9090 is occupied, do not stop unrelated services; adjust both the listen address and self-scrape target consistently.

## Start and verify

```sh
docker compose up -d prometheus
docker compose ps
docker compose logs --tail=50 prometheus
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS 'http://127.0.0.1:9090/api/v1/query?query=up'
docker stats --no-stream
```

After a scrape, the expected result for up{job="prometheus"} is 1. Readiness alone does not prove successful scraping.

## Query examples

- up{job="prometheus"}: scrape success.
- process_resident_memory_bytes{job="prometheus"}: Prometheus resident memory in bytes.
- scrape_duration_seconds{job="prometheus"}: scrape duration.
- prometheus_tsdb_head_series: active series in the TSDB head.
- rate(process_cpu_seconds_total{job="prometheus"}[5m]): CPU seconds per second.

Use an SSH tunnel for the UI (see README).

## Stop or reload

```sh
docker compose stop prometheus
docker compose up -d prometheus
# After validating edited configuration:
docker compose kill -s SIGHUP prometheus
```

Do not use docker compose down -v unless you intend to erase the metric volume.

## Scope and limitations

This phase monitors only Prometheus itself, not container internet connectivity. Alertmanager and Telegram delivery are not configured. Host networking does not protect against loss of host internet access, Docker daemon failure, or server shutdown. Later phases will add application-network probes and independent alert delivery.

## References

- https://prometheus.io/docs/prometheus/latest/installation/
- https://prometheus.io/docs/prometheus/latest/storage/
- https://prometheus.io/docs/prometheus/latest/getting_started/
