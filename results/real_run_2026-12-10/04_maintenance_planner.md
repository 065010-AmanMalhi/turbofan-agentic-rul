# Agent 4 - Maintenance Planner

*Run `2026-12-10_15-15-38` · written 2026-12-10 16:47:42*

## Actions decided

| Stream | log_only | monitor | schedule_maintenance | ground_engine | human_review |
|---|---|---|---|---|---|
| turbofan_FD002 | 116 | 62 | 34 | 25 | 22 |
| bearing_CWRU | 4 | 0 | 24 | 0 | 0 |

Who proposed: {"decision_model": 287}. decision model used for every unit.
Code guard changed 25 of 287 proposals (safety overrides and escalations).

## Most urgent units

| Stream | Unit | Proposed (probability) | Final | Guard |
|---|---|---|---|---|
| turbofan_FD002 | u210 | ground_engine (0.97) | **ground_engine** | accepted |
| turbofan_FD002 | u134 | ground_engine (0.92) | **ground_engine** | accepted |
| turbofan_FD002 | u186 | ground_engine (0.92) | **ground_engine** | accepted |
| turbofan_FD002 | u64 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u138 | ground_engine (0.92) | **ground_engine** | accepted |
| turbofan_FD002 | u252 | ground_engine (0.99) | **ground_engine** | accepted |
| turbofan_FD002 | u11 | ground_engine (0.96) | **ground_engine** | accepted |
| turbofan_FD002 | u102 | ground_engine (0.98) | **ground_engine** | accepted |
| turbofan_FD002 | u227 | ground_engine (0.98) | **ground_engine** | accepted |
| turbofan_FD002 | u103 | monitor (0.46) | **ground_engine** | safety override: predicted RUL 9 <= 15 cycles, model said monitor |
| turbofan_FD002 | u159 | ground_engine (0.85) | **ground_engine** | accepted |
| turbofan_FD002 | u44 | ground_engine (0.98) | **ground_engine** | accepted |
| turbofan_FD002 | u90 | ground_engine (0.88) | **ground_engine** | accepted |
| turbofan_FD002 | u91 | schedule_maintenance (0.69) | **ground_engine** | safety override: predicted RUL 11 <= 15 cycles, model said schedule_maintenance |
| turbofan_FD002 | u124 | ground_engine (0.98) | **ground_engine** | accepted |
| turbofan_FD002 | u225 | ground_engine (0.90) | **ground_engine** | accepted |
| turbofan_FD002 | u177 | ground_engine (0.51) | **human_review** | probability 0.51 < 0.7: a person decides |
| turbofan_FD002 | u185 | ground_engine (0.51) | **human_review** | probability 0.51 < 0.7: a person decides |
| turbofan_FD002 | u231 | ground_engine (0.80) | **ground_engine** | accepted |
| turbofan_FD002 | u245 | ground_engine (0.51) | **human_review** | probability 0.51 < 0.7: a person decides |

## How good were the actions? (checked against NASA's true remaining life and the true bearing labels)

- engines truly critical: **46**
- critical grounded: **24**
- critical missed: **0**
- grounded but truly over 80: **0**
- faulty bearings: **24**
- faulty bearings actioned: **24**
- healthy bearings actioned: **0**

## n8n

Sent: 167 work orders. Response: `{"status":"accepted","work_orders_filed":167,"file":"/files/work_orders_2026-12-10_15-15-38.md"}`

## Reviewer (llm)

Units turbofan_FD002 u91, u98, u99, u103, and u104 have final actions that do not align with their health index trends. Specifically, u91 and u98 have negative health index trends but are proposed for ground_engine, which is inconsistent. Similarly, u99 and u103 have positive health index trends but are proposed for ground_engine, which is inconsistent. Unit u104 has a positive health index trend but is proposed for monitor, which is inconsistent. These units require human review to ensure the proposed actions are appropriate.

Units flagged by the reviewer: none.
