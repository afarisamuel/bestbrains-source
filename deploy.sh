#!/usr/bin/env bash
# =============================================================================
#  Best Brains Future Island Preparatory School — Production Deployment Script
#  Target OS: Ubuntu 22.04 / 24.04 LTS
#  Web server: Nginx + Gunicorn (systemd)
#  SSL: Cloudflare Origin Certificate (paste in step 3)
# =============================================================================
set -euo pipefail

# ─── CONFIGURATION — edit these before running ───────────────────────────────
APP_NAME="bestbrains"
DOMAIN="bestbrainsschool.com"                      # your domain name
APP_USER="softivite"                        # linux user that will own the app
APP_DIR="/home/$APP_USER/$APP_NAME"          # where the project lives
PYTHON="python3"
GUNICORN_WORKERS=3                           # recommended: (2 × CPU cores) + 1
ENV_FILE="$APP_DIR/.env"                     # Make sure you create this file!
# ─────────────────────────────────────────────────────────────────────────────

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()    { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
section() { echo -e "\n${GREEN}════════════════════════════════════════${NC}"; echo -e "${GREEN} $*${NC}"; echo -e "${GREEN}════════════════════════════════════════${NC}"; }

# Must run as root
if [[ $EUID -ne 0 ]]; then echo -e "${RED}[ERROR] Run this script as root: sudo bash deploy.sh${NC}"; exit 1; fi

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 1 — System packages"
# ─────────────────────────────────────────────────────────────────────────────
apt-get update -y
apt-get install -y \
    python3 python3-pip python3-venv \
    nginx git curl ufw \
    libpq-dev build-essential \
    python3-dev libjpeg-dev zlib1g-dev libwebp-dev

if ! command -v uv &>/dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="/usr/local/bin" sh
fi

info "System packages installed."

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 2 — Create app user and directories"
# ─────────────────────────────────────────────────────────────────────────────
if ! id "$APP_USER" &>/dev/null; then
    adduser --disabled-password --gecos "" "$APP_USER"
    info "Created user: $APP_USER"
fi

mkdir -p "$APP_DIR" \
         "$APP_DIR/static" \
         "$APP_DIR/staticfiles" \
         "$APP_DIR/media" \
         "$APP_DIR/private_media" \
         "$APP_DIR/logs"

chown -R "$APP_USER:$APP_USER" "$APP_DIR"

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 3 — Cloudflare Origin SSL Certificate"
# ─────────────────────────────────────────────────────────────────────────────
# In Cloudflare Dashboard:
#   SSL/TLS → Origin Server → Create Certificate
#   Choose RSA 2048, hostname: *.yourdomain.com + yourdomain.com, 15 yr
#   Copy the CERTIFICATE and PRIVATE KEY below.

SSL_DIR="/etc/ssl/$APP_NAME"
mkdir -p "$SSL_DIR"

# ── INTERACTIVE PROMPT FOR CLOUDFLARE CERTIFICATES ─────────────
if [ -s "$SSL_DIR/cloudflare-origin.crt" ] && [ -s "$SSL_DIR/cloudflare-origin.key" ]; then
    info "Cloudflare certificates already exist in $SSL_DIR. Skipping prompt."
else
    echo -e "\n${YELLOW}Please paste your Cloudflare Origin CERTIFICATE below.${NC}"
    echo -e "${YELLOW}(It should start with -----BEGIN CERTIFICATE----- and end with -----END CERTIFICATE-----)${NC}"
    : > "$SSL_DIR/cloudflare-origin.crt"
    while IFS= read -r line; do
        echo "$line" >> "$SSL_DIR/cloudflare-origin.crt"
        if [[ "$line" == *"-----END CERTIFICATE-----"* ]]; then
            break
        fi
    done
    echo -e "${GREEN}Certificate saved.${NC}\n"

    echo -e "${YELLOW}Please paste your Cloudflare PRIVATE KEY below.${NC}"
    echo -e "${YELLOW}(It should start with -----BEGIN PRIVATE KEY----- and end with -----END PRIVATE KEY-----)${NC}"
    : > "$SSL_DIR/cloudflare-origin.key"
    while IFS= read -r line; do
        echo "$line" >> "$SSL_DIR/cloudflare-origin.key"
        if [[ "$line" == *"-----END PRIVATE KEY-----"* ]]; then
            break
        fi
    done
    echo -e "${GREEN}Private key saved.${NC}\n"
fi

# Download Cloudflare's CA bundle (for authenticated origin pulls)
curl -sL https://developers.cloudflare.com/ssl/static/authenticated_origin_pull_ca.pem \
     -o "$SSL_DIR/cloudflare-ca.pem"

chmod 600 "$SSL_DIR/cloudflare-origin.key"
chmod 644 "$SSL_DIR/cloudflare-origin.crt" "$SSL_DIR/cloudflare-ca.pem"
info "SSL certificates written to $SSL_DIR"

# ─────────────────────────────────────────────────────────────────────────────
# Note: You should manually upload or clone your code to $APP_DIR before running
# the next steps. The script assumes the code is already there.
# ─────────────────────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 4 — Python virtual environment & dependencies"
# ─────────────────────────────────────────────────────────────────────────────
VENV="$APP_DIR/.venv"
if [ -f "$APP_DIR/uv.lock" ] && command -v uv &>/dev/null; then
    sudo -u "$APP_USER" bash -c "cd $APP_DIR && uv sync --frozen --no-dev"
    if [ ! -x "$VENV/bin/gunicorn" ]; then
        sudo -u "$APP_USER" bash -c "cd $APP_DIR && uv pip install gunicorn"
    fi
else
    if [ ! -d "$VENV" ]; then
        sudo -u "$APP_USER" $PYTHON -m venv "$VENV"
        info "Virtual environment created."
    fi
    sudo -u "$APP_USER" "$VENV/bin/pip" install --upgrade pip wheel
    if [ -f "$APP_DIR/requirements.txt" ]; then
        sudo -u "$APP_USER" "$VENV/bin/pip" install -r "$APP_DIR/requirements.txt"
    else
        sudo -u "$APP_USER" "$VENV/bin/pip" install "$APP_DIR" gunicorn
    fi
fi
info "Python dependencies installed."

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 5 — Django: migrations, seed, collectstatic, superuser"
# ─────────────────────────────────────────────────────────────────────────────
if [ ! -f "$ENV_FILE" ]; then
    warn "No .env file found at $ENV_FILE! Django might fail to start."
    warn "Copy $APP_DIR/.env.production.example to $ENV_FILE and configure it."
fi
MANAGE="DJANGO_ENV=production $VENV/bin/python $APP_DIR/manage.py"

sudo -u "$APP_USER" bash -c "cd $APP_DIR && $MANAGE migrate --no-input"
sudo -u "$APP_USER" bash -c "cd $APP_DIR && $MANAGE createcachetable"
sudo -u "$APP_USER" bash -c "cd $APP_DIR && $MANAGE seed_school_data"
sudo -u "$APP_USER" bash -c "cd $APP_DIR && $MANAGE collectstatic --no-input --clear"
sudo -u "$APP_USER" bash -c "cd $APP_DIR && $MANAGE check --deploy"
info "Migrations, cache table, seed data, static files, and deploy checks complete."

# Prompt to create a superuser if none exist
SUPERUSER_EXISTS=$(sudo -u "$APP_USER" bash -c "cd $APP_DIR && $MANAGE shell -c 'from django.contrib.auth.models import User; print(User.objects.filter(is_superuser=True).exists())'")
if [ "$SUPERUSER_EXISTS" = "False" ]; then
    warn "No superuser found. Creating one now — follow the prompts:"
    sudo -u "$APP_USER" bash -c "cd $APP_DIR && $MANAGE createsuperuser"
fi

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 6 — File & directory permissions"
# ─────────────────────────────────────────────────────────────────────────────
chown -R "$APP_USER:$APP_USER" "$APP_DIR"

# Static files — readable by nginx (www-data)
chmod -R 755 "$APP_DIR/staticfiles"
chown -R "$APP_USER:www-data" "$APP_DIR/staticfiles"

# Public media uploads — writable by app, readable by nginx
chmod -R 775 "$APP_DIR/media"
chown -R "$APP_USER:www-data" "$APP_DIR/media"

# Private media (admission documents) — app user only, never served directly by nginx
chmod -R 770 "$APP_DIR/private_media"
chown -R "$APP_USER:$APP_USER" "$APP_DIR/private_media"

# SQLite database (if used) — only the app user (+ group) should read/write it
DB_FILE="$APP_DIR/db.sqlite3"
if [ -f "$DB_FILE" ]; then
    chmod 664 "$DB_FILE"
    chown "$APP_USER:$APP_USER" "$DB_FILE"
fi
chmod 750 "$APP_DIR"
chown "$APP_USER:www-data" "$APP_DIR"

# Log files
chmod -R 775 "$APP_DIR/logs"
chown -R "$APP_USER:www-data" "$APP_DIR/logs"

# Add www-data to the app group so nginx can read media/static
usermod -aG "$APP_USER" www-data

info "Permissions set correctly."

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 7 — Gunicorn systemd service"
# ─────────────────────────────────────────────────────────────────────────────
cat > "/etc/systemd/system/$APP_NAME.service" << SERVICEEOF
[Unit]
Description=Best Brains Future Island Preparatory School — Gunicorn WSGI Server
After=network.target

[Service]
User=$APP_USER
Group=www-data
WorkingDirectory=$APP_DIR
Environment="DJANGO_ENV=production"
EnvironmentFile=$ENV_FILE
ExecStart=$VENV/bin/gunicorn \\
    --workers $GUNICORN_WORKERS \\
    --worker-class sync \\
    --bind unix:$APP_DIR/$APP_NAME.sock \\
    --umask 007 \\
    --access-logfile $APP_DIR/logs/gunicorn-access.log \\
    --error-logfile  $APP_DIR/logs/gunicorn-error.log \\
    --log-level info \\
    --timeout 120 \\
    --max-requests 1000 \\
    --max-requests-jitter 50 \\
    config.wsgi:application
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
SERVICEEOF

systemctl daemon-reload
systemctl enable "$APP_NAME"
systemctl restart "$APP_NAME"
info "Gunicorn service started (unit: $APP_NAME.service)"

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 8 — Nginx configuration"
# ─────────────────────────────────────────────────────────────────────────────
info "Fetching Cloudflare IP ranges for Nginx..."
curl -s https://www.cloudflare.com/ips-v4 > /etc/nginx/cloudflare_ips.txt
echo "" >> /etc/nginx/cloudflare_ips.txt
curl -s https://www.cloudflare.com/ips-v6 >> /etc/nginx/cloudflare_ips.txt

: > /etc/nginx/cloudflare_real_ip.conf
: > /etc/nginx/cloudflare_allow.conf
while read -r ip; do
    if [ -n "$ip" ]; then
        echo "set_real_ip_from $ip;" >> /etc/nginx/cloudflare_real_ip.conf
        echo "allow $ip;" >> /etc/nginx/cloudflare_allow.conf
    fi
done < /etc/nginx/cloudflare_ips.txt
echo "real_ip_header CF-Connecting-IP;" >> /etc/nginx/cloudflare_real_ip.conf
echo "deny all;" >> /etc/nginx/cloudflare_allow.conf

cat > "/etc/nginx/sites-available/$APP_NAME" << NGINXEOF
# Redirect bare HTTP → HTTPS
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN www.$DOMAIN;
    return 301 https://\$host\$request_uri;
}

