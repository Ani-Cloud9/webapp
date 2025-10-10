#!/bin/bash

set -euo pipefail

RANDOM_SUFFIX=$(openssl rand -hex 4)

APP_USER="${APP_USER:-csye6225}"
APP_GROUP="${APP_GROUP:-csye6225}"
APP_DIR="${APP_DIR:-/opt/csye6225}"
DB_NAME="${DB_NAME:-webapp_db_${RANDOM_SUFFIX}}"
DB_USER="${DB_USER:-webapp_user_${RANDOM_SUFFIX}}"
DB_PASSWORD="${DB_PASSWORD:-$(openssl rand -hex 16)}"
APP_SOURCE="${APP_SOURCE:-}"
LOG_FILE="${LOG_FILE:-/var/log/csye6225_setup.log}"
MYSQL_TEMP_CNF="/tmp/mysql_setup_$$.cnf"
DB_SETUP_SQL="/tmp/db_setup_$$.sql"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"; }
error() { 
    log "ERROR: $1"
    rm -f "$MYSQL_TEMP_CNF" "$DB_SETUP_SQL" 2>/dev/null || true
    exit 1
}

trap 'rm -f "$MYSQL_TEMP_CNF" "$DB_SETUP_SQL" 2>/dev/null || true' EXIT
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
    DEBIAN_FRONTEND=noninteractive apt-get install -y curl wget unzip rsync ca-certificates >> "$LOG_FILE" 2>&1 || error "Failed to install base utilities"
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
    log "Setting up database with randomized credentials..."
    
    cat > "$DB_SETUP_SQL" << EOF
