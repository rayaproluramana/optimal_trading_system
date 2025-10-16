#!/bin/bash
# Rollback Recipes - One Command Each

set -e  # Exit on any error

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

# Rollback 1: To SAFE now
rollback_to_safe() {
    log "Rolling back to SAFE mode..."
    
    # Create force SAFE flag
    mkdir -p "$PROJECT_ROOT/outputs/alerts"
    echo "CRIT" > "$PROJECT_ROOT/outputs/alerts/force_safe.flag"
    
    # Run nightly to apply SAFE mode
    make nightly
    
    log "✅ Rolled back to SAFE mode"
}

# Rollback 2: Disable overlay immediately
rollback_disable_overlay() {
    log "Disabling overlay immediately..."
    
    # Update config to disable overlay
    sed -i 's/beta_overlay_target_max: [0-9.]*/beta_overlay_target_max: 0.00/' "$PROJECT_ROOT/config/config.yaml"
    
    # Bump tag
    NEW_TAG="v$(date +%Y%m%d%H%M%S)-disable-overlay"
    git tag -a "$NEW_TAG" -m "Disable overlay - $NEW_TAG"
    
    # Pull and restart Docker services
    docker compose -f "$PROJECT_ROOT/docker/compose.yaml" pull
    docker compose -f "$PROJECT_ROOT/docker/compose.yaml" up -d
    
    log "✅ Overlay disabled, tag: $NEW_TAG"
}

# Rollback 3: Full revert
rollback_full_revert() {
    log "Performing full revert..."
    
    # Find last successful bundle
    LAST_BUNDLE=$(ls -t "$PROJECT_ROOT/dist/release_*.zip" 2>/dev/null | head -1)
    
    if [ -z "$LAST_BUNDLE" ]; then
        log "❌ No release bundles found in dist/"
        exit 1
    fi
    
    log "Reverting to: $LAST_BUNDLE"
    
    # Extract bundle
    TEMP_DIR=$(mktemp -d)
    unzip -q "$LAST_BUNDLE" -d "$TEMP_DIR"
    
    # Restore configuration
    if [ -f "$TEMP_DIR/config.yaml" ]; then
        cp "$TEMP_DIR/config.yaml" "$PROJECT_ROOT/config/config.yaml"
        log "✅ Configuration restored"
    fi
    
    # Restore Docker image
    if [ -f "$TEMP_DIR/trading-system-*.tar.gz" ]; then
        DOCKER_IMAGE=$(ls "$TEMP_DIR"/trading-system-*.tar.gz | head -1)
        docker load < "$DOCKER_IMAGE"
        log "✅ Docker image restored"
    fi
    
    # Restart services
    docker compose -f "$PROJECT_ROOT/docker/compose.yaml" down
    docker compose -f "$PROJECT_ROOT/docker/compose.yaml" up -d
    
    # Cleanup
    rm -rf "$TEMP_DIR"
    
    log "✅ Full revert completed"
}

# Main function
case "${1:-}" in
    "safe")
        rollback_to_safe
        ;;
    "overlay")
        rollback_disable_overlay
        ;;
    "full")
        rollback_full_revert
        ;;
    *)
        echo "Usage: $0 {safe|overlay|full}"
        echo ""
        echo "Rollback options:"
        echo "  safe    - Force SAFE mode immediately"
        echo "  overlay - Disable overlay and restart"
        echo "  full    - Full revert to last successful bundle"
        exit 1
        ;;
esac




