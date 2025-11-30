# Dhandhasuru - B2B Credit Guarantee Platform

## Overview

Dhandhasuru is a B2B credit guarantee platform for Indian retailers where suppliers can sell inventory on credit with platform payment guarantees. If retailers default, the system triggers loan conversion via fintech/NBFC partners.

## Architecture

This is a **microservice-ready modular monolith** - a single Python process with strict service boundaries that can later be extracted into containerized microservices with Kafka.

### Technology Stack

- **Backend**: FastAPI with Python 3.11
- **Database**: PostgreSQL (Neon-backed via Replit)
- **Frontend**: React 19 + Vite + TailwindCSS v4
- **Authentication**: JWT with RBAC (Role-Based Access Control)
- **Event Bus**: In-memory pub/sub (Kafka-replaceable)

### Project Structure

```
/
├── core/                     # Core infrastructure
│   ├── config.py            # Application settings
│   ├── database.py          # SQLAlchemy setup
│   ├── security.py          # JWT & password hashing
│   ├── event_bus.py         # In-memory event bus
│   ├── logging_config.py    # Logging setup
│   └── exceptions.py        # Custom exceptions
│
├── services/                 # Service modules (each independently extractable)
│   ├── auth_service/        # JWT auth, user management, RBAC
│   ├── kyc_service/         # Retailer/Supplier onboarding, KYC validation
│   ├── credit_scoring_service/  # Rule-based scoring, limit assignment
│   ├── invoice_service/     # Invoice management, POD upload
│   ├── guarantee_engine/    # Exposure reservation, guarantee activation
│   ├── fintech_connector/   # NBFC integration, loan conversion
│   ├── payments_service/    # Payment processing (mock gateway)
│   ├── ledger_service/      # Immutable audit trail
│   ├── notifications_service/  # SMS/Email (mock)
│   └── admin_service/       # KPIs, overrides, audit logs
│
├── frontend/                 # React SPA
│   ├── src/
│   │   ├── api/             # API client
│   │   ├── components/      # Reusable UI components
│   │   ├── contexts/        # React contexts (Auth)
│   │   └── pages/           # Role-based dashboards
│   │       ├── auth/        # Login, Register
│   │       ├── retailer/    # Retailer dashboard
│   │       ├── supplier/    # Supplier dashboard
│   │       ├── fintech/     # Fintech/NBFC dashboard
│   │       └── admin/       # Admin dashboard
│   └── dist/                # Built frontend (served by FastAPI)
│
├── scripts/                  # Utility scripts
│   ├── seed_demo_data.py    # Create demo accounts
│   └── demo_flow.py         # End-to-end simulation
│
└── main.py                  # FastAPI application entry point
```

## User Roles

| Role | Description |
|------|-------------|
| **Retailer** | Onboard, complete KYC, view credit, pay invoices |
| **Supplier** | Create invoices, upload POD, view exposures, activate guarantees |
| **Fintech** | Approve/decline loans, manage EMI schedules |
| **Admin** | Full platform access, KPIs, manual overrides |

## Demo Accounts

All demo accounts use password: `demo123`

| Role | Email |
|------|-------|
| Retailer | retailer@demo.com |
| Supplier | supplier@demo.com |
| Fintech | fintech@demo.com |
| Admin | admin@demo.com |

## API Endpoints

All API endpoints are prefixed with `/api/v1/`

| Service | Prefix | Description |
|---------|--------|-------------|
| Auth | `/auth` | Login, register, profile |
| KYC | `/kyc` | Submit/check KYC status |
| Credit | `/credit` | Credit scores, limits |
| Invoices | `/invoices` | CRUD, POD upload |
| Guarantee | `/guarantee` | Exposure, activation |
| Loans | `/loans` | Loan requests, EMI |
| Payments | `/payments` | Record payments |
| Ledger | `/ledger` | Audit trail |
| Notifications | `/notifications` | User notifications |
| Admin | `/admin` | Dashboard, users, overrides |

## Key Flows

### 1. Retailer Onboarding
1. Register as retailer
2. Submit KYC (PAN, GST, bank details)
3. Admin approves KYC
4. Credit score calculated
5. Credit limit assigned

### 2. Credit Sale with Guarantee
1. Supplier creates invoice for retailer
2. Supplier activates platform guarantee
3. Platform reserves exposure against retailer credit
4. Supplier ships goods (uploads POD)

### 3. Default & Recovery
1. Invoice due date passes without payment
2. Platform marks invoice as defaulted
3. Platform pays out supplier (guarantee)
4. Debt converts to loan via NBFC partner
5. Retailer repays through EMIs