CREATE DATABASE IF NOT EXISTS ${DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
DROP USER IF EXISTS '${DB_USER}'@'localhost';
CREATE USER '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASSWORD}';
GRANT ALL PRIVILEGES ON ${DB_NAME}.* TO '${DB_USER}'@'localhost';
FLUSH PRIVILEGES;
EOF
    chmod 600 "$DB_SETUP_SQL"
    
    mysql < "$DB_SETUP_SQL" 2>> "$LOG_FILE" || error "Failed to setup database"
    
    cat > "$MYSQL_TEMP_CNF" << EOF
[client]
user=${DB_USER}
password=${DB_PASSWORD}
EOF
    chmod 600 "$MYSQL_TEMP_CNF"
    
    mysql --defaults-extra-file="$MYSQL_TEMP_CNF" -e "USE ${DB_NAME};" 2>> "$LOG_FILE" || error "Database connection test failed"
    
    log "Database configured successfully"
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

detect_and_fix_zip_structure() {
    local extract_dir="$1"
    
    if [ ! -f "$extract_dir/requirements.txt" ] && [ ! -d "$extract_dir/src" ]; then
        log "Detecting nested zip structure..."
        
        local subdirs=($(find "$extract_dir" -mindepth 1 -maxdepth 1 -type d))
        
        if [ ${#subdirs[@]} -eq 1 ]; then
            local nested_dir="${subdirs[0]}"
            log "Found nested directory: $(basename "$nested_dir")"
            
            if [ -f "$nested_dir/requirements.txt" ] || [ -d "$nested_dir/src" ]; then
                log "Moving contents up one level..."
                mv "$nested_dir"/* "$extract_dir/" 2>/dev/null || true
                mv "$nested_dir"/.* "$extract_dir/" 2>/dev/null || true
                rmdir "$nested_dir" 2>/dev/null || true
                log "Zip structure corrected"
                return 0
            fi
        fi
        
        error "Invalid zip structure: requirements.txt or src/ not found"
    fi
    
    log "Zip structure valid"
}

deploy_application() {
    log "Deploying application..."
    mkdir -p "$APP_DIR"/{logs,tmp,config} || error "Failed to create directories"
    
    if [ -z "$APP_SOURCE" ]; then
        if [ -f "$(pwd)/app.zip" ]; then
            APP_SOURCE="$(pwd)/app.zip"
            log "Found app.zip in current directory: $APP_SOURCE"
        else
            log "WARNING: APP_SOURCE not set and app.zip not found in current directory"
            return 0
        fi
    fi
    
    if [[ "$APP_SOURCE" == *.zip ]]; then
        [ -f "$APP_SOURCE" ] || error "ZIP file not found: $APP_SOURCE"
        
        local temp_extract="/tmp/app_extract_$$"
        mkdir -p "$temp_extract"
        
        unzip -q "$APP_SOURCE" -d "$temp_extract" >> "$LOG_FILE" 2>&1 || error "Failed to extract zip"
        
        detect_and_fix_zip_structure "$temp_extract"
        
        rsync -a "$temp_extract"/ "$APP_DIR/" >> "$LOG_FILE" 2>&1 || error "Failed to copy extracted files"
        rm -rf "$temp_extract"
        
        [ -f "$APP_DIR/requirements.txt" ] || error "requirements.txt not found after deployment"
        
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
    log "Configuring application service..."
    systemctl daemon-reload || error "Failed to reload systemd"
    systemctl enable csye6225.service || error "Failed to enable service"
    
    # Check if running in Packer build mode
    if [ -n "${PACKER_BUILD:-}" ]; then
        log "Packer build detected - service enabled but NOT started"
        log "Service will auto-start when EC2 instance launches"
        return 0
    fi
    
    # Normal operation - start and verify service
    log "Starting application..."
    systemctl start csye6225.service || error "Failed to start service"
    sleep 5
    systemctl is-active --quiet csye6225.service || error "Service not running"
    log "Application started successfully"
}

verify_application() {
    # Skip health check in Packer build mode
    if [ -n "${PACKER_BUILD:-}" ]; then
        log "Packer build mode - skipping health check"
        return 0
    fi
    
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
    # Skip credential saving in Packer build mode
    if [ -n "${PACKER_BUILD:-}" ]; then
        log "Packer build mode - skipping credential file creation"
        return 0
    fi
    
    cat > "/root/.csye6225_credentials" << EOF
Database: ${DB_NAME}
User: ${DB_USER}
Password: ${DB_PASSWORD}
Directory: ${APP_DIR}
App User: ${APP_USER}
Random Suffix: ${RANDOM_SUFFIX}
EOF
    chmod 600 "/root/.csye6225_credentials"
    log "Credentials saved to /root/.csye6225_credentials"
}

print_summary() {
    if [ -n "${PACKER_BUILD:-}" ]; then
        echo ""
        echo "=========================================================================="
        log "PACKER BUILD COMPLETED"
        echo "=========================================================================="
        echo "Application: $APP_DIR"
        echo "Service: csye6225.service (enabled, not started)"
        echo "MySQL: Installed and enabled"
        echo "Log: $LOG_FILE"
        echo ""
        echo "AMI is ready for deployment"
        echo "=========================================================================="
        return 0
    fi
    
    echo ""
    echo "=========================================================================="
    log "SETUP COMPLETED"
    echo "=========================================================================="
    echo "Application: $APP_DIR"
    echo "Service: csye6225.service"
    echo "Credentials File: /root/.csye6225_credentials"
    echo "Log: $LOG_FILE"
    echo ""
    echo "Commands:"
    echo "  systemctl status csye6225.service"
    echo "  journalctl -u csye6225.service -f"
    echo "  curl http://localhost:8080/healthz"
    echo "  cat /root/.csye6225_credentials  # View database credentials"
    echo "=========================================================================="
}

main() {
    touch "$LOG_FILE"
    chmod 644 "$LOG_FILE"
    
    if [ -n "${PACKER_BUILD:-}" ]; then
        log "Setup started in PACKER BUILD mode"
    else
        log "Setup started with random suffix: ${RANDOM_SUFFIX}"
    fi
    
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