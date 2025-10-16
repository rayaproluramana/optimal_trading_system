# Governance Requirements
# =======================

## Branch Protection Rules

### Required Checks
The following checks must pass before any code can be merged to the main branch:

1. **FAT-lite Validation**
   - Run subset of FAT tests for quick validation
   - Must pass within 10 minutes
   - Includes: CV enforcement, banned patterns, basic tripwires

2. **CV Enforcement Tests**
   - `pytest tests/test_cv_enforcement.py`
   - `pytest tests/test_cv_enforcement_strict.py`
   - Must pass with zero violations

3. **Leak Tripwires**
   - Placebo IR ≈ 0
   - Extra-lag IR → 0
   - Jackknife variance bounded
   - No data leakage detected

4. **Code Quality Checks**
   - Linting (`ruff`, `black`)
   - Type checking (`mypy`)
   - Unit test coverage ≥80%
   - Integration tests pass

5. **Security Checks**
   - Secret scanning (`gitleaks`)
   - Dependency vulnerability scan
   - License compliance check

### Branch Protection Configuration

```yaml
# .github/branch-protection.yml
branch_protection:
  main:
    required_status_checks:
      strict: true
      contexts:
        - "fat-lite-validation"
        - "cv-enforcement-tests"
        - "leak-tripwires"
        - "code-quality"
        - "security-checks"
    enforce_admins: true
    required_pull_request_reviews:
      required_approving_review_count: 2
      dismiss_stale_reviews: true
      require_code_owner_reviews: true
    restrictions:
      users: []
      teams: ["quant-team", "engineering-team"]
```

## CODEOWNERS Configuration

### File Ownership Rules

```gitignore
# CODEOWNERS
# ==========

# Core functionality (Quant + Engineering required)
/core_functionality/ @quant-team @engineering-team
/models/ @quant-team @engineering-team
/config/ @quant-team @engineering-team

# Backtest and execution (Quant + Engineering required)
/scripts/run_configurable_backtest.py @quant-team @engineering-team
/scripts/fat_test_runner.py @quant-team @engineering-team
/scripts/freeze_and_tag.py @quant-team @engineering-team

# Tests (Quant + Engineering required)
/tests/ @quant-team @engineering-team

# Data pipeline (Engineering + Quant required)
/data/ @engineering-team @quant-team
/scripts/fetch_*.py @engineering-team @quant-team

# Infrastructure (Engineering required)
/.github/ @engineering-team
/docker/ @engineering-team
/scripts/deploy_*.py @engineering-team

# Documentation (Quant required)
/docs/ @quant-team
/README.md @quant-team

# Configuration files (Quant + Engineering required)
/pyproject.toml @quant-team @engineering-team
/requirements*.txt @quant-team @engineering-team
/config/*.yaml @quant-team @engineering-team

# Pilot kit (Quant + Engineering + Risk required)
/pilot_kit/ @quant-team @engineering-team @risk-team
```

### Team Definitions

```yaml
# .github/teams.yml
teams:
  quant-team:
    members:
      - quant-lead
      - quant-analyst-1
      - quant-analyst-2
    permissions:
      - read
      - write
      - admin
  
  engineering-team:
    members:
      - engineering-lead
      - senior-engineer-1
      - senior-engineer-2
    permissions:
      - read
      - write
      - admin
  
  risk-team:
    members:
      - risk-manager
      - risk-analyst-1
    permissions:
      - read
      - write
```

## Review Requirements

### Pull Request Requirements

1. **Minimum Reviewers**: 2 (1 Quant + 1 Engineering)
2. **Required Approvals**: 2 (1 Quant + 1 Engineering)
3. **Code Owner Review**: Required for owned files
4. **Stale Review Dismissal**: Enabled
5. **Review Deadline**: 48 hours

### Review Checklist

#### Quant Team Review
- [ ] Mathematical correctness verified
- [ ] Risk calculations accurate
- [ ] Performance metrics reasonable
- [ ] Model logic sound
- [ ] Data handling correct
- [ ] PIT safety maintained
- [ ] No lookahead bias
- [ ] Cost model realistic