# Main HTTPS server
server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name $DOMAIN www.$DOMAIN;

    # ── Cloudflare Origin Certificate ──────────────────────────────────────
    ssl_certificate     $SSL_DIR/cloudflare-origin.crt;
    ssl_certificate_key $SSL_DIR/cloudflare-origin.key;

    # ── Cloudflare Real IPs & Access Restriction ───────────────────────────
    include /etc/nginx/cloudflare_real_ip.conf;
    # Uncomment the line below to block all traffic NOT coming through Cloudflare
    # include /etc/nginx/cloudflare_allow.conf;

    # ── SSL hardening ───────────────────────────────────────────────────────
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;
    ssl_session_tickets off;
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options SAMEORIGIN;
    add_header X-Content-Type-Options nosniff;
    add_header X-XSS-Protection "1; mode=block";
    add_header Referrer-Policy "strict-origin-when-cross-origin";

    # ── Client upload limit ─────────────────────────────────────────────────
    client_max_body_size 20M;

    # ── Logging ─────────────────────────────────────────────────────────────
    access_log $APP_DIR/logs/nginx-access.log;
    error_log  $APP_DIR/logs/nginx-error.log warn;

    # ── Static files (served directly by nginx) ─────────────────────────────
    location /static/ {
        alias $APP_DIR/staticfiles/;
        expires 1y;
        add_header Cache-Control "public, immutable";
        access_log off;
        gzip_static on;
    }

    # ── Public media uploads (served directly by nginx) ─────────────────────
    location /media/ {
        alias $APP_DIR/media/;
        expires 30d;
        add_header Cache-Control "public";
        access_log off;
    }

    # ── Block direct access to private admission documents ──────────────────
    location /private_media/ {
        deny all;
        return 404;
    }

    # ── Django application (proxy to Gunicorn socket) ───────────────────────
    location / {
        include proxy_params;
        proxy_pass http://unix:$APP_DIR/$APP_NAME.sock;
        proxy_read_timeout 120;
        proxy_connect_timeout 120;
        proxy_send_timeout 120;
    }

    # ── Deny hidden files (.env, .git, etc.) ───────────────────────────────
    location ~ /\. {
        deny all;
        access_log off;
        log_not_found off;
    }
}
NGINXEOF

