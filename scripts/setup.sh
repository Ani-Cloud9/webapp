#!/bin/bash

if [ -f "$0" ] && file "$0" 2>/dev/null | grep -q "CRLF"; then
    echo "Detecting Windows line endings, converting to Unix format..."
    sed -i 's/\r$//' "$0" 2>/dev/null || tr -d '\r' < "$0" > "$0.tmp" && mv "$0.tmp" "$0"
    chmod +x "$0"
    exec "$0" "$@"
fi

set -euo pipefail

APP_USER="${APP_USER:-csye6225}"
APP_GROUP="${APP_GROUP:-csye6225}"
APP_DIR="${APP_DIR:-/opt/csye6225}"
DB_NAME="${DB_NAME:-webapp_db}"
DB_USER="${DB_USER:-webapp_user}"
DB_PASSWORD="${DB_PASSWORD:-$(openssl rand -hex 16)}"
APP_SOURCE="${APP_SOURCE:-}"
LOG_FILE="${LOG_FILE:-/var/log/csye6225_setup.log}"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"; }
error() { log "ERROR: $1"; exit 1; }

trap 'error "Script failed at line ${LINENO}"' ERR

check_root() {
    [ "$EUID" -ne 0 ] && error "Must run as root. Use: sudo ./setup.sh"
    log "Root privileges confirmed"
}

update_system() {
    log "Updating system packages..."
    DEBIAN_FRONTEND=noninteractive apt-get update -y >> "$LOG_FILE" 2>&1 || error "Failed to update package lists"
    DEBIAN_FRONTEND=noninteractive apt-get upgrade -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold" >> "$LOG_FILE" 2>&1 || error "Failed to upgrade system packages"
    log "System updated"
}

install_base_utilities() {
    log "Installing base utilities..."
    DEBIAN_FRONTEND=noninteractive apt-get install -y curl wget unzip git rsync ca-certificates >> "$LOG_FILE" 2>&1 || error "Failed to install base utilities"
    log "Base utilities installed"
}

install_mysql() {
    log "Installing MySQL server..."
    if command -v mysql &> /dev/null; then
        log "MySQL already installed"
        systemctl is-active --quiet mysql || systemctl start mysql
        return 0
    fi
    DEBIAN_FRONTEND=noninteractive apt-get install -y mysql-server mysql-client >> "$LOG_FILE" 2>&1 || error "Failed to install MySQL"
    systemctl start mysql || error "Failed to start MySQL"
    systemctl enable mysql || error "Failed to enable MySQL"
    log "Waiting for MySQL..."
    for i in {1..30}; do
        if mysqladmin ping &> /dev/null; then
            log "MySQL ready"
            return 0
        fi
        sleep 1
    done
    error "MySQL failed to start"
}

install_python() {
    log "Installing Python..."
    DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-pip python3-dev python3-venv build-essential libmysqlclient-dev pkg-config >> "$LOG_FILE" 2>&1 || error "Failed to install Python"
    command -v python3 &> /dev/null || error "Python3 not found"
    log "Python installed"
}

setup_database() {
    log "Setting up database..."
    
    mysql -e "CREATE DATABASE IF NOT EXISTS ${DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;" 2>> "$LOG_FILE" || error "Failed to create database"
    
    mysql -e "DROP USER IF EXISTS '${DB_USER}'@'localhost';" 2>> "$LOG_FILE" || true
    
    mysql -e "CREATE USER '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASSWORD}';" 2>> "$LOG_FILE" || error "Failed to create user"
    
    mysql -e "GRANT ALL PRIVILEGES ON ${DB_NAME}.* TO '${DB_USER}'@'localhost';" 2>> "$LOG_FILE" || error "Failed to grant privileges"
    
    mysql -e "FLUSH PRIVILEGES;" 2>> "$LOG_FILE" || error "Failed to flush privileges"
    
    mysql --user="${DB_USER}" --password="${DB_PASSWORD}" -e "USE ${DB_NAME};" 2>> "$LOG_FILE" || error "Database connection test failed"
    
    log "Database configured"
}

create_app_user() {
    log "Creating application user..."
    if ! getent group "$APP_GROUP" &>/dev/null; then
        groupadd -r "$APP_GROUP" || error "Failed to create group"
    fi
    if ! id "$APP_USER" &>/dev/null; then
        useradd -r -s /usr/sbin/nologin -g "$APP_GROUP" -d "$APP_DIR" -m "$APP_USER" || error "Failed to create user"
    fi
    log "User created: $APP_USER"
}

deploy_application() {
    log "Deploying application..."
    mkdir -p "$APP_DIR"/{logs,tmp,config} || error "Failed to create directories"
    
    if [ -z "$APP_SOURCE" ]; then
        log "WARNING: APP_SOURCE not set"
        return 0
    fi
    
    if [[ "$APP_SOURCE" == *.zip ]]; then
        [ -f "$APP_SOURCE" ] || error "ZIP file not found: $APP_SOURCE"
        unzip -o "$APP_SOURCE" -d "$APP_DIR/" >> "$LOG_FILE" 2>&1
        [ -f "$APP_DIR/requirements.txt" ] || error "requirements.txt not found in zip root"
    elif [ -d "$APP_SOURCE" ]; then
        rsync -a "$APP_SOURCE"/ "$APP_DIR/" >> "$LOG_FILE" 2>&1 || error "Failed to copy files"
    else
        error "Invalid APP_SOURCE"
    fi
    log "Application deployed"
}