## Event Bus

The in-memory event bus enables loose coupling between services. Events:

- `kyc.approved` - Triggers credit assessment
- `invoice.created` - Records in ledger
- `guarantee.activated` - Creates exposure
- `invoice.defaulted` - Triggers payout & loan
- `payment.received` - Updates ledger
- `credit_limit.changed` - Credit limit adjustments
- `entity.blocked` - Hard block applied (syncs CreditLimit.is_blocked)
- `entity.unblocked` - Block cleared
- `entity.block_checked` - Rule evaluation completed

## Microservice Extraction Guide

Each service module can be extracted by:

1. Creating a new FastAPI application with the service's router
2. Replacing `get_db` with direct database connection
3. Replacing event_bus with Kafka producer/consumer
4. Adding service discovery (Consul/Kubernetes)
5. Adding API gateway (Kong/Traefik)

## Development

### Running Locally

The application runs automatically via the configured workflow on port 5000.

### Seeding Demo Data

```bash
python scripts/seed_demo_data.py
```

### Running Demo Flow

```bash
python scripts/demo_flow.py
```

### Rebuilding Frontend

```bash
cd frontend && npm run build
```

## Recent Changes

- 2025-11-30: Frontend Professional Upgrade
  - New UI component library: Modal, EmptyState, LoadingState, Alert, Table
  - Enhanced components: Card (variants, skeleton), Button (icons, loading, groups), Input (password toggle, search, select)
  - Layout upgrade with role-specific gradient headers (Retailer/orange, Supplier/emerald, Fintech/blue, Admin/purple)
  - Redesigned all 4 dashboards with consistent PageHeader, PageLoader, Table components
  - Form improvements: Alert-based error messages, PasswordInput with visibility toggle, autocomplete attributes
  - Design system tokens: shadows (card, card-hover, button, nav), animations (fadeIn, slideUp, shimmer)
  - Full responsive support with sm:, lg: breakpoints

- 2025-11-30: Security & Scheduler Enhancements
  - Logout endpoint with token blacklisting (`POST /auth/logout`, `POST /auth/logout/all`)
  - Brute force protection on login (5 failed attempts = 15 minute lockout)
  - LoginAttempt model tracks all login attempts with IP, user-agent, and failure reasons
  - TokenBlacklist model for invalidating access tokens on logout
  - Enhanced health check (`GET /health/detailed`) with database connectivity testing
  - Scheduler endpoints for automated tasks:
    - `POST /api/v1/scheduler/run-overdue-check` - Mark overdue invoices
    - `POST /api/v1/scheduler/run-emi-check` - Check and escalate overdue EMIs
    - `POST /api/v1/scheduler/cleanup-tokens` - Clean expired blacklisted tokens
  - New models: TokenBlacklist, LoginAttempt

- 2025-11-30: Phase 5 Complete - Fintech Connector
  - FintechPartnerConfig model with API settings, auth tokens, rate limits, and supported loan products
  - Automatic partner selection algorithm in create_loan_request:
    - Filters by tenant, active status, loan amount range (min_loan_amount, max_loan_amount)
    - Filters by risk appetite: minimum credit score threshold, maximum delinquency tolerance
    - Prioritizes primary partner, then sorts by priority field
    - Records selection result in loan request's risk_metadata
    - Falls back to no partner if no eligible match found
  - RiskMetadataService builds comprehensive risk profiles with 12+ data points:
    - Credit score, utilization, payment history, delinquency count
    - Overdue amounts, days since last payment, KYC status
    - Guarantee history, default counts, risk grade classification
  - WebhookService with HMAC-SHA256 signature validation for secure callbacks
  - Webhook endpoints: loan-approved, loan-declined, loan-disbursed, emi-paid, loan-closed
  - Co-financing support:
    - CoLender model with configurable share percentages and risk appetite
    - CoLenderLoanSplit for splitting loans among multiple lenders
    - CoLenderRepaymentDistribution for proportional EMI distribution
    - Automatic EMI distribution when payments are received
  - EMI Management:
    - LoanRestructuring with tenure extension, EMI reduction, moratorium, interest revision
    - LoanPrepayment with partial/full settlement, tenure vs EMI reduction options
    - LoanForeclosure with quote generation and interest savings calculation
    - OverdueEscalation with 6 levels (SMS → Call → Email → Collection → Legal → NPA)
  - New models: FintechPartnerConfig, PartnerAPILog, CoLender, CoLenderLoanSplit, CoLenderRepaymentDistribution, LoanRestructuring, LoanPrepayment, LoanForeclosure, OverdueEscalation, FintechWebhookLog
  - 30+ new API endpoints for partner management, webhooks, co-financing, and EMI management
  - Strict tenant isolation with enhanced security on all webhook operations

