# Branch Protection & Environment Protection Setup

## 🛡️ Branch Protection Rules

### Main Branch Protection
```yaml
# GitHub/GitLab branch protection settings
main:
  required_status_checks:
    strict: true
    contexts:
      - "ci-gate-parity-validation"
      - "lookahead-bias-audit"
      - "all-quarters-sweep"
      - "quarterly-performance-analysis"
  
  enforce_admins: true
  
  required_pull_request_reviews:
    required_approving_review_count: 2
    dismiss_stale_reviews: true
    require_code_owner_reviews: true
  
  restrictions:
    users: []
    teams: ["trading-team", "risk-team"]
  
  allow_force_pushes: false
  allow_deletions: false
```

### Production Branch Protection
```yaml
production:
  required_status_checks:
    strict: true
    contexts:
      - "ci-gate-parity-validation"
      - "production-readiness-check"
      - "frozen-artifacts-verification"
  
  enforce_admins: true
  
  required_pull_request_reviews:
    required_approving_review_count: 3
    dismiss_stale_reviews: true
    require_code_owner_reviews: true
  
  restrictions:
    users: ["rvram"]  # Only specific users
    teams: ["production-team"]
  
  allow_force_pushes: false
  allow_deletions: false
```

## 🔐 Environment Protection

### Production Environment
```yaml
# GitHub/GitLab environment protection
production:
  required_reviewers:
    - "rvram"
    - "risk-manager"
    - "trading-lead"
  
  wait_timer: 0  # No delay for production
  
  deployment_branches:
    - "production"
    - "main"
  
  protection_rules:
    - type: "required_reviewers"
      required_reviewers: 2
    - type: "wait_timer"
      wait_timer: 0
    - type: "prevent_self_review"
      enabled: true
```

### Staging Environment
```yaml
staging:
  required_reviewers:
    - "rvram"
    - "dev-team-lead"
  
  wait_timer: 5  # 5 minute delay
  
  deployment_branches:
    - "staging"
    - "develop"
  
  protection_rules:
    - type: "required_reviewers"
      required_reviewers: 1
    - type: "wait_timer"
      wait_timer: 5
```

## 🔑 Secrets Management

### Repository Secrets
```yaml
# Repository-level secrets (non-sensitive)
REPO_SECRETS:
  - "CHAMPION_V2_CONFIG_HASH"
  - "FROZEN_ARTIFACTS_HASH"
  - "INPUT_DATA_HASH"
  - "CI_GATE_THRESHOLD"
```

### Environment Secrets
```yaml
# Production environment secrets (sensitive)
PRODUCTION_SECRETS:
  - "BROKER_API_KEY"
  - "BROKER_SECRET_KEY"
  - "BROKER_PASSPHRASE"
  - "DATABASE_CONNECTION_STRING"
  - "MONITORING_API_KEY"
  - "ALERT_WEBHOOK_URL"

# Staging environment secrets
STAGING_SECRETS:
  - "BROKER_API_KEY_STAGING"
  - "BROKER_SECRET_KEY_STAGING"
  - "DATABASE_CONNECTION_STRING_STAGING"
```

## 📋 Protection Checklist

### Branch Protection Setup
- [ ] **Main branch:** Require status checks, signed commits, no force-push
- [ ] **Production branch:** Require 3 approvals, code owner reviews
- [ ] **Staging branch:** Require 1 approval, 5-minute delay
- [ ] **Feature branches:** Require PR reviews, CI checks

### Environment Protection Setup
- [ ] **Production:** Require 2 approvals, no delay
- [ ] **Staging:** Require 1 approval, 5-minute delay
- [ ] **Development:** No restrictions (for testing)

### Secrets Management
- [ ] **Repository secrets:** Non-sensitive config hashes
- [ ] **Environment secrets:** Sensitive API keys and credentials
- [ ] **Access control:** Restrict secrets to specific environments
- [ ] **Rotation policy:** Regular secret rotation schedule

### Access Control
- [ ] **Team permissions:** Trading team, risk team, production team
- [ ] **User permissions:** Specific users for production access
- [ ] **Code owners:** Required for critical files
- [ ] **Review requirements:** Minimum approval counts

## 🚨 Emergency Override

### Break Glass Procedure
```bash
# Emergency override (requires admin access)
git push --force-with-lease origin production

# Post-override actions
1. Document reason for override
2. Notify all stakeholders
3. Review and approve post-facto
4. Update protection rules if needed
```

### Incident Response
```yaml
incident_response:
  severity_1:  # Critical production issue
    override_required: true
    approval_needed: "C-level"
    documentation: "Incident report required"
  
  severity_2:  # High impact issue
    override_required: true
    approval_needed: "Team lead"
    documentation: "Post-incident review"
  
  severity_3:  # Medium impact issue
    override_required: false
    approval_needed: "Standard process"
    documentation: "Standard documentation"
```

## 🔍 Monitoring & Alerts

### Protection Violations
- **Force push attempts:** Alert security team
- **Unauthorized access:** Alert admin team
- **Secret exposure:** Alert security team immediately
- **Bypass attempts:** Log and alert

### Compliance Checks
- **Audit logs:** All protection events logged
- **Access reviews:** Monthly access review
- **Secret rotation:** Quarterly secret rotation
- **Policy updates:** Annual policy review

## 📚 Implementation Guide

### GitHub Setup
```bash
# Enable branch protection
gh api repos/:owner/:repo/branches/main/protection \
  --method PUT \
  --field required_status_checks='{"strict":true,"contexts":["ci-gate-parity-validation"]}' \
  --field enforce_admins=true \
  --field required_pull_request_reviews='{"required_approving_review_count":2}' \
  --field restrictions='{"users":[],"teams":["trading-team"]}'
```

### GitLab Setup
```yaml
# .gitlab-ci.yml
stages:
  - validate
  - deploy

ci-gate-parity-validation:
  stage: validate
  script:
    - python scripts/ci_gate_parity_validation.py --config config/champion_v2_execution_fixed_patch_kit.yaml
  only:
    - main
    - production
```

## ✅ Verification

### Protection Status Check
```bash
# Check branch protection status
gh api repos/:owner/:repo/branches/main/protection

# Check environment protection
gh api repos/:owner/:repo/environments/production

# Verify secrets access
gh secret list --env production
```

### Test Override Procedure
```bash
# Test emergency override (in staging)
git push --force-with-lease origin staging

# Verify protection worked
# Should require approval for production
```

---

**🛡️ Branch and environment protection ensures that only authorized, validated changes reach production while maintaining security and compliance standards.**

