# Pre-Flight Checklist
# ===================

## System Readiness

### FAT Validation
- [ ] All FAT gates pass on current commit
- [ ] No tripwire violations detected
- [ ] Cost monotonicity holds
- [ ] Offset variability within bands
- [ ] Capacity meets target (≥2.5% ADV)
- [ ] OOS performance acceptable (≥60% of in-sample)
- [ ] PIT join audit passes
- [ ] Determinism tests pass

### Code Quality
- [ ] CV enforcement tests pass (`pytest tests/test_cv_enforcement*.py`)
- [ ] No banned CV patterns in codebase
- [ ] All linter checks pass
- [ ] Unit test coverage ≥80%
- [ ] Integration tests pass

### Configuration
- [ ] `config/fat_config.yaml` validated
- [ ] `config/app.yaml` production-ready
- [ ] `config/trading_config.yaml` approved
- [ ] Environment variables set
- [ ] Secrets properly configured

### Infrastructure
- [ ] Data pipeline operational
- [ ] Database connections tested
- [ ] Logging system configured
- [ ] Monitoring dashboards ready
- [ ] Alerting rules configured
- [ ] Kill-switch mechanism tested

### Documentation
- [ ] Runbooks reviewed and approved
- [ ] Incident playbook tested
- [ ] KPI definitions agreed upon
- [ ] Escalation procedures documented
- [ ] Contact information updated

## Pilot Setup

### Tag Creation
- [ ] Create pilot tag: `git tag pilot-YYYYMMDD`
- [ ] Push tag to repository
- [ ] Verify tag points to FAT-passing commit
- [ ] Document tag in pilot log

### Environment Preparation
- [ ] Deploy to pilot environment
- [ ] Verify all services running
- [ ] Test data connections
- [ ] Validate configuration
- [ ] Run smoke tests

### Team Readiness
- [ ] Pilot team briefed
- [ ] On-call schedule established
- [ ] Communication channels ready
- [ ] Escalation paths confirmed
- [ ] Training completed

## Final Verification

### System Tests
- [ ] End-to-end backtest successful
- [ ] Signal generation working
- [ ] Portfolio construction operational
- [ ] Risk management active
- [ ] Reporting functional

### Monitoring
- [ ] All KPIs tracking correctly
- [ ] Alerts configured and tested
- [ ] Dashboard displaying data
- [ ] Log aggregation working
- [ ] Incident detection active

### Approval
- [ ] Quant team approval
- [ ] Engineering team approval
- [ ] Risk team approval
- [ ] Compliance approval
- [ ] Management sign-off

## Go/No-Go Decision

**GO Criteria** (All must be checked):
- [ ] All FAT gates pass
- [ ] No critical issues outstanding
- [ ] Team ready and trained
- [ ] Infrastructure stable
- [ ] Monitoring operational
- [ ] Incident response tested

**NO-GO Criteria** (Any one triggers NO-GO):
- [ ] FAT gates fail
- [ ] Critical infrastructure issues
- [ ] Team not ready
- [ ] Monitoring gaps
- [ ] Incident response not tested

## Sign-off

**Quant Lead**: _________________ Date: _________

**Engineering Lead**: _________________ Date: _________

**Risk Manager**: _________________ Date: _________

**Pilot Start Date**: _________

**Pilot End Date**: _________
