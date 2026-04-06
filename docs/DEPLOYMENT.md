# 🚀 Deployment Guide

## Quick Start (Local)

```bash
pip install memoryhub
memoryhub serve --host 0.0.0.0 --port 7860
```

## 🐳 Docker (Recommended)

### Single Container

```bash
docker run -d \
  --name memoryhub \
  -p 7860:7860 \
  -v memoryhub-data:/app/data \
  -e MEMORYHUB_SECRET_KEY=$(openssl rand -hex 32) \
  --restart unless-stopped \
  memoryhub/memoryhub:latest
```

### Docker Compose

```bash
# Clone repo
git clone https://github.com/memoryhub/memoryhub.git
cd memoryhub

# Generate secret key
export MEMORYHUB_SECRET_KEY=$(openssl rand -hex 32)

# Start services
docker compose up -d

# Check health
curl http://localhost:7860/health
```

## ☁️ Cloud Deployment

### AWS (ECS/Fargate)

```yaml
# task-definition.json
{
  "family": "memoryhub",
  "containerDefinitions": [{
    "name": "memoryhub",
    "image": "memoryhub/memoryhub:latest",
    "portMappings": [{ "containerPort": 7860 }],
    "environment": [
      { "name": "MEMORYHUB_HOST", "value": "0.0.0.0" },
      { "name": "MEMORYHUB_PORT", "value": "7860" }
    ],
    "secrets": [{
      "name": "MEMORYHUB_SECRET_KEY",
      "valueFrom": "arn:aws:secretsmanager:REGION:ACCOUNT:secret:memoryhub-secret-key"
    }],
    "healthCheck": {
      "command": ["CMD", "curl", "-f", "http://localhost:7860/health"],
      "interval": 30,
      "timeout": 5,
      "retries": 3
    },
    "logConfiguration": {
      "logDriver": "awslogs",
      "options": {
        "awslogs-group": "/ecs/memoryhub",
        "awslogs-region": "us-east-1"
      }
    }
  }]
}
```

### Google Cloud Run

```bash
# Build and push
gcloud builds submit --tag gcr.io/PROJECT_ID/memoryhub

# Deploy
gcloud run deploy memoryhub \
  --image gcr.io/PROJECT_ID/memoryhub \
  --platform managed \
  --port 7860 \
  --set-env-vars "MEMORYHUB_SECRET_KEY=$(openssl rand -hex 32)" \
  --memory 512Mi \
  --allow-unauthenticated
```

### Railway

```bash
# Install Railway CLI
npm install -g @railway/cli

# Deploy
railway login
railway init
railway up
```

### Fly.io

```bash
# Install flyctl
curl -L https://fly.io/install.sh | sh

# Launch
fly launch
fly secrets set MEMORYHUB_SECRET_KEY=$(openssl rand -hex 32)
fly deploy
```

### DigitalOcean App Platform

```yaml
# app.yaml
name: memoryhub
services:
- name: api
  source_dir: /
  github:
    repo: memoryhub/memoryhub
    branch: main
  run_command: memoryhub serve --host 0.0.0.0 --port 8080
  http_port: 8080
  instance_count: 1
  instance_size_slug: basic-xxs
  envs:
  - key: MEMORYHUB_SECRET_KEY
    scope: RUN_TIME
    type: SECRET
    value: your-secret-here
```

## 🗄️ Production Database

### PostgreSQL

```bash
# Install postgres extra
pip install memoryhub[postgres]

# Set connection URL
export MEMORYHUB_DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/memoryhub
```

### With Docker Compose

```yaml
services:
  memoryhub:
    image: memoryhub/memoryhub:latest
    environment:
      MEMORYHUB_DATABASE_URL: postgresql+asyncpg://memoryhub:secret@postgres:5432/memoryhub
    depends_on:
      - postgres

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: memoryhub
      POSTGRES_USER: memoryhub
      POSTGRES_PASSWORD: secret
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

## 🔒 Security Checklist

- [ ] Set strong `MEMORYHUB_SECRET_KEY` (use `openssl rand -hex 32`)
- [ ] Use HTTPS in production (nginx/Caddy/TLS termination)
- [ ] Restrict CORS origins (default allows all)
- [ ] Enable sensitive data detection
- [ ] Regular database backups
- [ ] Monitor API key usage
- [ ] Set up rate limiting at reverse proxy level

## 🔧 Reverse Proxy (Nginx)

```nginx
server {
    listen 443 ssl http2;
    server_name memoryhub.yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:7860;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # WebSocket support (if needed)
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

## 📊 Monitoring

### Health Check Endpoint

```bash
curl http://localhost:7860/health | jq
```

### Prometheus Metrics (future)

```yaml
# prometheus.yml
scrape_configs:
  - job_name: 'memoryhub'
    static_configs:
      - targets: ['localhost:7860']
    metrics_path: /metrics
```

## 🔄 Updates

```bash
# Docker
docker pull memoryhub/memoryhub:latest
docker compose up -d

# pip
pip install --upgrade memoryhub
```

## 📈 Scaling

- **Horizontal**: Run multiple instances behind a load balancer
- **Database**: Use PostgreSQL for production (supports concurrent access)
- **Embeddings**: Embedding model loads once per process (~200MB RAM)
- **Memory**: Plan ~512MB base + ~1KB per 100 memories
