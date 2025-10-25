# Incident Playbook - Color-Coded Response System

## 🚨 **RED → Immediate Action Required**

### **RED Conditions (Hard Stops)**
- **Intraday DD < -2%** → HALT immediately
- **5D P&L < -80 bps** → HALT immediately  
- **CI-lo < 1.0** → HALT immediately
- **Reconciliation diff > 1e-4** → HALT immediately
- **Join coverage < 95% with orders** → HALT immediately
- **Capacity shock loss > 5%** → HALT immediately
- **Delay±1 Sharpe > base by 0.1** → HALT immediately

### **RED Response Protocol**
```bash
# 1. IMMEDIATE ACTIONS (within 30 seconds)
1. flatten → Set all positions to zero
2. exits-only → Disable new entries, allow exits only
3. preserve inputs (hashes) → Save current state
4. file incident → Log incident with severity HIGH
5. rollback to last *.stable tag → Deploy last known good version

# 2. COMMUNICATION (within 2 minutes)
- Alert: "RED INCIDENT - System halted"
- Notify: Trading lead, Risk manager, C-level
- Status: "INVESTIGATING - All trading halted"

# 3. INVESTIGATION (within 15 minutes)
- Root cause analysis
- Impact assessment
- Recovery plan
- Prevention measures

# 4. RECOVERY (within 1 hour)
- Deploy stable version
- Verify system health
- Resume trading (if safe)
- Post-incident review
```

### **RED Incident Template**
```yaml
incident:
  id: "RED-2025-10-27-001"
  timestamp: "2025-10-27T09:45:00Z"
  severity: "CRITICAL"
  status: "ACTIVE"
  
  trigger:
    condition: "Intraday DD < -2%"
    value: "-2.5%"
    threshold: "-2.0%"
  
  actions_taken:
    - "System halted at 09:45:00"
    - "All positions flattened"
    - "Exits-only mode activated"
    - "Stable version deployed"
  
  impact:
    pnl_impact: "-2.5%"
    positions_affected: "All"
    duration: "15 minutes"
  
  recovery:
    stable_version: "v2.0.1.stable"
    deployed_at: "09:50:00"
    verified_at: "09:55:00"
    resumed_at: "10:00:00"
  
  prevention:
    - "Enhanced DD monitoring"
    - "Earlier warning thresholds"
    - "Additional circuit breakers"
```

---

## ⚠️ **YELLOW → De-risk Actions**

### **YELLOW Conditions (Warning Signs)**
- **Orders P90 > 6** → Apply knobs
- **Costs median > 40 bps** → Apply knobs
- **Parent orders Max > 10** → Apply knobs
- **Participation > ADV cap** → Apply knobs
- **Queue carryover > 5** → Apply knobs
- **Policy divergences > 0** → Apply knobs
- **5D P&L < -50 bps** → Apply knobs

### **YELLOW Response Protocol**
```bash
# 1. AUTOMATIC KNOBS (within 1 minute)
1. ε +20 bps → Raise rebalance epsilon
2. ADV −0.005 → Reduce ADV cap
3. pmax −0.02 → Reduce participation max

# 2. STRESS DAY OVERRIDES (if stress flag)
- exits-only → Disable new entries
- tighter pmax → Further reduce participation
- ε +20 bps → Additional epsilon buffer

# 3. MONITORING (continuous)
- Watch for escalation to RED
- Track knob effectiveness
- Prepare for manual intervention

# 4. ESCALATION (if conditions worsen)
- If P90 > 8 → Consider RED actions
- If costs > 50 bps → Consider RED actions
- If DD < -1.5% → Consider RED actions
```

### **YELLOW Knob Application**
```yaml
yellow_response:
  timestamp: "2025-10-27T10:30:00Z"
  trigger: "Orders P90 = 7.2 > 6.0"
  
  automatic_knobs:
    rebalance_epsilon_bps: 370 → 390  # +20 bps
    adv_cap_p95: 0.075 → 0.070       # -0.005
    participation_max: 0.125 → 0.105  # -0.02
  
  stress_day_overrides:
    exits_only: true
    participation_max: 0.085           # Additional -0.02
    rebalance_epsilon_bps: 410        # Additional +20 bps
  
  monitoring:
    check_interval: "5 minutes"
    escalation_threshold: "P90 > 8"
    success_criteria: "P90 ≤ 6 within 30 minutes"
  
  effectiveness:
    before_knobs: "P90 = 7.2"
    after_knobs: "P90 = 5.8"
    time_to_effect: "15 minutes"
    status: "SUCCESS"
```

---

## ✅ **GREEN → Normal Operations**

### **GREEN Conditions (All Systems Go)**
- **Intraday DD > -2%** ✅
- **5D P&L > -80 bps** ✅
- **CI-lo ≥ 1.0** ✅
- **Reconciliation ≤ 1e-4** ✅
- **Join coverage ≥ 95%** ✅
- **Orders P90 ≤ 6** ✅
- **Costs median ≤ 40 bps** ✅
- **Policy divergences = 0** ✅

### **GREEN Operations Protocol**
```bash
# 1. CONTINUOUS MONITORING
- Real-time dashboard updates
- Automated parity proofs
- Guard hit tracking
- Performance metrics

# 2. ROUTINE CHECKS
- Every 5 minutes: Parity proofs
- Every 15 minutes: Cost analysis
- Every 30 minutes: Risk assessment
- Every hour: Performance review

# 3. PROACTIVE MAINTENANCE
- Monitor trend indicators
- Adjust parameters if needed
- Prepare for stress scenarios
- Document lessons learned

# 4. OPTIMIZATION
- Fine-tune parameters
- Improve efficiency
- Reduce costs
- Enhance performance
```

