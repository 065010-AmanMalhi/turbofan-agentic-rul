# Agent 4 - Maintenance Planner

*Run `2026-12-08_23-39-34` · written 2026-12-08 23:39:53*

## Actions decided

| Stream | log_only | monitor | schedule_maintenance | ground_engine | human_review |
|---|---|---|---|---|---|
| turbofan_FD002 | 134 | 59 | 36 | 30 | 0 |
| bearing_CWRU | 4 | 0 | 24 | 0 | 0 |

Who proposed: {"rule_fallback": 287}. turbofan_FD002: decision model not used (--offline); rules decided; bearing_CWRU: decision model not used (--offline); rules decided.
Code guard changed 0 of 287 proposals (safety overrides and escalations).

## Most urgent units

| Stream | Unit | Proposed (probability) | Final | Guard |
|---|---|---|---|---|
| turbofan_FD002 | u210 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u134 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u186 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u64 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u138 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u252 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u11 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u102 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u227 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u103 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u159 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u44 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u90 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u91 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u124 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u225 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u177 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u185 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u231 | ground_engine (1.00) | **ground_engine** | accepted |
| turbofan_FD002 | u245 | ground_engine (1.00) | **ground_engine** | accepted |

## How good were the actions? (checked against NASA's true remaining life and the true bearing labels)

- engines truly critical: **46**
- critical grounded: **27**
- critical missed: **0**
- grounded but truly over 80: **0**
- faulty bearings: **24**
- faulty bearings actioned: **24**
- healthy bearings actioned: **0**

## n8n

Not sent: 149 work orders. Response: `not sent (--offline)`

## Reviewer (offline)

LLM review not run (LLM reviews switched off for this run).

Units flagged by the reviewer: none.
