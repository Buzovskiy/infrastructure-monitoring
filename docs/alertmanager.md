# Alertmanager and Telegram

Alertmanager receives alerts from Prometheus via 127.0.0.1:9093 and sends Telegram notifications over the host network. It does not rely on Docker bridge egress. A complete host/internet outage still requires external monitoring.

## Prepare

Use a root-controlled checkout. Create a separate monitoring bot with BotFather, start a private conversation with it (or add it to an authorized group), and obtain the numeric chat ID. Do not share the token or use an existing production bot's polling session. The token can be entered without echo or shell history using Bash:

```sh
cd /opt/infrastructure-monitoring
install -d -m 700 secrets
umask 077
read -rs -p 'Telegram bot token: ' TOKEN; echo
printf '%s' "$TOKEN" > secrets/telegram_bot_token
unset TOKEN
cp alertmanager/alertmanager.example.yml alertmanager/alertmanager.yml
```

Edit the local YAML and replace chat_id: 0 with the numeric chat ID (negative for groups). The official image runs as nobody (UID/GID 65534). Grant the container user read access to the two bind-mounted files without granting other users access:

```sh
chown root:65534 secrets/telegram_bot_token alertmanager/alertmanager.yml
chmod 640 secrets/telegram_bot_token alertmanager/alertmanager.yml
```

The secrets directory remains mode 700; Docker mounts the file directly. Both local files are gitignored. If user namespace remapping is enabled, adjust ownership to the mapped container UID/GID.

## Validate and start

```sh
ss -ltnp 'sport = :9093'
docker compose --profile notifications config --quiet
docker compose --profile notifications run --rm --no-deps --entrypoint /bin/amtool alertmanager check-config /etc/alertmanager/alertmanager.yml
docker compose --profile notifications up -d --no-deps alertmanager
curl -fsS http://127.0.0.1:9093/-/ready
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose kill -s SIGHUP prometheus
curl -fsS http://127.0.0.1:9090/api/v1/alertmanagers
```

The profile allows Prometheus to start without local Telegram credentials. Before Alertmanager starts, its scrape target will be down. No production application or firewall changes are required. The single-instance cluster listener is disabled. The notification log is stored in a persistent named volume.

## End-to-end test without breaking the network

Create a temporary ignored test rule (only one test alert):

```sh
cat > prometheus/alerts/telegram-test.local.yml <<'EOF'
groups:
  - name: notification_test
    rules:
      - alert: MonitoringTelegramTest
        expr: vector(1)
        labels:
          scope: notification-test
          severity: info
        annotations:
          summary: "Synthetic notification test"
EOF
docker compose exec prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose kill -s SIGHUP prometheus
```

Check Prometheus /alerts and Telegram. Keep the rule firing until the first notification arrives. Then change the expression to vector(0) == 1 (an empty vector) to resolve the same alert:

```sh
sed -i 's/expr: vector(1)/expr: vector(0) == 1/' prometheus/alerts/telegram-test.local.yml
docker compose kill -s SIGHUP prometheus
```

Resolution can take up to the group interval plus evaluation/delivery time. After receiving the resolved notification:

```sh
rm prometheus/alerts/telegram-test.local.yml
docker compose kill -s SIGHUP prometheus
docker compose --profile notifications logs --tail=50 alertmanager
```

Do not publish raw logs if they contain sensitive values. Check delivery metrics with PromQL: alertmanager_notifications_failed_total and alertmanager_notifications_total.

## Notification behavior

Alerts are grouped by alertname and scope. The first group waits 30 seconds, updates are sent at 5-minute intervals, unchanged firing groups repeat every 4 hours, and resolved alerts are sent. Different alert names form separate groups; partial recovery or new failures can generate additional updates. Delivery depends on host connectivity and Telegram availability.

References: https://prometheus.io/docs/alerting/latest/configuration/