- 2025-11-30: Phase 4 Complete - Credit/Guarantee Engine
  - Real-time exposure reservation with pessimistic locking (SELECT FOR UPDATE)
  - Dynamic credit limit adjustments with CreditLimitHistory tracking
  - Delinquency detection system with severity levels (LOW/MEDIUM/HIGH/CRITICAL)
  - Auto limit reductions based on delinquency score (10-50%)
  - CREDIT_LIMIT_CHANGED event topic for limit adjustment workflows
  - Payout settlement with fee calculation:
    - PayoutSettlement model with complete fee breakdown
    - SettlementFeeConfig for configurable tenant/supplier rates
    - Default rates: 2% platform fee, 0.5% processing fee, 18% GST
    - Settlement lifecycle: pending → processing → completed/failed/reversed
  - Full reversal handling with credit release
  - Recovery tracking with proportional credit restoration
  - Soft/Hard Block Rule Engine:
    - BlockRule model with configurable conditions (utilization, delinquency, overdue count, etc.)
    - BlockRecord for tracking active blocks on entities
    - BlockOverride for admin overrides on soft blocks
    - BlockCheckLog for audit trail of rule evaluations
    - 8 rule condition types: credit_utilization_pct, delinquency_score, overdue_invoices_count, overdue_amount, days_since_last_payment, kyc_status, credit_score, default_count
    - 8 operators: gt, gte, lt, lte, eq, neq, in, not_in
    - Priority-based rule evaluation
    - Seed default rules endpoint for quick tenant setup
  - New models: CreditLimitHistory, DelinquencyRecord, PayoutSettlement, SettlementFeeConfig, RecoveryRecord, PayoutReversal, BlockRule, BlockRecord, BlockOverride, BlockCheckLog
  - 25+ new API endpoints for settlements, reversals, recoveries, blocks, and overrides
  - Strict tenant isolation with pessimistic locking on all mutations

- 2025-11-30: Phase 3 Complete - Invoice Lifecycle State Machine
  - InvoiceStateMachine class with validated status transitions
  - 13 invoice statuses: DRAFT, ISSUED, DISPATCHED, PENDING, ACTIVE, DUE, OVERDUE, PARTIALLY_PAID, PAID, DISPUTED, DEFAULTED, CLOSED, CANCELLED
  - Partial payment support via InvoicePayment model with auto-transition to PARTIALLY_PAID/PAID
  - Status history tracking via InvoiceStatusHistory model
  - Configurable supplier auto-numbering with explicit opt-in:
    - Suppliers must call POST /ledger/sequences to enable sequential numbering
    - Unconfigured suppliers get timestamp-based invoice numbers (INV-T{tenant}S{supplier}-{timestamp}-{uuid})
    - GET /ledger/sequences/{supplier_id}/check to verify sequence configuration
  - 18 new invoice API endpoints for full lifecycle management

- 2025-11-30: Phase 2 Complete - Ledger & Double-Entry Accounting
  - Journal and JournalEntry models for double-entry ready ledger
  - TaxComponent model for GST-ready invoicing
  - PartyBalance model with aging buckets (0-30, 31-60, 61-90, 90+ days)
  - Export capabilities: CSV, JSON, GSTR-1 style reports
  - Account management with chart of accounts structure

- 2025-11-30: Phase 1 Complete - Multi-Tenant System & Auth
  - Tenant model with strict tenant_id isolation across 25 tables
  - Invitation model for invite-based onboarding
  - OTPToken model for OTP-based authentication
  - AuditLog model with comprehensive action tracking

- 2024-11-30: Initial MVP implementation
  - Complete 10-service modular monolith
  - React frontend with 4 role-based dashboards
  - PostgreSQL with SQLAlchemy ORM
  - JWT authentication with RBAC
  - Demo data seeding scripts

## Upcoming Phases

### Phase 6: Payments/Reconciliation (Next)
- Adapter pattern for UPI, bank transfer, payment gateways
- Reconciliation engine (exact/fuzzy matching by amount/date)
- Refunds and reversal workflows

### Phase 7: Collections/Notifications
- Scheduled reminders with configurable retry policy
- Automated escalation workflows and CRM webhooks

### Phase 8: Inventory/POS
- Product catalog with SKU, HSN, pricing
- Stock adjustments and POS integration API