ln -sf "/etc/nginx/sites-available/$APP_NAME" "/etc/nginx/sites-enabled/$APP_NAME"
rm -f /etc/nginx/sites-enabled/default

nginx -t && systemctl enable nginx && systemctl restart nginx
info "Nginx configured and restarted."

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 9 — Firewall (UFW)"
# ─────────────────────────────────────────────────────────────────────────────
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable
info "Firewall rules applied (SSH, HTTP, HTTPS allowed)."

# ─────────────────────────────────────────────────────────────────────────────
section "STEP 10 — Cloudflare IP restriction (block non-CF traffic)"
# ─────────────────────────────────────────────────────────────────────────────
# CLOUDFLARE_IPS=$(curl -s https://www.cloudflare.com/ips-v4)
# for ip in $CLOUDFLARE_IPS; do ufw allow from $ip to any port 443; done
# ufw delete allow 'Nginx Full'
# ufw allow from any to any port 80
# ufw reload

warn "Cloudflare IP restriction is commented out — uncomment STEP 10 in the script to enable it."

# ─────────────────────────────────────────────────────────────────────────────
section "DEPLOYMENT COMPLETE"
# ─────────────────────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}  ✅ Best Brains Future Island Preparatory School is now live!${NC}"
echo ""
echo -e "  🌐 Site URL    : https://$DOMAIN"
echo -e "  🔒 SSL         : Cloudflare Origin Certificate"
echo -e "  🗂  App dir     : $APP_DIR"
echo -e "  🔑 .env file   : $ENV_FILE"
echo -e "  📄 Logs        : $APP_DIR/logs/"
echo -e "  🔧 Gunicorn    : systemctl status $APP_NAME"
echo -e "  🔧 Nginx       : systemctl status nginx"
echo ""
echo -e "${YELLOW}  NEXT STEPS:${NC}"
echo -e "  1. In Cloudflare → SSL/TLS → set mode to 'Full (Strict)'"
echo -e "  2. In Cloudflare → SSL/TLS → Edge Certs → enable 'Always Use HTTPS'"
echo -e "  3. Fill in real SMTP & Basic-SMS credentials in $ENV_FILE"
echo -e "  4. Upload your logo/images via /admin/"
echo -e "  5. (Optional) Uncomment STEP 10 to restrict to Cloudflare IPs only"
echo ""
