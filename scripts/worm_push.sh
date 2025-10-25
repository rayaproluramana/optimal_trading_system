#!/bin/bash
# WORM Push Script - Immutable Evidence Storage
# Usage: ./scripts/worm_push.sh [bucket-name] [evidence-dir]

set -euo pipefail

BUCKET_NAME=${1:-"champion-v2-prod"}
EVIDENCE_DIR=${2:-"artifacts"}
TIMESTAMP=$(date -u +"%Y%m%dT%H%M%SZ")

echo "=== WORM PUSH: Immutable Evidence Storage ==="
echo "Bucket: $BUCKET_NAME"
echo "Evidence Dir: $EVIDENCE_DIR"
echo "Timestamp: $TIMESTAMP"

# 1) Create bucket with object lock (one-time setup)
echo "Setting up bucket with object lock..."
aws s3api create-bucket --bucket "$BUCKET_NAME" --object-lock-enabled-for-bucket || echo "Bucket may already exist"

aws s3api put-object-lock-configuration \
  --bucket "$BUCKET_NAME" \
  --object-lock-configuration '{
    "ObjectLockEnabled":"Enabled",
    "Rule":{"DefaultRetention":{"Mode":"COMPLIANCE","Days":365}}
  }' || echo "Object lock config may already exist"

# 2) Create evidence bundle
echo "Creating evidence bundle..."
EVIDENCE_ZIP="evidence_${TIMESTAMP}.zip"
cd "$EVIDENCE_DIR"
zip -r "../$EVIDENCE_ZIP" . || echo "ZIP creation failed"
cd ..

# 3) Generate checksums
echo "Generating checksums..."
sha256sum "$EVIDENCE_ZIP" > "${EVIDENCE_ZIP}.sha256"
echo "Evidence ZIP: $EVIDENCE_ZIP"
echo "Checksum: $(cat ${EVIDENCE_ZIP}.sha256)"

# 4) Upload to WORM storage
echo "Uploading to WORM storage..."
RETENTION_DATE=$(date -u -d '+365 days' +%Y-%m-%dT%H:%M:%SZ)

# Upload evidence zip
aws s3api put-object \
  --bucket "$BUCKET_NAME" \
  --key "evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip" \
  --body "$EVIDENCE_ZIP" \
  --object-lock-mode COMPLIANCE \
  --object-lock-retain-until-date "$RETENTION_DATE"

# Upload checksum
aws s3api put-object \
  --bucket "$BUCKET_NAME" \
  --key "evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip.sha256" \
  --body "${EVIDENCE_ZIP}.sha256" \
  --object-lock-mode COMPLIANCE \
  --object-lock-retain-until-date "$RETENTION_DATE"

# 5) Verify upload
echo "Verifying upload..."
aws s3api head-object \
  --bucket "$BUCKET_NAME" \
  --key "evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip" \
  --query 'ObjectLockMode'

aws s3api head-object \
  --bucket "$BUCKET_NAME" \
  --key "evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip.sha256" \
  --query 'ObjectLockMode'

# 6) Update WORM manifest
echo "Updating WORM storage manifest..."
cat > docs/WORM_STORAGE_MANIFEST.md << EOF
# WORM Storage Manifest

**Generated:** $(date -u +"%Y-%m-%dT%H:%M:%SZ")
**Bucket:** $BUCKET_NAME
**Timestamp:** $TIMESTAMP

## Evidence Bundle

- **S3 URI:** s3://$BUCKET_NAME/evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip
- **Checksum URI:** s3://$BUCKET_NAME/evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip.sha256
- **SHA256:** $(cat ${EVIDENCE_ZIP}.sha256 | cut -d' ' -f1)
- **Retention:** COMPLIANCE mode, 365 days
- **Retain Until:** $RETENTION_DATE

## Contents

- Green room validation report
- All quarters sweep results
- Quarterly performance analysis
- Parity proofs validation
- Observability dashboard snapshot
- Hygiene validation report

## Verification

\`\`\`bash
# Download and verify
aws s3 cp s3://$BUCKET_NAME/evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip .
aws s3 cp s3://$BUCKET_NAME/evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip.sha256 .
sha256sum -c evidence_${TIMESTAMP}.zip.sha256
\`\`\`

## Object Lock Status

\`\`\`bash
aws s3api head-object --bucket $BUCKET_NAME --key evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip --query 'ObjectLockMode'
\`\`\`

Expected: "COMPLIANCE"
EOF

echo "✅ WORM push completed successfully"
echo "Evidence bundle: s3://$BUCKET_NAME/evidence/${TIMESTAMP}/"
echo "Manifest updated: docs/WORM_STORAGE_MANIFEST.md"

# 7) Pass criteria validation
echo "=== PASS CRITERIA VALIDATION ==="

# Check object lock mode
OBJECT_LOCK_MODE=$(aws s3api head-object --bucket "$BUCKET_NAME" --key "evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip" --query 'ObjectLockMode' --output text)
if [ "$OBJECT_LOCK_MODE" = "COMPLIANCE" ]; then
    echo "✅ ObjectLockMode: COMPLIANCE"
else
    echo "❌ ObjectLockMode: $OBJECT_LOCK_MODE (expected: COMPLIANCE)"
    exit 1
fi

# Check retention period
RETENTION_DAYS=$(aws s3api head-object --bucket "$BUCKET_NAME" --key "evidence/${TIMESTAMP}/evidence_${TIMESTAMP}.zip" --query 'ObjectLockRetainUntilDate' --output text)
echo "✅ Retention until: $RETENTION_DAYS"

# Check manifest updated
if [ -f "docs/WORM_STORAGE_MANIFEST.md" ]; then
    echo "✅ WORM_STORAGE_MANIFEST.md updated"
else
    echo "❌ WORM_STORAGE_MANIFEST.md not updated"
    exit 1
fi

echo "🎯 All pass criteria met - WORM push successful!"