#### Engineering Team Review
- [ ] Code quality standards met
- [ ] Performance implications considered
- [ ] Error handling adequate
- [ ] Logging appropriate
- [ ] Security considerations addressed
- [ ] Infrastructure impact assessed
- [ ] Monitoring/alerting updated
- [ ] Documentation updated

#### Risk Team Review (for pilot kit changes)
- [ ] Risk limits respected
- [ ] Compliance requirements met
- [ ] Incident procedures adequate
- [ ] Escalation paths clear
- [ ] Governance controls sufficient

## Change Management

### Change Types

1. **Hotfix** (P0)
   - Critical bug fixes
   - Security patches
   - Emergency rollbacks
   - Process: Fast-track with 1 approval

2. **Feature** (P1)
   - New functionality
   - Model improvements
   - Performance enhancements
   - Process: Standard review process

3. **Enhancement** (P2)
   - Minor improvements
   - Documentation updates
   - Process: Standard review process

4. **Maintenance** (P3)
   - Code cleanup
   - Dependency updates
   - Process: Standard review process

### Change Approval Matrix

| Change Type | Quant Review | Engineering Review | Risk Review | Management Approval |
|-------------|--------------|-------------------|-------------|-------------------|
| Hotfix      | Required     | Required          | Optional    | Required           |
| Feature     | Required     | Required          | Required    | Required           |
| Enhancement | Required     | Required          | Optional    | Optional           |
| Maintenance | Optional     | Required          | Optional    | Optional           |

## Compliance Requirements

### Regulatory Compliance
- [ ] All changes comply with applicable regulations
- [ ] Risk limits respected
- [ ] Reporting requirements met
- [ ] Audit trail maintained

### Security Compliance
- [ ] No secrets in code
- [ ] Dependencies scanned for vulnerabilities
- [ ] Access controls appropriate
- [ ] Data handling secure

### Operational Compliance
- [ ] Monitoring updated
- [ ] Alerting configured
- [ ] Documentation current
- [ ] Runbooks updated

## Incident Response

### Incident Classification
- **P0**: Critical (Kill-switch triggered, system down)
- **P1**: High (Performance degradation, data issues)
- **P2**: Medium (Minor issues, process deviations)
- **P3**: Low (Enhancements, documentation)

### Escalation Matrix

| Severity | Response Time | Escalation | Approval Required |
|----------|---------------|------------|-------------------|
| P0       | Immediate     | C-level    | CEO/CTO           |
| P1       | 1 hour        | VP-level   | VP Engineering    |
| P2       | 4 hours       | Director   | Director          |
| P3       | 24 hours      | Manager    | Manager           |

## Audit Requirements

### Regular Audits
- **Weekly**: Code quality and security scans
- **Monthly**: Compliance and risk reviews
- **Quarterly**: Full system audit
- **Annually**: External audit

### Audit Trail
- All changes logged with timestamps
- Review comments preserved
- Approval records maintained
- Decision rationale documented

## Training Requirements

### Mandatory Training
- **Quant Team**: PIT safety, risk management, model validation
- **Engineering Team**: Security, performance, monitoring
- **Risk Team**: Compliance, incident response, governance

### Training Schedule
- **Onboarding**: Within 30 days of joining
- **Annual**: Refresher training
- **Ad-hoc**: When new requirements introduced

## Monitoring and Reporting

### Governance Metrics
- **Code Review Time**: Average time to review
- **Approval Rate**: Percentage of changes approved
- **Incident Rate**: Number of incidents per month
- **Compliance Score**: Overall compliance rating

### Reporting Schedule
- **Daily**: Incident summary
- **Weekly**: Governance metrics
- **Monthly**: Compliance report
- **Quarterly**: Risk assessment

## Enforcement

### Violations
- **Minor**: Warning and education
- **Major**: Mandatory training
- **Critical**: Access suspension

### Appeals Process
1. Submit appeal to governance committee
2. Committee reviews within 48 hours
3. Decision communicated within 24 hours
4. Appeal to C-level if needed

## Sign-off

**Quant Lead**: _________________ Date: _________

**Engineering Lead**: _________________ Date: _________

**Risk Manager**: _________________ Date: _________

**Compliance Officer**: _________________ Date: _________

**CTO**: _________________ Date: _________