### **GREEN Status Dashboard**
```yaml
green_status:
  timestamp: "2025-10-27T11:00:00Z"
  overall_status: "GREEN"
  
  parity_panel:
    run_signature: "MATCH"
    intended_parents: "IDENTICAL"
    policy_diffs: 0
    transmit_mode: "live"
    guard_hits: 0
  
  integrity_panel:
    recon_diff: 1e-5
    coverage_pct: 96.2
    delay_sentinel: "ACTIVE"
  
  flow_panel:
    parent_orders_p90: 4.2
    participation: 6.8%
    queue_carryover: 1
  
  cost_panel:
    median_bps: 35.0
    p90_bps: 42.0
    capacity_tolerance: "WITHIN"
  
  risk_panel:
    intraday_dd: -0.3%
    pnl_5d: 25.0
    rolling_sharpe_20d: 1.68
    ci_lo: 1.25
```

---

## 📋 **Incident Response Checklist**

### **Pre-Incident Preparation**
- [ ] **Run signature verified** (paper = live)
- [ ] **Stable version tagged** (v2.0.1.stable)
- [ ] **Rollback procedure tested**
- [ ] **Communication channels ready**
- [ ] **Escalation contacts confirmed**
- [ ] **Incident logging system active**

### **During Incident**
- [ ] **Immediate action taken** (within 30 seconds)
- [ ] **Communication sent** (within 2 minutes)
- [ ] **Investigation started** (within 15 minutes)
- [ ] **Recovery plan executed** (within 1 hour)
- [ ] **Stakeholders updated** (continuous)

### **Post-Incident**
- [ ] **Root cause identified**
- [ ] **Prevention measures implemented**
- [ ] **Process improvements documented**
- [ ] **Team debrief conducted**
- [ ] **Lessons learned shared**

---

## 🔧 **Emergency Override Procedures**

### **Break Glass Protocol**
```bash
# EMERGENCY OVERRIDE (requires admin access)
1. Authenticate with admin credentials
2. Execute emergency halt command
3. Document reason for override
4. Notify all stakeholders
5. Begin incident response

# EMERGENCY COMMANDS
system_halt() {
    echo "EMERGENCY HALT ACTIVATED"
    flatten_all_positions
    disable_all_trading
    activate_exits_only
    log_emergency_action
    notify_stakeholders
}

manual_rollback() {
    echo "MANUAL ROLLBACK INITIATED"
    deploy_stable_version
    verify_system_health
    resume_trading_if_safe
    document_rollback_reason
}
```

### **Override Authorization**
```yaml
override_levels:
  level_1:  # Trading team lead
    conditions: ["YELLOW escalation", "System degradation"]
    actions: ["Apply knobs", "Reduce allocation"]
  
  level_2:  # Risk manager
    conditions: ["RED conditions", "Significant loss"]
    actions: ["Halt trading", "Flatten positions"]
  
  level_3:  # C-level
    conditions: ["Critical system failure", "Major incident"]
    actions: ["Emergency override", "Full system shutdown"]
```

---

## 📊 **Incident Metrics & KPIs**

### **Response Time Targets**
- **RED Response:** < 30 seconds
- **YELLOW Response:** < 1 minute
- **Communication:** < 2 minutes
- **Investigation:** < 15 minutes
- **Recovery:** < 1 hour

### **Success Metrics**
- **Mean Time to Detection (MTTD):** < 1 minute
- **Mean Time to Response (MTTR):** < 5 minutes
- **Mean Time to Recovery (MTTR):** < 30 minutes
- **Incident Resolution Rate:** > 95%
- **False Positive Rate:** < 5%

### **Incident Categories**
```yaml
incident_types:
  system_failure:
    examples: ["Hardware failure", "Network outage", "Database crash"]
    response: "RED"
    escalation: "Immediate"
  
  trading_error:
    examples: ["Order explosion", "Cost spike", "Coverage drop"]
    response: "YELLOW → RED"
    escalation: "5 minutes"
  
  performance_degradation:
    examples: ["High latency", "Increased costs", "Reduced efficiency"]
    response: "YELLOW"
    escalation: "15 minutes"
  
  security_incident:
    examples: ["Unauthorized access", "Data breach", "System compromise"]
    response: "RED"
    escalation: "Immediate"
```

---

## 🎯 **Monday Launch Incident Readiness**

### **Pre-Launch Checklist**
- [ ] **Incident playbook reviewed** by all team members
- [ ] **Emergency contacts confirmed** and accessible
- [ ] **Rollback procedure tested** in staging
- [ ] **Communication channels verified** (Slack, email, phone)
- [ ] **Monitoring alerts configured** and tested
- [ ] **Dashboard accessible** and functional
- [ ] **Stable version tagged** and ready
- [ ] **Team roles assigned** and documented

### **Launch Day Monitoring**
- [ ] **Dedicated incident commander** assigned
- [ ] **Real-time dashboard** monitored continuously
- [ ] **Alert thresholds** set appropriately
- [ ] **Escalation procedures** ready to execute
- [ ] **Communication plan** activated
- [ ] **Recovery procedures** on standby

### **Success Criteria**
- **Zero RED incidents** during launch
- **YELLOW incidents resolved** within 30 minutes
- **System stability** maintained throughout day
- **Performance targets** met or exceeded
- **Team coordination** smooth and effective

---

**🚨 This incident playbook ensures rapid, coordinated response to any issues during Monday's launch, minimizing impact and maximizing system reliability.**

