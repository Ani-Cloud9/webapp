#!/bin/bash
set -euo pipefail

APP_USER="${APP_USER:-csye6225}"
APP_GROUP="${APP_GROUP:-csye6225}"
APP_DIR="${APP_DIR:-/opt/csye6225}"
APP_SOURCE="${APP_SOURCE:-}"
LOG_FILE="${LOG_FILE:-/var/log/csye6225_setup.log}"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"; }
error() { log "ERROR: $1"; exit 1; }

trap 'error "Script failed at line ${LINENO}"' ERR

check_root() {
    [ "$EUID" -ne 0 ] && error "Must run as root"
    log "Root privileges confirmed"
}

update_system() {
    log "Updating system..."
    DEBIAN_FRONTEND=noninteractive apt-get update -y >> "$LOG_FILE" 2>&1
    DEBIAN_FRONTEND=noninteractive apt-get upgrade -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold" >> "$LOG_FILE" 2>&1
    log "System updated"
}

install_base_utilities() {
    log "Installing base utilities..."
    DEBIAN_FRONTEND=noninteractive apt-get install -y curl wget unzip rsync ca-certificates jq chrony >> "$LOG_FILE" 2>&1
    systemctl enable chrony
    log "Base utilities installed"
}

install_aws_cli() {
    log "Installing AWS CLI v2..."
    cd /tmp
    curl -s "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
    unzip -q awscliv2.zip >> "$LOG_FILE" 2>&1
    ./aws/install >> "$LOG_FILE" 2>&1
    rm -rf aws awscliv2.zip
    aws --version >> "$LOG_FILE" 2>&1
    log "AWS CLI installed"
}

install_python() {
    log "Installing Python..."
    DEBIAN_FRONTEND=noninteractive apt-get install -y python3 python3-pip python3-dev python3-venv build-essential libmysqlclient-dev pkg-config >> "$LOG_FILE" 2>&1
    log "Python installed"
}

create_app_user() {
    log "Creating application user..."
    getent group "$APP_GROUP" &>/dev/null || groupadd -r "$APP_GROUP"
    id "$APP_USER" &>/dev/null || useradd -r -s /usr/sbin/nologin -g "$APP_GROUP" -d "$APP_DIR" -m "$APP_USER"
    log "User created: $APP_USER"
}

deploy_application() {
    log "Deploying application..."
    mkdir -p "$APP_DIR"/{logs,tmp,config}
    
    [ -z "$APP_SOURCE" ] && [ -f "$(pwd)/app.zip" ] && APP_SOURCE="$(pwd)/app.zip"
    [ -z "$APP_SOURCE" ] && { log "WARNING: No app source found"; return 0; }
    
    if [[ "$APP_SOURCE" == *.zip ]]; then
        local temp_extract="/tmp/app_extract_$$"
        mkdir -p "$temp_extract"
        unzip -q "$APP_SOURCE" -d "$temp_extract" >> "$LOG_FILE" 2>&1
        
        # Handle nested structure
        local subdirs=($(find "$temp_extract" -mindepth 1 -maxdepth 1 -type d))
        if [ ${#subdirs[@]} -eq 1 ] && [ ! -f "$temp_extract/requirements.txt" ]; then
            mv "${subdirs[0]}"/* "$temp_extract/" 2>/dev/null || true
            rmdir "${subdirs[0]}" 2>/dev/null || true
        fi
        
        rsync -a "$temp_extract"/ "$APP_DIR/" >> "$LOG_FILE" 2>&1
        rm -rf "$temp_extract"
    fi
    
    log "Application deployed"
}

setup_venv() {
    log "Creating virtual environment..."
    [ -d "$APP_DIR/venv" ] && rm -rf "$APP_DIR/venv"
    python3 -m venv "$APP_DIR/venv" >> "$LOG_FILE" 2>&1
    "$APP_DIR/venv/bin/pip" install --upgrade pip >> "$LOG_FILE" 2>&1 || true
    log "Virtual environment ready"
}

install_dependencies() {
    [ ! -f "$APP_DIR/requirements.txt" ] && { log "No requirements.txt found"; return 0; }
    log "Installing dependencies..."
    "$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" >> "$LOG_FILE" 2>&1
    log "Dependencies installed"
}

set_permissions() {
    log "Setting permissions..."
    chown -R "${APP_USER}:${APP_GROUP}" "$APP_DIR"
    find "$APP_DIR" -type d -exec chmod 755 {} \; 2>> "$LOG_FILE"
    find "$APP_DIR" -type f -exec chmod 644 {} \; 2>> "$LOG_FILE"
    [ -d "$APP_DIR/venv/bin" ] && chmod 755 "$APP_DIR/venv/bin"/* 2>/dev/null || true
    log "Permissions set"
}

create_systemd_service() {
    log "Creating systemd service..."
    cat > /etc/systemd/system/csye6225.service << EOF
[Unit]
Description=CSYE6225 Cloud-Native Web Application
After=network.target
ConditionPathExists=${APP_DIR}/.env

[Service]
Type=simple
User=${APP_USER}
Group=${APP_GROUP}
WorkingDirectory=${APP_DIR}/src
Environment="PATH=${APP_DIR}/venv/bin"
EnvironmentFile=-${APP_DIR}/.env
ExecStart=${APP_DIR}/venv/bin/python app.py
Restart=on-failure
RestartSec=10
StandardOutput=append:${APP_DIR}/logs/app.log
StandardError=append:${APP_DIR}/logs/error.log

[Install]
WantedBy=multi-user.target
EOF
    chmod 644 /etc/systemd/system/csye6225.service
    systemctl daemon-reload
    systemctl enable csye6225.service
    log "Service created and enabled"
}

main() {
    touch "$LOG_FILE"
    log "Setup started"
    
    check_root
    update_system
    install_base_utilities
    install_aws_cli
    install_python
    create_app_user
    deploy_application
    setup_venv
    install_dependencies
    set_permissions
    create_systemd_service
    
    log "Setup completed - Service will start on boot"
}

main