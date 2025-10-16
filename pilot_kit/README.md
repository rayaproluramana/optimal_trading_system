# Controlled Pilot Kit
# ===================

This kit contains all necessary components for running a controlled pilot deployment.

## Contents

- `checklists/` - Pre-flight and daily checklists
- `runbooks/` - Operational procedures and incident response
- `kpis/` - Key Performance Indicators and monitoring
- `dashboard/` - Dashboard schema and visualization
- `templates/` - Report templates and documentation
- `governance/` - Branch protection and code ownership rules

## Quick Start

1. **Pre-Flight**: Run `checklists/pre_flight_checklist.md`
2. **Daily**: Execute `runbooks/daily_pilot_procedure.md`
3. **Monitor**: Track KPIs using `kpis/pilot_kpis.md`
4. **Incidents**: Follow `runbooks/incident_playbook.md`

## Pilot Duration

- **Phase**: 2-4 weeks paper trading
- **Mode**: Paper trading only (no live capital)
- **Success Criteria**: All FAT gates pass, KPIs within bounds

## Emergency Procedures

- **Kill Switch**: `nse-trader kill-switch --activate`
- **Incident Response**: See `runbooks/incident_playbook.md`
- **Rollback**: `git checkout pilot-YYYYMMDD`
