#!/bin/bash
set -euo pipefail

# =============================================================================
# Post-Create Script for VS Code Dev Container
# =============================================================================
# Runs once after the container is created. Sets up the Frappe bench
# and installs all apps if not already initialized.
# =============================================================================

SITE_NAME="${SITE_NAME:-helpdesk.localhost}"
DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:-123}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin}"
BENCH_DIR="/home/frappe/frappe-bench"

log() {
    echo "[devcontainer] $(date '+%H:%M:%S') $1"
}

# ---------------------------------------------------------------------------
# Skip if already fully initialized
# ---------------------------------------------------------------------------
if [ -d "$BENCH_DIR/apps/frappe" ] && \
   [ -f "$BENCH_DIR/sites/common_site_config.json" ] && \
   [ -d "$BENCH_DIR/sites/$SITE_NAME" ]; then
    log "Bench already initialized. Skipping setup."
    exit 0
fi

# ---------------------------------------------------------------------------
# Clean up partial initialization
# ---------------------------------------------------------------------------
if [ -d "$BENCH_DIR" ] && [ ! -f "$BENCH_DIR/sites/common_site_config.json" ]; then
    log "Cleaning up incomplete bench..."
    rm -rf "$BENCH_DIR"
fi

log "============================================"
log "  Initializing Frappe bench for dev..."
log "============================================"

# ---------------------------------------------------------------------------
# Initialize bench
# ---------------------------------------------------------------------------
log "Creating bench (version-15)..."
bench init \
    --skip-redis-config-generation \
    "$BENCH_DIR" \
    --version version-15

cd "$BENCH_DIR"

# ---------------------------------------------------------------------------
# Configure service hosts
# ---------------------------------------------------------------------------
log "Configuring Docker service hosts..."
bench set-mariadb-host mariadb
bench set-redis-cache-host redis://redis-cache:6379
bench set-redis-queue-host redis://redis-queue:6379
bench set-redis-socketio-host redis://redis-socketio:6379

# ---------------------------------------------------------------------------
# Clean Procfile (redis/watch handled by Docker)
# ---------------------------------------------------------------------------
log "Updating Procfile..."
sed -i '/redis/d' ./Procfile
sed -i '/watch/d' ./Procfile

# ---------------------------------------------------------------------------
# Install apps
# ---------------------------------------------------------------------------
log "Installing apps..."

install_app() {
    local app_name="$1"
    local source="$2"
    if [ -d "$BENCH_DIR/apps/$app_name" ]; then
        log "  $app_name already installed, skipping."
        return 0
    fi
    log "  Installing $app_name..."
    bench get-app $source
}

install_app telephony "telephony --branch develop"
install_app erpnext "erpnext --branch version-15"
install_app hrms "hrms --branch version-15"
install_app helpdesk "/workspace"
install_app crm "crm --branch main"
install_app insights "insights --branch main"
install_app builder "builder --branch develop"
install_app lms "lms --branch main"

# ---------------------------------------------------------------------------
# Create site
# ---------------------------------------------------------------------------
if [ ! -d "$BENCH_DIR/sites/$SITE_NAME" ]; then
    log "Creating site: $SITE_NAME"
    bench new-site "$SITE_NAME" \
        --force \
        --mariadb-root-password "$DB_ROOT_PASSWORD" \
        --admin-password "$ADMIN_PASSWORD" \
        --no-mariadb-socket
fi

# ---------------------------------------------------------------------------
# Install apps on site
# ---------------------------------------------------------------------------
log "Installing apps on site..."

install_app_on_site() {
    local app_name="$1"
    local installed
    installed=$(bench --site "$SITE_NAME" list-apps 2>/dev/null || echo "")
    if echo "$installed" | grep -q "^$app_name$"; then
        log "  $app_name already on site, skipping."
        return 0
    fi
    log "  Installing $app_name on site..."
    bench --site "$SITE_NAME" install-app "$app_name" || {
        log "  WARNING: Failed to install $app_name on site"
    }
}

install_app_on_site erpnext
install_app_on_site telephony
install_app_on_site helpdesk
install_app_on_site hrms
install_app_on_site crm
install_app_on_site insights
install_app_on_site builder
install_app_on_site lms

# ---------------------------------------------------------------------------
# Configure site
# ---------------------------------------------------------------------------
log "Configuring site..."
bench --site "$SITE_NAME" set-config developer_mode 1
bench --site "$SITE_NAME" set-config mute_emails 1
bench --site "$SITE_NAME" set-config server_script_enabled 1
bench --site "$SITE_NAME" clear-cache
bench use "$SITE_NAME"

# ---------------------------------------------------------------------------
# Run migrations
# ---------------------------------------------------------------------------
log "Running migrations..."
bench --site "$SITE_NAME" migrate

log "============================================"
log "  Dev container ready!"
log "  Site: $SITE_NAME"
log "  Admin: Administrator / $ADMIN_PASSWORD"
log "  URL: http://localhost:8000"
log "============================================"
log ""
log "Installed apps:"
bench --site "$SITE_NAME" list-apps
