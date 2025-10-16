#!/bin/bash
# Migration Runner Script
# File: scripts/run_migrations.sh

set -e

echo "🚀 Running Database Migrations for P&L Uplift System"
echo "=================================================="

# Check if MySQL is available
if ! command -v mysql &> /dev/null; then
    echo "❌ MySQL client not found. Please install MySQL client."
    exit 1
fi

# Set default values if not provided
USER=${USER:-root}
PASS=${PASS:-password}
DB=${DB:-trading}
HOST=${HOST:-localhost}
PORT=${PORT:-3306}

echo "📊 Database Configuration:"
echo "   Host: $HOST:$PORT"
echo "   Database: $DB"
echo "   User: $USER"
echo ""

# Run migrations in order
echo "🔄 Running migration 006: Exposure and Costs..."
mysql -h $HOST -P $PORT -u $USER -p$PASS -D $DB < migrations/006_exposure_and_costs.sql

if [ $? -eq 0 ]; then
    echo "✅ Migration 006 completed successfully"
else
    echo "❌ Migration 006 failed"
    exit 1
fi

echo ""
echo "🎯 Running schema verification..."
mysql -h $HOST -P $PORT -u $USER -p$PASS -D $DB < sql/verify_uplift_schema.sql

if [ $? -eq 0 ]; then
    echo "✅ Schema verification completed"
else
    echo "❌ Schema verification failed"
    exit 1
fi

echo ""
echo "🎉 All migrations completed successfully!"
echo "   Database is ready for P&L uplift system"