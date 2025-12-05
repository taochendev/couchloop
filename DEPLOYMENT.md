# Local/VPS Deployment Guide

This guide covers deploying the Privacy-First Journaling Storage system on a local server or VPS without Docker.

## Prerequisites

- Python 3.8 or higher
- Git
- Web server (nginx/Apache) for production
- SSL certificate for HTTPS

## Production Deployment

### 1. Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Python and dependencies
sudo apt install python3 python3-pip python3-venv git nginx -y

# Create application user
sudo useradd -r -s /bin/false -m -d /opt/journaling journaling
```

### 2. Application Installation

```bash
# Switch to application user
sudo -u journaling -i

# Clone repository
cd /opt/journaling
git clone <your-repository-url> app
cd app

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment configuration
cp .env.example .env
```

### 3. Security Configuration

```bash
# Generate access key
python cli/key_management.py --generate-access-key

# Edit configuration
nano .env
```

Update `.env` with:
```bash
DATABASE_URL=sqlite:///./journaling.db
MASTER_KEY_PATH=./master.key
ACCESS_KEY_HASH=<your_generated_hash>
SECRET_KEY=<generate_random_secret>
ENVIRONMENT=production
DEBUG=false
```

```bash
# Set file permissions
chmod 600 .env master.key
chmod 700 .
```

### 4. Database Initialization

```bash
# Test the application
python -m app.main &
curl http://localhost:8000/api/v1/journal/health
kill %1

# Run tests
python run_tests.py
```

### 5. Process Management (systemd)

Create service file:
```bash
sudo nano /etc/systemd/system/journaling.service
```

```ini
[Unit]
Description=Privacy-First Journaling API
After=network.target

[Service]
Type=simple
User=journaling
Group=journaling
WorkingDirectory=/opt/journaling/app
Environment=PATH=/opt/journaling/app/venv/bin
ExecStart=/opt/journaling/app/venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

# Security settings
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/journaling/app

[Install]
WantedBy=multi-user.target
```

Enable and start service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable journaling
sudo systemctl start journaling
sudo systemctl status journaling
```

### 6. Web Server Configuration (nginx)

```bash
sudo nano /etc/nginx/sites-available/journaling
```

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /path/to/ssl/cert.pem;
    ssl_certificate_key /path/to/ssl/private.key;
    
    # SSL Security
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    
    # Security headers
    add_header X-Frame-Options DENY;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
}
```

Enable site:
```bash
sudo ln -s /etc/nginx/sites-available/journaling /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

## Local Development Deployment

### Quick Start

```bash
# Clone and setup
git clone <repository>
cd journaling
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Configure
python setup.py

# Start development server
python -m app.main
```

### Development with Auto-reload

```bash
# Start with auto-reload
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Backup Strategy

### 1. Database Backup

```bash
#!/bin/bash
# backup.sh
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/opt/journaling/backups"
APP_DIR="/opt/journaling/app"

mkdir -p $BACKUP_DIR

# Backup database
cp "$APP_DIR/journaling.db" "$BACKUP_DIR/journaling_$DATE.db"

# Backup keys (encrypted)
gpg --symmetric --cipher-algo AES256 "$APP_DIR/master.key" > "$BACKUP_DIR/master_key_$DATE.gpg"

# Backup logs
cp "$APP_DIR/decrypt_audit.log" "$BACKUP_DIR/audit_$DATE.log"

# Cleanup old backups (keep 30 days)
find $BACKUP_DIR -name "*.db" -mtime +30 -delete
find $BACKUP_DIR -name "*.gpg" -mtime +30 -delete
find $BACKUP_DIR -name "*.log" -mtime +30 -delete
```

### 2. Automated Backup (cron)

```bash
sudo crontab -e
```

Add:
```bash
# Daily backup at 2 AM
0 2 * * * /opt/journaling/backup.sh
```

## Monitoring

### 1. Health Check Script

```bash
#!/bin/bash
# health_check.sh
HEALTH_URL="http://localhost:8000/api/v1/journal/health"
RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" $HEALTH_URL)

if [ $RESPONSE -eq 200 ]; then
    echo "$(date): Service is healthy"
else
    echo "$(date): Service is down (HTTP $RESPONSE)"
    # Restart service
    sudo systemctl restart journaling
fi
```

### 2. Log Monitoring

```bash
# Monitor application logs
sudo journalctl -u journaling -f

# Monitor access patterns
tail -f /opt/journaling/app/decrypt_audit.log
```

## Security Hardening

### 1. Firewall (ufw)

```bash
sudo ufw enable
sudo ufw allow ssh
sudo ufw allow 80
sudo ufw allow 443
sudo ufw deny 8000  # Block direct access to app
```

### 2. File Permissions

```bash
# Restrict access to sensitive files
chmod 600 /opt/journaling/app/.env
chmod 600 /opt/journaling/app/master.key
chmod 644 /opt/journaling/app/journaling.db
chown -R journaling:journaling /opt/journaling/app
```

### 3. Log Rotation

```bash
sudo nano /etc/logrotate.d/journaling
```

```
/opt/journaling/app/decrypt_audit.log {
    weekly
    rotate 52
    compress
    delaycompress
    missingok
    notifempty
    copytruncate
}
```

## Troubleshooting

### Common Issues

1. **Permission Denied**
   ```bash
   sudo chown -R journaling:journaling /opt/journaling/app
   chmod 600 /opt/journaling/app/master.key
   ```

2. **Service Won't Start**
   ```bash
   sudo journalctl -u journaling -n 50
   sudo systemctl status journaling
   ```

3. **Database Issues**
   ```bash
   # Check database file
   ls -la /opt/journaling/app/journaling.db
   
   # Test connection
   python -c "from app.core.database import engine; print(engine.execute('SELECT 1').scalar())"
   ```

This deployment approach provides a secure, production-ready setup without Docker dependencies.
