#!/bin/bash

################################################################################
# CSYE6225 Application Setup Script
# Automates Flask application deployment on Ubuntu 24.04 LTS
################################################################################

set -euo pipefail

#------------------------------------------------------------------------------
# CONFIGURATION (Override via environment variables)
#------------------------------------------------------------------------------
APP_USER="${APP_USER:-csye6225}"
APP_GROUP="${APP_GROUP:-csye6225}"
APP_DIR="${APP_DIR:-/opt/csye6225}"
DB_NAME="${DB_NAME:-webapp_db}"
DB_USER="${DB_USER:-webapp_user}"
DB_PASSWORD="${DB_PASSWORD:-$(openssl rand -base64 32 | tr -d "=+/")}"
APP_SOURCE="${APP_SOURCE:-}"
LOG_FILE="${LOG_FILE:-/var/log/csye6225_setup.log}"

#------------------------------------------------------------------------------
# LOGGING
#------------------------------------------------------------------------------
log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"; }
error() { log "ERROR: $1"; exit 1; }

#------------------------------------------------------------------------------
# ERROR HANDLER
#------------------------------------------------------------------------------
trap 'error "Script failed at line ${LINENO}"' ERR

#------------------------------------------------------------------------------
# ROOT CHECK
#------------------------------------------------------------------------------
check_root() {
    [ "$EUID" -ne 0 ] && error "Must run as root. Use: sudo ./setup.sh"
    log "Root privileges confirmed"
}

#------------------------------------------------------------------------------
# SYSTEM UPDATE
#------------------------------------------------------------------------------
update_system() {
    log "Updating system packages..."
    DEBIAN_FRONTEND=noninteractive apt-get update -y >> "$LOG_FILE" 2>&1 || \
        error "Failed to update package lists"
    
    DEBIAN_FRONTEND=noninteractive apt-get upgrade -y \
        -o Dpkg::Options::="--force-confdef" \
        -o Dpkg::Options::="--force-confold" >> "$LOG_FILE" 2>&1 || \
        error "Failed to upgrade system packages"
    
    log "System updated"
}

#------------------------------------------------------------------------------
# INSTALL MYSQL
#------------------------------------------------------------------------------
install_mysql() {
    log "Installing MySQL server..."
    
    if command -v mysql &> /dev/null; then
        log "MySQL already installed"
        return 0
    fi
    
    DEBIAN_FRONTEND=noninteractive apt-get install -y mysql-server >> "$LOG_FILE" 2>&1 || \
        error "Failed to install MySQL"
    
    systemctl start mysql || error "Failed to start MySQL"
    systemctl enable mysql || error "Failed to enable MySQL"
    
    sleep 3
    
    systemctl is-active --quiet mysql || error "MySQL is not running"
    log "MySQL ready"
}

#------------------------------------------------------------------------------
# INSTALL PYTHON & TOOLS
#------------------------------------------------------------------------------
install_python() {
    log "Installing Python and dependencies..."
    
    DEBIAN_FRONTEND=noninteractive apt-get install -y \
        python3 python3-pip python3-dev python3-venv \
        build-essential libmysqlclient-dev pkg-config \
        unzip git curl rsync >> "$LOG_FILE" 2>&1 || \
        error "Failed to install Python dependencies"
    
    command -v python3 &> /dev/null || error "Python3 not found after installation"
    command -v unzip &> /dev/null || error "unzip not found after installation"
    log "Python installed"
}

#------------------------------------------------------------------------------
# SETUP DATABASE
#------------------------------------------------------------------------------
setup_database() {
    log "Setting up database..."
    
    mysql -e "CREATE DATABASE IF NOT EXISTS ${DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;" 2>> "$LOG_FILE" || \
        error "Failed to create database"
    
    mysql -e "CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASSWORD}';" 2>> "$LOG_FILE" || \
        error "Failed to create database user"
    
    mysql -e "GRANT ALL PRIVILEGES ON ${DB_NAME}.* TO '${DB_USER}'@'localhost';" 2>> "$LOG_FILE" || \
        error "Failed to grant privileges"
    
    mysql -e "FLUSH PRIVILEGES;" 2>> "$LOG_FILE" || \
        error "Failed to flush privileges"
    
    mysql -u"${DB_USER}" -p"${DB_PASSWORD}" -e "USE ${DB_NAME};" >> "$LOG_FILE" 2>&1 || \
        error "Database connection test failed"
    
    log "Database configured"
}