setup_venv() {
    log "Creating virtual environment..."
    [ -d "$APP_DIR/venv" ] && rm -rf "$APP_DIR/venv"
    python3 -m venv "$APP_DIR/venv" >> "$LOG_FILE" 2>&1 || error "Failed to create venv"
    "$APP_DIR/venv/bin/pip" install --upgrade pip setuptools wheel >> "$LOG_FILE" 2>&1 || true
    log "Virtual environment ready"
}

install_dependencies() {
    if [ ! -f "$APP_DIR/requirements.txt" ]; then
        log "WARNING: requirements.txt not found"
        return 0
    fi
    log "Installing dependencies..."
    "$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" >> "$LOG_FILE" 2>&1 || error "Failed to install dependencies"
    log "Dependencies installed"
}

set_permissions() {
    log "Setting permissions..."
    chown -R "${APP_USER}:${APP_GROUP}" "$APP_DIR" || error "Failed to set ownership"
    find "$APP_DIR" -type d -exec chmod 755 {} \; 2>> "$LOG_FILE"
    find "$APP_DIR" -type f -exec chmod 644 {} \; 2>> "$LOG_FILE"
    [ -d "$APP_DIR/config" ] && chmod 700 "$APP_DIR/config"
    [ -d "$APP_DIR/venv/bin" ] && chmod 755 "$APP_DIR/venv/bin"/* 2>/dev/null || true
    log "Permissions set"
}

create_env_file() {
    log "Creating environment file..."
    FLASK_SECRET=$(openssl rand -hex 32)
    cat > "$APP_DIR/.env" << EOF
DATABASE_URL=mysql+pymysql://${DB_USER}:${DB_PASSWORD}@localhost:3306/${DB_NAME}
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DATABASE=${DB_NAME}
MYSQL_USER=${DB_USER}
MYSQL_PASSWORD=${DB_PASSWORD}
FLASK_ENV=production
FLASK_DEBUG=False
FLASK_PORT=8080
SECRET_KEY=${FLASK_SECRET}
BCRYPT_LOG_ROUNDS=12
EOF
    chmod 600 "$APP_DIR/.env"
    chown "${APP_USER}:${APP_GROUP}" "$APP_DIR/.env"
    log "Environment file created"
}

create_gitignore() {
    cat > "$APP_DIR/.gitignore" << 'EOF'
.env
.env.*
__pycache__/
*.py[cod]
venv/
*.log
*.db
.DS_Store
EOF
    chmod 644 "$APP_DIR/.gitignore"
    chown "${APP_USER}:${APP_GROUP}" "$APP_DIR/.gitignore"
}

create_systemd_service() {
    log "Creating systemd service..."
    cat > /etc/systemd/system/csye6225.service << EOF
[Unit]
Description=CSYE6225 Cloud-Native Web Application
After=network.target mysql.service
Requires=mysql.service

[Service]
Type=simple
User=${APP_USER}
Group=${APP_GROUP}
WorkingDirectory=${APP_DIR}/src
Environment="PATH=${APP_DIR}/venv/bin"
EnvironmentFile=${APP_DIR}/.env
ExecStart=${APP_DIR}/venv/bin/python app.py
Restart=on-failure
RestartSec=10
StandardOutput=append:${APP_DIR}/logs/app.log
StandardError=append:${APP_DIR}/logs/error.log

[Install]
WantedBy=multi-user.target
EOF
    chmod 644 /etc/systemd/system/csye6225.service
    log "Service created"
}

start_application() {
    log "Starting application..."
    systemctl daemon-reload || error "Failed to reload systemd"
    systemctl enable csye6225.service || error "Failed to enable service"
    systemctl start csye6225.service || error "Failed to start service"
    sleep 5
    systemctl is-active --quiet csye6225.service || error "Service not running"
    log "Application started"
}

verify_application() {
    log "Verifying application..."
    sleep 5
    for i in {1..10}; do
        if curl -f -s http://localhost:8080/healthz > /dev/null 2>&1; then
            log "Health check passed"
            return 0
        fi
        sleep 2
    done
    log "WARNING: Health check failed"
    return 1
}

save_credentials() {
    cat > "/root/.csye6225_credentials" << EOF
Database: ${DB_NAME}
User: ${DB_USER}
Password: ${DB_PASSWORD}
Directory: ${APP_DIR}
App User: ${APP_USER}
EOF
    chmod 600 "/root/.csye6225_credentials"
    log "Credentials saved to /root/.csye6225_credentials"
}

print_summary() {
    echo ""
    echo "=========================================================================="
    log "SETUP COMPLETED"
    echo "=========================================================================="
    echo "Application: $APP_DIR"
    echo "Database: $DB_NAME"
    echo "Service: csye6225.service"
    echo "Credentials: /root/.csye6225_credentials"
    echo "Log: $LOG_FILE"
    echo ""
    echo "Commands:"
    echo "  systemctl status csye6225.service"
    echo "  journalctl -u csye6225.service -f"
    echo "  curl http://localhost:8080/healthz"
    echo "=========================================================================="
}

main() {
    touch "$LOG_FILE"
    chmod 644 "$LOG_FILE"
    log "Setup started"
    check_root
    update_system
    install_base_utilities
    install_mysql
    install_python
    setup_database
    create_app_user
    deploy_application
    setup_venv
    install_dependencies
    set_permissions
    create_env_file
    create_gitignore
    create_systemd_service
    start_application
    save_credentials
    verify_application
    print_summary
}

main