# Deploying Nexren Finance — finance.nexren.ai

Runs on the **notesAI** EC2 server (ap-south-1, m6g.large arm64) next to noteAI, CRM and
Vizitor, as its own docker project in `~/finance`. The server's shared Caddy terminates HTTPS.

| Container  | Role                                  | Listens on                         |
|------------|---------------------------------------|------------------------------------|
| frontend   | Next.js UI, proxies /api to backend   | 127.0.0.1:3300 → finance.nexren.ai |
| backend    | Django API (gunicorn), migrates on start | internal                        |
| worker     | Celery: extraction, matching, mail    | internal                           |
| beat       | Celery schedules (reports, backups)   | internal                           |
| postgres   | database                              | internal                           |
| redis      | Celery broker                         | internal                           |
| s3         | invoice files (SeaweedFS, S3 API)     | 127.0.0.1:9300 → finance-files.nexren.ai |

## 1. DNS (Cloudflare)
Two A records to the server IP (same as meet/crm), **DNS only (grey cloud)**:
`finance` and `finance-files` → `3.7.113.227`.

## 2. Code
From a laptop with the repo (no git credentials needed on the server):
```bash
git archive HEAD | ssh ubuntu@<server> 'mkdir -p ~/finance && tar -x -C ~/finance'
```

## 3. Secrets
```bash
cd ~/finance/deploy && cp .env.example .env && chmod 600 .env && nano .env
```
Fill every empty value (generators are in the comments). `ANTHROPIC_API_KEY` enables invoice extraction.

## 4. Start
```bash
docker compose up -d --build
docker compose ps            # all healthy
```

## 5. Caddy
Append to `~/caddy/Caddyfile`, then validate and reload:
```
finance.nexren.ai {
	reverse_proxy 127.0.0.1:3300
}
finance-files.nexren.ai {
	reverse_proxy 127.0.0.1:9300
}
```
```bash
docker exec caddy caddy validate --config /etc/caddy/Caddyfile
docker exec caddy caddy reload --config /etc/caddy/Caddyfile
```

## 6. First account
```bash
docker compose exec backend python manage.py changepassword admin@nexren.ai
```

## Update to a new version
```bash
git archive HEAD | ssh ubuntu@<server> 'tar -x -C ~/finance'
ssh ubuntu@<server> 'cd ~/finance/deploy && docker compose up -d --build'
```

## Backup
```bash
docker compose exec -T postgres pg_dump -U finance finance | gzip > finance-$(date +%F).sql.gz
```
