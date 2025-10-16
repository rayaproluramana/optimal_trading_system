#!/bin/bash
# Start Live Recommendations System
# =================================
# Complete setup and start of live recommendations

set -e

echo "🎯 STARTING LIVE RECOMMENDATIONS SYSTEM"
echo "======================================"

# Configuration
DB_USER=${DB_USER:-root}
DB_PASS=${DB_PASS:-password}
DB_NAME=${DB_NAME:-trading}
DB_HOST=${DB_HOST:-localhost}
API_PORT=${API_PORT:-5000}
WEB_PORT=${WEB_PORT:-8080}

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

log_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

log_error() {
    echo -e "${RED}❌ $1${NC}"
}

# 1) Check database connection
log_info "Checking database connection..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" -e "SELECT 1;" > /dev/null 2>&1 || {
    log_error "Database connection failed"
    exit 1
}
log_success "Database connection OK"

# 2) Apply live recommendations migration
log_info "Applying live recommendations migration..."
mysql -h"$DB_HOST" -u"$DB_USER" -p"$DB_PASS" -D"$DB_NAME" < migrations/005_live_recommendations.sql || {
    log_error "Migration failed"
    exit 1
}
log_success "Migration applied successfully"

# 3) Test live recommendations CLI
log_info "Testing live recommendations CLI..."
python cli/live_recommendations_cli.py --help > /dev/null || {
    log_error "CLI test failed"
    exit 1
}
log_success "CLI test passed"

# 4) Start API server
log_info "Starting recommendations API server..."
python api/recommendations_api.py &
API_PID=$!
sleep 3

# Check if API is running
if ps -p $API_PID > /dev/null; then
    log_success "API server started (PID: $API_PID)"
else
    log_error "API server failed to start"
    exit 1
fi

# 5) Test API endpoints
log_info "Testing API endpoints..."
curl -s http://localhost:$API_PORT/api/health > /dev/null || {
    log_warning "API health check failed (may need time to start)"
}

# 6) Start web server (simple HTTP server)
log_info "Starting web interface..."
cd web
python -m http.server $WEB_PORT &
WEB_PID=$!
cd ..
sleep 2

if ps -p $WEB_PID > /dev/null; then
    log_success "Web server started (PID: $WEB_PID)"
else
    log_error "Web server failed to start"
    exit 1
fi

# 7) Generate initial recommendations
log_info "Generating initial recommendations..."
python cli/live_recommendations_cli.py \
    --horizon 30d \
    --mode hybrid \
    --top-k 10 \
    --save || {
    log_warning "Initial recommendations generation failed"
}

# 8) Display system status
echo ""
log_info "🎯 LIVE RECOMMENDATIONS SYSTEM STATUS"
echo "========================================"
echo "API Server: http://localhost:$API_PORT"
echo "Web Interface: http://localhost:$WEB_PORT"
echo "Database: $DB_HOST:$DB_NAME"
echo ""
echo "API Endpoints:"
echo "  GET  /api/recommendations/current     - Current recommendations"
echo "  POST /api/recommendations/generate    - Generate new recommendations"
echo "  GET  /api/recommendations/history     - Recommendation history"
echo "  GET  /api/recommendations/stats       - Recommendation statistics"
echo "  GET  /api/recommendations/symbol/{id} - Symbol-specific recommendations"
echo "  GET  /api/market/state                - Current market state"
echo "  GET  /api/health                      - Health check"
echo ""
echo "CLI Commands:"
echo "  python cli/live_recommendations_cli.py --help"
echo "  python cli/live_recommendations_cli.py --horizon 30d --mode hybrid"
echo "  python cli/live_recommendations_cli.py --stats"
echo "  python cli/live_recommendations_cli.py --market-state"
echo ""
echo "Web Interface:"
echo "  Open http://localhost:$WEB_PORT/live_recommendations.html"
echo ""

# 9) Display process information
log_info "Process Information:"
echo "API Server PID: $API_PID"
echo "Web Server PID: $WEB_PID"
echo ""
echo "To stop the system:"
echo "  kill $API_PID $WEB_PID"
echo ""

# 10) Display usage examples
log_info "Usage Examples:"
echo ""
echo "1. Generate recommendations via CLI:"
echo "   python cli/live_recommendations_cli.py --horizon 30d --mode hybrid --top-k 10"
echo ""
echo "2. Get current recommendations via API:"
echo "   curl http://localhost:$API_PORT/api/recommendations/current"
echo ""
echo "3. Generate new recommendations via API:"
echo "   curl -X POST http://localhost:$API_PORT/api/recommendations/generate \\"
echo "        -H 'Content-Type: application/json' \\"
echo "        -d '{\"horizon\":\"30d\",\"mode\":\"hybrid\",\"top_k\":10}'"
echo ""
echo "4. View web interface:"
echo "   Open http://localhost:$WEB_PORT/live_recommendations.html"
echo ""

log_success "Live recommendations system started successfully!"
echo ""
echo "🎯 System is ready for live recommendations!"
echo "   API: http://localhost:$API_PORT"
echo "   Web: http://localhost:$WEB_PORT"
echo ""
echo "Press Ctrl+C to stop the system"
echo ""

# Keep script running and handle cleanup
trap 'echo ""; log_info "Stopping live recommendations system..."; kill $API_PID $WEB_PID 2>/dev/null; log_success "System stopped"; exit 0' INT

# Wait for processes
wait