#------------------------------------------------------------------------------
# CREATE APP USER
#------------------------------------------------------------------------------
create_app_user() {
    log "Creating application user..."
    
    if ! getent group "$APP_GROUP" &>/dev/null; then
        groupadd -r "$APP_GROUP" || error "Failed to create group"
        log "Group created: $APP_GROUP"
    else
        log "Group already exists: $APP_GROUP"
    fi
    
    if ! id "$APP_USER" &>/dev/null; then
        useradd -r -s /usr/sbin/nologin -g "$APP_GROUP" -d "$APP_DIR" -m "$APP_USER" || \
            error "Failed to create user"
        log "User created: $APP_USER"
    else
        log "User already exists: $APP_USER"
    fi
}

#------------------------------------------------------------------------------
# DEPLOY APPLICATION
#------------------------------------------------------------------------------
deploy_application() {
    log "Deploying application..."
    mkdir -p "$APP_DIR"/{logs,tmp,config} || error "Failed to create directories"
    
    if [ -z "$APP_SOURCE" ]; then
        log "WARNING: APP_SOURCE not set - manual deployment required"
        return 0
    fi
    
    if [[ "$APP_SOURCE" == *.zip ]]; then
        [ -f "$APP_SOURCE" ] || error "ZIP file not found: $APP_SOURCE"
        
        log "Extracting from ZIP: $APP_SOURCE"
        unzip -o "$APP_SOURCE" -d "$APP_DIR/" >> "$LOG_FILE" 2>&1
        
        if [ ! -f "$APP_DIR/requirements.txt" ]; then
            error "Extraction failed - requirements.txt not found"
        fi
        
        log "Application deployed from ZIP"
        
    elif [ -d "$APP_SOURCE" ]; then
        log "Copying from directory: $APP_SOURCE"
        cp -r "$APP_SOURCE"/* "$APP_DIR/" 2>> "$LOG_FILE" || \
            error "Failed to copy application files"
        
        log "Application deployed from directory"
    else
        error "Invalid APP_SOURCE: $APP_SOURCE (must be .zip file or directory)"
    fi
}

#------------------------------------------------------------------------------
# SETUP VIRTUAL ENVIRONMENT
#------------------------------------------------------------------------------
setup_venv() {
    log "Creating Python virtual environment..."
    
    [ -d "$APP_DIR/venv" ] && rm -rf "$APP_DIR/venv"
    
    python3 -m venv "$APP_DIR/venv" >> "$LOG_FILE" 2>&1 || \
        error "Failed to create virtual environment"
    
    [ -f "$APP_DIR/venv/bin/pip" ] || error "Virtual environment pip not found"
    
    "$APP_DIR/venv/bin/pip" install --upgrade pip setuptools wheel >> "$LOG_FILE" 2>&1 || \
        log "WARNING: Failed to upgrade pip (non-critical)"
    
    log "Virtual environment ready"
}

#------------------------------------------------------------------------------
# INSTALL DEPENDENCIES
#------------------------------------------------------------------------------
install_dependencies() {
    if [ ! -f "$APP_DIR/requirements.txt" ]; then
        log "WARNING: requirements.txt not found - skipping package installation"
        return 0
    fi
    
    log "Installing Python packages (this may take several minutes)..."
    
    "$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" >> "$LOG_FILE" 2>&1 || \
        error "Failed to install Python dependencies"
    
    log "Dependencies installed"
}

#------------------------------------------------------------------------------
# SET PERMISSIONS
#------------------------------------------------------------------------------
set_permissions() {
    log "Setting permissions..."
    
    chown -R "${APP_USER}:${APP_GROUP}" "$APP_DIR" || \
        error "Failed to set ownership"
    
    find "$APP_DIR" -type d -exec chmod 755 {} \; 2>> "$LOG_FILE" || \
        error "Failed to set directory permissions"
    
    find "$APP_DIR" -type f -exec chmod 644 {} \; 2>> "$LOG_FILE" || \
        error "Failed to set file permissions"
    
    [ -d "$APP_DIR/config" ] && chmod 700 "$APP_DIR/config"
    
    if [ -d "$APP_DIR/venv/bin" ]; then
        chmod 755 "$APP_DIR/venv/bin"/* 2>/dev/null || true
    fi
    
    log "Permissions set"
}

#------------------------------------------------------------------------------
# CREATE ENVIRONMENT FILE
#------------------------------------------------------------------------------
create_env_file() {
    log "Creating environment configuration..."
    
    FLASK_SECRET=$(openssl rand -base64 48 | tr -d "=+/" | cut -c1-64) || \
        error "Failed to generate Flask secret key"
    
    cat > "$APP_DIR/.env" << EOF
# Database Configuration
DATABASE_URL=mysql+pymysql://${DB_USER}:${DB_PASSWORD}@localhost:3306/${DB_NAME}
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_DATABASE=${DB_NAME}
MYSQL_USER=${DB_USER}
MYSQL_PASSWORD=${DB_PASSWORD}

# Application Configuration
FLASK_ENV=production
FLASK_DEBUG=False
FLASK_PORT=8080
SECRET_KEY=${FLASK_SECRET}
BCRYPT_LOG_ROUNDS=12
EOF

    [ -f "$APP_DIR/.env" ] || error "Failed to create .env file"
    
    chmod 600 "$APP_DIR/.env" || error "Failed to set .env permissions"
    chown "${APP_USER}:${APP_GROUP}" "$APP_DIR/.env" || error "Failed to set .env ownership"
    
    log "Environment file created"
}

#------------------------------------------------------------------------------
# CREATE GITIGNORE
#------------------------------------------------------------------------------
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

#------------------------------------------------------------------------------
# CREATE SYSTEMD SERVICE
#------------------------------------------------------------------------------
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

    [ -f /etc/systemd/system/csye6225.service ] || error "Failed to create service file"
    
    chmod 644 /etc/systemd/system/csye6225.service
    
    log "Systemd service created"
}

#------------------------------------------------------------------------------
# START APPLICATION SERVICE
#------------------------------------------------------------------------------
start_application() {
    log "Starting application service..."
    
    systemctl daemon-reload || error "Failed to reload systemd"
    
    systemctl enable csye6225.service || error "Failed to enable service"
    
    systemctl start csye6225.service || error "Failed to start service"
    
    sleep 5
    
    if systemctl is-active --quiet csye6225.service; then
        log "Application service started successfully"
    else
        error "Application service failed to start. Check logs: journalctl -u csye6225.service"
    fi
}

#------------------------------------------------------------------------------
# VERIFY APPLICATION
#------------------------------------------------------------------------------
verify_application() {
    log "Verifying application health..."
    
    sleep 3
    
    if curl -f -s http://localhost:8080/healthz > /dev/null 2>&1; then
        log "Application health check passed"
        return 0
    else
        log "WARNING: Health check failed. Application may still be initializing."
        log "Check status: systemctl status csye6225.service"
        return 1
    fi
}

#------------------------------------------------------------------------------
# SAVE CREDENTIALS
#------------------------------------------------------------------------------
save_credentials() {
    cat > "/root/.csye6225_credentials" << EOF
# CSYE6225 Application Credentials
# Generated: $(date '+%Y-%m-%d %H:%M:%S')

Database Configuration:
-----------------------
Database: ${DB_NAME}
User: ${DB_USER}
Password: ${DB_PASSWORD}

Application Configuration:
--------------------------
Directory: ${APP_DIR}
User: ${APP_USER}
Group: ${APP_GROUP}

Flask Secret: ${FLASK_SECRET}

IMPORTANT: Delete this file after setup
Command: sudo rm /root/.csye6225_credentials
EOF

    chmod 600 "/root/.csye6225_credentials"
    log "Credentials saved to /root/.csye6225_credentials"
}

#------------------------------------------------------------------------------
# PRINT SUMMARY
#------------------------------------------------------------------------------
print_summary() {
    echo ""
    echo "=========================================================================="
    log "SETUP COMPLETED SUCCESSFULLY"
    echo "=========================================================================="
    echo ""
    echo "Installation Summary:"
    echo "  Application Directory: $APP_DIR"
    echo "  Application User: $APP_USER"
    echo "  Database: $DB_NAME"
    echo "  Service: csye6225.service"
    echo "  Credentials: /root/.csye6225_credentials"
    echo "  Log File: $LOG_FILE"
    echo ""
    echo "Application Status:"
    systemctl status csye6225.service --no-pager -l || true
    echo ""
    echo "Service Management:"
    echo "  Status:  systemctl status csye6225.service"
    echo "  Stop:    systemctl stop csye6225.service"
    echo "  Start:   systemctl start csye6225.service"
    echo "  Restart: systemctl restart csye6225.service"
    echo "  Logs:    journalctl -u csye6225.service -f"
    echo ""
    echo "Test Application:"
    echo "  curl http://localhost:8080/healthz"
    echo ""
    echo "Application Logs:"
    echo "  stdout: $APP_DIR/logs/app.log"
    echo "  stderr: $APP_DIR/logs/error.log"
    echo ""
    echo "=========================================================================="
}

#------------------------------------------------------------------------------
# MAIN EXECUTION
#------------------------------------------------------------------------------
main() {
    touch "$LOG_FILE"
    chmod 644 "$LOG_FILE"
    
    log "=========================================================================="
    log "CSYE6225 Application Setup - Started"
    log "=========================================================================="
    
    check_root
    update_system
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