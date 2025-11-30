# Dhandhasuru - Technical Documentation

## B2B Credit Guarantee Platform for Indian Retailers

**Version:** 1.0.0  
**Last Updated:** November 30, 2025

---

## Table of Contents

1. [Overall Architecture](#1-overall-architecture)
2. [Microservices](#2-microservices)
3. [API Reference](#3-api-reference)
4. [Database Schema](#4-database-schema)
5. [Frontend Architecture](#5-frontend-architecture)
6. [Deployment](#6-deployment)
7. [Integrations](#7-integrations)
8. [Security](#8-security)
9. [Known Issues & Pending Work](#9-known-issues--pending-work)

---

## 1. Overall Architecture

### 1.1 High-Level System Design

Dhandhasuru is a **microservice-ready modular monolith** - a single Python process with strict service boundaries that can later be extracted into containerized microservices with Kafka.

```
┌─────────────────────────────────────────────────────────────────────┐
│                          FRONTEND (React SPA)                        │
│   ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │
│   │  Retailer   │ │  Supplier   │ │   Fintech   │ │    Admin    │   │
│   │  Dashboard  │ │  Dashboard  │ │  Dashboard  │ │  Dashboard  │   │
│   └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘   │
└────────────────────────────────┬────────────────────────────────────┘
                                 │ REST API (JWT Auth)
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      FastAPI Application                             │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                     Core Infrastructure                       │   │
│  │  ┌─────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────────┐  │   │
│  │  │ Config  │ │ Database │ │ Security │ │ In-Memory Event  │  │   │
│  │  │         │ │ (SQLAlch)│ │  (JWT)   │ │      Bus         │  │   │
│  │  └─────────┘ └──────────┘ └──────────┘ └──────────────────┘  │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  ┌────────────────────── Service Modules ───────────────────────┐   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ │   │
│  │  │  Auth   │ │   KYC   │ │ Credit  │ │ Invoice │ │Guarantee│ │   │
│  │  │ Service │ │ Service │ │ Scoring │ │ Service │ │ Engine  │ │   │
│  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘ │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ │   │
│  │  │ Fintech │ │Payments │ │ Ledger  │ │ Notif.  │ │  Admin  │ │   │
│  │  │Connector│ │ Service │ │ Service │ │ Service │ │ Service │ │   │
│  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘ │   │
│  └──────────────────────────────────────────────────────────────┘   │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    PostgreSQL Database (Neon-backed)                 │
│   Multi-tenant with tenant_id isolation across all tables            │
└─────────────────────────────────────────────────────────────────────┘
```

### 1.2 Technology Stack

| Layer | Technology |
|-------|------------|
| **Backend** | Python 3.11, FastAPI |
| **Database** | PostgreSQL (Neon-backed via Replit) |
| **ORM** | SQLAlchemy 2.0 |
| **Frontend** | React 19, Vite, TailwindCSS v4 |
| **Authentication** | JWT with RBAC |
| **Event Bus** | In-memory pub/sub (Kafka-replaceable) |
| **API Documentation** | OpenAPI/Swagger (auto-generated) |

### 1.3 Module Interactions

```
┌──────────────┐     kyc.submitted     ┌──────────────┐
│  KYC Service │ ─────────────────────▶│ Credit       │
│              │                       │ Scoring      │
└──────────────┘                       └──────────────┘
                                              │
                                              │ credit.approved
                                              ▼
┌──────────────┐   invoice.created     ┌──────────────┐
│   Invoice    │ ─────────────────────▶│   Ledger     │
│   Service    │                       │   Service    │
└──────────────┘                       └──────────────┘
       │
       │ exposure.reserved
       ▼
┌──────────────┐  guarantee.activated  ┌──────────────┐
│  Guarantee   │ ─────────────────────▶│   Fintech    │
│   Engine     │                       │  Connector   │
└──────────────┘                       └──────────────┘
       │                                      │
       │ payout.completed                     │ loan.approved
       ▼                                      ▼
┌──────────────┐   payment.received    ┌──────────────┐
│   Payments   │ ─────────────────────▶│Notifications │
│   Service    │                       │   Service    │
└──────────────┘                       └──────────────┘
```

### 1.4 Project Structure

```
/
├── core/                     # Core infrastructure
│   ├── config.py            # Application settings (Pydantic)
│   ├── database.py          # SQLAlchemy setup
│   ├── security.py          # JWT, password hashing, RBAC
│   ├── event_bus.py         # In-memory event bus
│   ├── logging_config.py    # Logging setup
│   └── exceptions.py        # Custom exceptions
│
├── services/                 # Service modules
│   ├── auth_service/        # Authentication & user management
│   ├── kyc_service/         # Retailer/Supplier onboarding
│   ├── credit_scoring_service/  # Credit assessment
│   ├── invoice_service/     # Invoice lifecycle management
│   ├── guarantee_engine/    # Exposure & guarantee management
│   ├── fintech_connector/   # NBFC integration
│   ├── payments_service/    # Payment processing
│   ├── ledger_service/      # Audit trail & accounting
│   ├── notifications_service/  # Alerts & reminders
│   └── admin_service/       # Dashboard & management
│
├── frontend/                 # React SPA
│   ├── src/
│   │   ├── api/             # API client (axios)
│   │   ├── components/      # Reusable UI components
│   │   ├── contexts/        # React contexts (Auth)
│   │   └── pages/           # Role-based dashboards
│   └── dist/                # Built frontend
│
├── scripts/                  # Utility scripts
├── main.py                  # FastAPI entry point
└── replit.md                # Project documentation
```

---

## 2. Microservices

### 2.1 Auth Service

**Purpose:** User authentication, authorization, session management, and multi-tenancy.

**Models:**
- `Tenant` - Multi-tenant organizations
- `User` - User accounts with roles
- `Invitation` - Invite-based onboarding
- `OTPToken` - Phone/email verification
- `AuditLog` - Comprehensive action tracking
- `RefreshToken` - Session management
- `TokenBlacklist` - Logout token invalidation
- `LoginAttempt` - Brute force protection

**Key Features:**
- JWT access/refresh tokens with JTI tracking
- Role-based access control (RBAC)
- Brute force protection (5 attempts = 15 min lockout)
- Token blacklisting for logout
- Multi-tenant isolation via `tenant_id`

**Events Published:**
- `user.created` - New user registration

---

### 2.2 KYC Service

**Purpose:** Retailer and supplier onboarding with KYC verification.

**Models:**
- `Retailer` - Retailer profiles with KYC status
- `Supplier` - Supplier profiles
- `FintechPartner` - NBFC partner profiles

**Key Features:**
- Multi-step KYC workflow (pending → documents_submitted → approved/rejected)
- PAN/GST validation
- Bank account verification
- KYC document storage

**Events Published:**
- `kyc.submitted` - KYC documents submitted
- `kyc.completed` - KYC verification completed

---

### 2.3 Credit Scoring Service

**Purpose:** Credit assessment, limit assignment, and delinquency management.

**Models:**
- `CreditLimit` - Retailer credit limits with utilization tracking
- `CreditScoreHistory` - Score change history
- `CreditLimitHistory` - Limit adjustment tracking
- `DelinquencyRecord` - Overdue payment tracking
- `BlockRule` - Soft/hard block rule engine
- `BlockRecord` - Active blocks
- `BlockOverride` - Admin overrides
- `BlockCheckLog` - Rule evaluation audit

**Key Features:**
- Rule-based credit scoring algorithm
- Dynamic credit limit adjustments
- Real-time utilization tracking
- Delinquency detection with severity levels
- Soft/hard block rule engine with 8 condition types

**Events Published:**
- `credit.scored` - Credit score calculated
- `credit.approved` - Credit limit assigned
- `credit.limit_changed` - Limit adjusted
- `entity.blocked` / `entity.unblocked` - Block status changes

---

### 2.4 Invoice Service

**Purpose:** Full invoice lifecycle management with state machine.

**Models:**
- `Invoice` - Invoices with 13 status states
- `InvoicePayment` - Partial payment records
- `InvoiceStatusHistory` - Status transition audit

**Key Features:**
- State machine with validated transitions
- 13 statuses: DRAFT, ISSUED, DISPATCHED, PENDING, ACTIVE, DUE, OVERDUE, PARTIALLY_PAID, PAID, DISPUTED, DEFAULTED, CLOSED, CANCELLED
- Partial payment support with auto-transition
- POD (Proof of Delivery) upload
- Dispute management

**Events Published:**
- `invoice.created` - New invoice
- `invoice.due` - Invoice due date reached

---

### 2.5 Guarantee Engine

**Purpose:** Credit guarantee exposure management and payout processing.

**Models:**
- `Exposure` - Guaranteed exposure records
- `GuaranteeEvent` - Guarantee activation events
- `PayoutSettlement` - Settlement with fee breakdown
- `SettlementFeeConfig` - Configurable fee rates
- `RecoveryRecord` - Post-default recovery tracking
- `PayoutReversal` - Reversal handling
- `RetailerBlock` / `SupplierBlock` - Entity blocks

**Key Features:**
- Real-time exposure reservation with pessimistic locking
- Guarantee activation on invoice default
- Settlement with configurable fees (platform fee, processing fee, GST)
- Full reversal handling with credit release
- Recovery tracking with proportional credit restoration

**Events Published:**
- `exposure.reserved` / `exposure.released` - Exposure lifecycle
- `guarantee.activated` - Default triggered
- `payout.initiated` / `payout.completed` - Supplier payouts

---

### 2.6 Fintech Connector

**Purpose:** NBFC integration for loan conversion and EMI management.

**Models:**
- `LoanRequest` - Loan conversion requests
- `LoanRepayment` - EMI payment records
- `FintechPartnerConfig` - Partner API configuration
- `PartnerAPILog` - API call logging
- `CoLender` - Co-lending partners
- `CoLenderLoanSplit` - Loan splits among lenders
- `CoLenderRepaymentDistribution` - EMI distribution
- `LoanRestructuring` - Tenure/EMI modifications
- `LoanPrepayment` - Early payment handling
- `LoanForeclosure` - Loan closure
- `OverdueEscalation` - 6-level escalation (SMS → Call → Email → Collection → Legal → NPA)
- `FintechWebhookLog` - Webhook audit

**Key Features:**
- Automatic partner selection algorithm
- Comprehensive risk metadata (12+ data points)
- HMAC-SHA256 webhook signature validation
- Co-financing with proportional EMI distribution
- EMI management (restructuring, prepayment, foreclosure)
- Automated overdue escalation

**Events Published:**
- `loan.requested` / `loan.approved` / `loan.declined`
- `payment.received`

---

### 2.7 Payments Service

**Purpose:** Payment processing and reconciliation.

**Models:**
- `Payment` - Payment transactions

**Key Features:**
- Invoice payment processing
- Supplier payout management
- Payment gateway callback handling
- Payment summary and reporting

**Events Published:**
- `payment.received` - Payment processed

---

### 2.8 Ledger Service

**Purpose:** Immutable audit trail and double-entry accounting.

**Models:**
- `LedgerEntry` - Append-only event log
- `Account` - Chart of accounts
- `Journal` / `JournalEntry` - Double-entry journals
- `PartyBalance` - Balance with aging buckets
- `TaxComponent` - GST-ready tax records
- `InvoiceNumberSequence` - Auto-numbering
- `SyncQueue` - External sync queue

**Key Features:**
- Immutable ledger entries
- Double-entry accounting ready
- Aging buckets (0-30, 31-60, 61-90, 90+ days)
- Export: CSV, JSON, GSTR-1 style reports
- Configurable invoice auto-numbering

---

### 2.9 Notifications Service

**Purpose:** User notifications via multiple channels.

**Models:**
- `Notification` - User notifications

**Key Features:**
- Multi-channel support (SMS, email, in-app)
- Bulk notification sending
- Read/unread tracking
- Unread count API

---

### 2.10 Admin Service

**Purpose:** Platform administration and monitoring.

**Models:**
- `AuditLog` - Admin action audit

**Key Features:**
- KPI dashboard
- User management (activate/deactivate)
- Credit override capability
- Reconciliation reports
- Audit log access

---

## 3. API Reference

### 3.1 Base URL & Versioning

- **Base URL:** `https://<domain>/api/v1`
- **API Version:** v1 (path-based versioning)
- **Documentation:** `/docs` (Swagger UI) or `/redoc`

### 3.2 Authentication

All authenticated endpoints require:
```
Authorization: Bearer <access_token>
```

**Token Structure:**
- Access Token: 1 hour expiry, contains `jti` (JWT ID)
- Refresh Token: 7 days expiry

### 3.3 Error Response Format

```json
{
  "detail": "Error message description"
}
```

**HTTP Status Codes:**
- `200` - Success
- `201` - Created
- `400` - Bad Request
- `401` - Unauthorized
- `403` - Forbidden
- `404` - Not Found
- `429` - Too Many Requests (rate limited/locked)
- `500` - Internal Server Error

### 3.4 Complete API Endpoint List

#### Auth Service (`/api/v1/auth`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/register` | None | Register new user |
| POST | `/register/invite` | None | Register with invitation |
| POST | `/login` | None | Login (brute force protected) |
| POST | `/logout` | Bearer | Logout current session |
| POST | `/logout/all` | Bearer | Logout all devices |
| POST | `/refresh` | Bearer | Refresh access token |
| GET | `/me` | Bearer | Get current user info |
| PUT | `/me` | Bearer | Update profile |
| POST | `/change-password` | Bearer | Change password |
| POST | `/password-reset/request` | None | Request password reset |
| POST | `/password-reset/confirm` | None | Confirm password reset |
| POST | `/otp/request` | None | Request OTP |
| POST | `/otp/verify` | None | Verify OTP |
| GET | `/users` | Admin | List all users |
| GET | `/users/{id}` | Admin | Get user by ID |
| POST | `/users/{id}/deactivate` | Admin | Deactivate user |
| POST | `/users/{id}/reactivate` | Admin | Reactivate user |

#### Tenant Management (`/api/v1/tenants`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/` | Admin | Create tenant |
| GET | `/` | Admin | List tenants |
| GET | `/{id}` | Admin | Get tenant |
| PUT | `/{id}` | Admin | Update tenant |

#### Invitations (`/api/v1/invitations`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/` | Bearer | Create invitation |
| GET | `/` | Bearer | List invitations |
| GET | `/{token}` | None | Validate invitation token |
| DELETE | `/{id}` | Bearer | Cancel invitation |

#### KYC Service (`/api/v1/kyc`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/retailer/onboard` | Bearer | Create retailer profile |
| POST | `/retailer/submit` | Bearer | Submit KYC documents |
| GET | `/retailer/status` | Bearer | Get KYC status |
| GET | `/retailer/me` | Bearer | Get my retailer profile |
| GET | `/retailers` | Admin/Supplier | List retailers |
| GET | `/retailers/{id}` | Admin/Supplier | Get retailer |
| POST | `/retailers/{id}/approve` | Admin | Approve KYC |
| POST | `/retailers/{id}/reject` | Admin | Reject KYC |
| POST | `/supplier/onboard` | Bearer | Create supplier profile |
| GET | `/supplier/me` | Bearer | Get my supplier profile |
| GET | `/suppliers` | Admin | List suppliers |

#### Credit Scoring (`/api/v1/credit`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/score/{retailer_id}` | Admin | Calculate credit score |
| POST | `/limit/assign` | Admin | Assign credit limit |
| GET | `/limit/me` | Bearer | Get my credit limit |
| GET | `/limit/{retailer_id}` | Admin/Supplier | Get retailer limit |
| GET | `/limits` | Admin | List all limits |
| POST | `/limit/adjust` | Admin | Adjust limit |
| GET | `/limit/history/{id}` | Admin | Get limit history |
| POST | `/delinquency` | Admin | Record delinquency |
| GET | `/delinquency/{id}` | Admin | Get delinquency records |
| POST | `/blocks/rules` | Admin | Create block rule |
| GET | `/blocks/rules` | Admin | List block rules |
| POST | `/blocks/check` | Admin/Supplier | Check entity blocks |
| POST | `/blocks/manual` | Admin | Apply manual block |

#### Invoices (`/api/v1/invoices`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/` | Supplier | Create invoice |
| GET | `/` | Bearer | List invoices |
| GET | `/{id}` | Bearer | Get invoice |
| GET | `/{id}/transitions` | Bearer | Get valid transitions |
| POST | `/{id}/transition` | Bearer | Transition status |
| POST | `/{id}/pod` | Supplier | Upload POD |
| POST | `/{id}/payments` | Bearer | Record payment |
| GET | `/{id}/payments` | Bearer | Get payment history |
| GET | `/{id}/history` | Bearer | Get status history |
| POST | `/{id}/dispute` | Bearer | Raise dispute |
| POST | `/{id}/resolve-dispute` | Admin | Resolve dispute |
| POST | `/{id}/cancel` | Bearer | Cancel invoice |
| POST | `/{id}/mark-paid` | Admin | Mark as paid |
| POST | `/{id}/mark-defaulted` | Admin | Mark as defaulted |
| GET | `/summary/supplier` | Supplier | Get supplier summary |
| GET | `/summary/retailer` | Retailer | Get retailer summary |
| POST | `/admin/check-overdue` | Admin | Check overdue invoices |
| GET | `/admin/overdue` | Admin | List overdue invoices |

#### Guarantee Engine (`/api/v1/guarantee`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/reserve` | Supplier/Admin | Reserve exposure |
| POST | `/release/{invoice_id}` | Admin | Release exposure |
| POST | `/activate` | Admin | Activate guarantee |
| POST | `/payout/{id}/initiate` | Admin | Initiate payout |
| POST | `/payout/{id}/complete` | Admin | Complete payout |
| GET | `/exposures/{retailer_id}` | Admin/Supplier | Get exposures |
| GET | `/exposures/{id}/summary` | Admin/Supplier | Get exposure summary |
| GET | `/events` | Admin/Fintech | List guarantee events |
| POST | `/settlements` | Admin | Create settlement |
| GET | `/settlements/{id}` | Admin/Fintech | Get settlement |
| POST | `/settlements/{id}/initiate` | Admin | Initiate settlement |
| POST | `/settlements/{id}/complete` | Admin | Complete settlement |
| POST | `/recoveries` | Admin | Record recovery |
| POST | `/fees/configure` | Admin | Configure fees |
| POST | `/fees/calculate` | Admin/Supplier | Calculate fees |

#### Fintech Connector (`/api/v1/loans`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/request` | Admin | Create loan request |
| POST | `/request/enhanced` | Admin | Create with risk metadata |
| GET | `/{id}/risk-metadata` | Fintech/Admin | Get risk metadata |
| POST | `/{id}/approve` | Fintech | Approve loan |
| POST | `/{id}/decline` | Fintech | Decline loan |
| POST | `/{id}/disburse` | Fintech/Admin | Disburse loan |
| POST | `/repayment` | Fintech/Admin | Record EMI payment |
| GET | `/` | Fintech/Admin | List loans |
| GET | `/summary` | Fintech/Admin | Get loan summary |
| GET | `/{id}` | Fintech/Admin | Get loan details |
| GET | `/{id}/repayments` | Fintech/Admin | Get repayment schedule |
| POST | `/{id}/restructure` | Admin/Fintech | Restructure loan |
| POST | `/{id}/prepayment` | Admin/Fintech | Process prepayment |
| POST | `/{id}/foreclosure-quote` | Any | Get foreclosure quote |
| POST | `/{id}/foreclose` | Admin | Process foreclosure |

#### Partner Configuration (`/api/v1/partner-configs`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/` | Admin | Create partner config |
| GET | `/` | Admin | List partners |
| GET | `/{id}` | Admin | Get partner |
| PUT | `/{id}` | Admin | Update partner |
| PUT | `/{id}/credentials` | Admin | Update credentials |
| POST | `/{id}/activate` | Admin | Activate partner |
| POST | `/{id}/suspend` | Admin | Suspend partner |
| POST | `/{id}/set-primary` | Admin | Set as primary |

#### Webhooks (`/api/v1/webhooks/fintech`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/{tenant_id}/{partner_id}/loan-approved` | HMAC | Loan approved callback |
| POST | `/{tenant_id}/{partner_id}/loan-declined` | HMAC | Loan declined callback |
| POST | `/{tenant_id}/{partner_id}/loan-disbursed` | HMAC | Loan disbursed callback |
| POST | `/{tenant_id}/{partner_id}/emi-paid` | HMAC | EMI paid callback |
| POST | `/{tenant_id}/{partner_id}/loan-closed` | HMAC | Loan closed callback |

#### Payments (`/api/v1/payments`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/invoice` | Retailer | Pay invoice |
| POST | `/supplier-payout` | Admin | Process supplier payout |
| POST | `/callback` | None | Payment gateway webhook |
| GET | `/` | Admin | List payments |
| GET | `/summary` | Admin | Get payment summary |
| GET | `/{id}` | Admin | Get payment details |

#### Ledger (`/api/v1/ledger`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/entries` | Admin | Query ledger entries |
| GET | `/entries/{id}` | Admin | Get entry |
| GET | `/history/{type}/{id}` | Admin | Get entity history |
| GET | `/summary` | Admin | Get ledger summary |
| POST | `/export/csv` | Admin | Export to CSV |
| POST | `/export/json` | Admin | Export to JSON |
| POST | `/export/gstr1` | Admin | Export GSTR-1 format |
| POST | `/accounts` | Admin | Create account |
| GET | `/accounts` | Admin | List accounts |
| POST | `/journals` | Admin | Create journal |
| GET | `/journals` | Admin | List journals |
| POST | `/journals/{id}/post` | Admin | Post journal |
| GET | `/aging/report/{type}` | Admin | Get aging report |
| POST | `/sequences` | Supplier/Admin | Create invoice sequence |
| GET | `/sequences/{supplier_id}` | Bearer | Get sequence |

#### Notifications (`/api/v1/notifications`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/send` | Admin | Send notifications |
| GET | `/me` | Bearer | Get my notifications |
| GET | `/me/unread-count` | Bearer | Get unread count |
| POST | `/{id}/read` | Bearer | Mark as read |

#### Admin (`/api/v1/admin`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/kpis` | Admin | Get platform KPIs |
| GET | `/dashboard` | Admin | Get dashboard stats |
| GET | `/audits` | Admin | Get audit logs |
| POST | `/credit-override` | Admin | Manual credit override |
| GET | `/reconciliation` | Admin | Get reconciliation data |
| GET | `/users` | Admin | List users |
| GET | `/retailers` | Admin | List retailers |
| GET | `/suppliers` | Admin | List suppliers |
| POST | `/users/{id}/activate` | Admin | Activate user |
| POST | `/users/{id}/deactivate` | Admin | Deactivate user |

#### Health & Scheduler

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/health` | None | Basic health check |
| GET | `/health/detailed` | None | Detailed health with DB status |
| POST | `/api/v1/scheduler/run-overdue-check` | None | Trigger overdue check |
| POST | `/api/v1/scheduler/run-emi-check` | None | Trigger EMI check |
| POST | `/api/v1/scheduler/cleanup-tokens` | None | Cleanup expired tokens |

---

## 4. Database Schema

### 4.1 Database Type

- **Type:** PostgreSQL (Neon-backed)
- **ORM:** SQLAlchemy 2.0
- **Multi-tenancy:** Row-level isolation via `tenant_id`

### 4.2 Entity Relationship Overview

```
                          ┌──────────────┐
                          │    Tenant    │
                          └──────┬───────┘
                                 │
           ┌─────────────────────┼─────────────────────┐
           │                     │                     │
           ▼                     ▼                     ▼
    ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
    │     User     │     │   Retailer   │     │   Supplier   │
    └──────────────┘     └──────────────┘     └──────────────┘
           │                     │                     │
           │              ┌──────┴──────┐              │
           │              ▼             │              │
           │      ┌──────────────┐      │              │
           │      │ CreditLimit  │      │              │
           │      └──────────────┘      │              │
           │                            │              │
           │                    ┌───────┴───────┐      │
           │                    ▼               ▼      │
           │            ┌──────────────┐ ┌────────────┴┐
           │            │   Invoice    │ │   Invoice   │
           │            │ (retailer)   │ │ (supplier)  │
           │            └──────────────┘ └─────────────┘
           │                    │
           │              ┌─────┴─────┐
           │              ▼           ▼
           │      ┌──────────────┐  ┌──────────────┐
           │      │   Exposure   │  │InvoicePayment│
           │      └──────────────┘  └──────────────┘
           │              │
           │              ▼
           │      ┌──────────────┐
           │      │GuaranteeEvent│
           │      └──────────────┘
           │              │
           │              ▼
           │      ┌──────────────┐
           │      │ LoanRequest  │
           │      └──────────────┘
           │              │
           │              ▼
           │      ┌──────────────┐
           └─────▶│LoanRepayment │
                  └──────────────┘
```

### 4.3 Tables Reference

#### Core Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `tenants` | Multi-tenant organizations | id, name, code, settings |
| `users` | User accounts | id, tenant_id, email, role, password_hash |
| `invitations` | Invite tokens | id, email, role, token, status |
| `otp_tokens` | OTP verification | id, identifier, otp_hash, purpose |
| `audit_logs` | Action audit trail | id, user_id, action, entity_type, entity_id |
| `refresh_tokens` | Session tokens | id, user_id, token_hash, is_revoked |
| `token_blacklist` | Invalidated tokens | id, token_jti, user_id, expires_at |
| `login_attempts` | Brute force tracking | id, identifier, ip_address, success |

#### KYC Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `retailers` | Retailer profiles | id, user_id, business_name, pan, gst, kyc_status |
| `suppliers` | Supplier profiles | id, user_id, business_name, gst |
| `fintech_partners` | NBFC profiles | id, user_id, company_name |

#### Credit Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `credit_limits` | Credit limits | id, retailer_id, limit_total, limit_available, utilization_percentage |
| `credit_score_history` | Score history | id, retailer_id, score, factors |
| `credit_limit_history` | Limit changes | id, retailer_id, old_limit, new_limit, reason |
| `delinquency_records` | Overdue tracking | id, retailer_id, severity, amount |
| `block_rules` | Block rule engine | id, condition_type, operator, value, block_type |
| `block_records` | Active blocks | id, entity_type, entity_id, rule_id |
| `block_overrides` | Admin overrides | id, block_id, overridden_by |
| `block_check_logs` | Rule evaluation audit | id, entity_type, entity_id, result |

#### Invoice Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `invoices` | Invoices | id, invoice_number, supplier_id, retailer_id, amount, status |
| `invoice_payments` | Partial payments | id, invoice_id, amount, payment_method |
| `invoice_status_history` | Status transitions | id, invoice_id, old_status, new_status |

#### Guarantee Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `exposures` | Guaranteed exposures | id, invoice_id, retailer_id, amount, status |
| `guarantee_events` | Activation events | id, exposure_id, invoice_id, status, payout_status |
| `payout_settlements` | Settlement records | id, guarantee_event_id, amount, fees |
| `settlement_fee_configs` | Fee configurations | id, tenant_id, platform_fee_pct, processing_fee_pct |
| `recovery_records` | Post-default recovery | id, guarantee_event_id, amount |
| `payout_reversals` | Reversal records | id, settlement_id, reason |
| `retailer_blocks` | Retailer blocks | id, retailer_id, reason |
| `supplier_blocks` | Supplier blocks | id, supplier_id, reason |

#### Fintech Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `loan_requests` | Loan conversions | id, guarantee_event_id, retailer_id, amount, status |
| `loan_repayments` | EMI payments | id, loan_request_id, emi_number, amount |
| `fintech_partner_configs` | Partner API config | id, tenant_id, partner_name, api_base_url |
| `partner_rate_limits` | Rate limiting | id, partner_id, requests_per_minute |
| `partner_api_logs` | API call logs | id, partner_id, endpoint, status_code |
| `co_lenders` | Co-lending partners | id, name, share_percentage |
| `co_lender_loan_splits` | Loan splits | id, loan_request_id, co_lender_id, amount |
| `co_lender_repayment_distributions` | EMI distributions | id, split_id, amount |
| `loan_restructurings` | Loan modifications | id, loan_request_id, type, status |
| `loan_prepayments` | Early payments | id, loan_request_id, amount |
| `loan_foreclosures` | Loan closures | id, loan_request_id, settlement_amount |
| `overdue_escalations` | Escalation tracking | id, loan_request_id, level, status |
| `fintech_webhook_logs` | Webhook audit | id, event_type, payload, success |

#### Ledger Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `ledger_entries` | Immutable audit log | id, event_type, entity_type, entity_id, data |
| `accounts` | Chart of accounts | id, code, name, type |
| `journals` | Journal headers | id, reference, status |
| `journal_entries` | Double-entry lines | id, journal_id, account_id, debit, credit |
| `party_balances` | Balance with aging | id, party_type, party_id, balance, aging_buckets |
| `tax_components` | Tax records | id, invoice_id, tax_type, amount |
| `invoice_number_sequences` | Auto-numbering | id, supplier_id, prefix, current_number |
| `sync_queue` | External sync queue | id, entity_type, entity_id, status |

#### Other Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `payments` | Payment transactions | id, type, amount, status |
| `notifications` | User notifications | id, user_id, type, message, is_read |

---

## 5. Frontend Architecture

### 5.1 Technology Stack

| Technology | Purpose |
|------------|---------|
| React 19 | UI Framework |
| Vite | Build tool & dev server |
| TailwindCSS v4 | Styling |
| Axios | HTTP client |
| React Router | Client-side routing |
| Lucide Icons | Icon library |

### 5.2 Folder Structure

```
frontend/
├── src/
│   ├── api/
│   │   └── client.js        # Axios instance & API methods
│   ├── components/
│   │   ├── Button.jsx       # Reusable button
│   │   ├── Card.jsx         # Card components
│   │   ├── Input.jsx        # Form inputs
│   │   ├── Modal.jsx        # Modal dialogs
│   │   ├── StatusBadge.jsx  # Status indicators
│   │   └── ...
│   ├── contexts/
│   │   └── AuthContext.jsx  # Authentication state
│   ├── pages/
│   │   ├── auth/
│   │   │   ├── Login.jsx
│   │   │   └── Register.jsx
│   │   ├── retailer/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── KYC.jsx
│   │   │   ├── Credit.jsx
│   │   │   ├── Invoices.jsx
│   │   │   └── Payments.jsx
│   │   ├── supplier/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Invoices.jsx
│   │   │   ├── Guarantees.jsx
│   │   │   └── Retailers.jsx
│   │   ├── fintech/
│   │   │   ├── Dashboard.jsx
│   │   │   ├── Loans.jsx
│   │   │   └── Guarantees.jsx
│   │   └── admin/
│   │       ├── Dashboard.jsx
│   │       ├── KYC.jsx
│   │       ├── Users.jsx
│   │       ├── Credit.jsx
│   │       └── Reports.jsx
│   ├── utils/
│   │   └── errorUtils.js    # Error handling utilities
│   ├── App.jsx              # Main app with routing
│   ├── main.jsx             # Entry point
│   └── index.css            # Global styles
├── public/
├── package.json
├── vite.config.js
└── tailwind.config.js
```

### 5.3 State Management

**Authentication State (AuthContext):**
```javascript
{
  user: {
    id: number,
    email: string,
    role: 'retailer' | 'supplier' | 'fintech' | 'admin',
    tenant_id: number | null
  },
  token: string,
  isAuthenticated: boolean,
  loading: boolean
}
```

**Local Storage:**
- `auth_token` - JWT access token
- `user` - User object (JSON)

### 5.4 API Communication

**API Client (`src/api/client.js`):**
```javascript
// Base configuration
const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' }
});

// Request interceptor - adds auth token
api.interceptors.request.use(config => {
  const token = localStorage.getItem('auth_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Response interceptor - handles 401
api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      localStorage.removeItem('auth_token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);
```

### 5.5 Design System

**Color Palette (Coral-Orange Gradient):**
- Primary: `#FF6B35` (Coral Orange)
- Secondary: `#FF8C42`
- Accent: `#FFD166`
- Success: `#10B981`
- Warning: `#F59E0B`
- Error: `#EF4444`

---

## 6. Deployment

### 6.1 Environment Configuration

**Environment Variables:**

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string |
| `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` | Individual DB params |
| `SESSION_SECRET` | JWT signing secret |

### 6.2 Workflow Configuration

**Development Workflow:**
```yaml
name: Dhandhasuru API Server
command: python -m uvicorn main:app --host 0.0.0.0 --port 5000 --reload
output_type: webview
wait_for_port: 5000
```

### 6.3 Build Process

**Frontend Build:**
```bash
cd frontend && npm run build
```

Output goes to `frontend/dist/` and is served by FastAPI.

### 6.4 Database Migrations

Tables are auto-created via SQLAlchemy:
```python
Base.metadata.create_all(bind=engine)
```

### 6.5 Health Checks

- **Basic:** `GET /health` - Returns version and status
- **Detailed:** `GET /health/detailed` - Includes DB connectivity test

---

## 7. Integrations

### 7.1 Event Bus (In-Memory)

**Published Events:**

| Event | Publisher | Subscribers |
|-------|-----------|-------------|
| `user.created` | Auth Service | - |
| `kyc.submitted` | KYC Service | Credit Scoring |
| `kyc.completed` | KYC Service | - |
| `credit.scored` | Credit Scoring | - |
| `credit.approved` | Credit Scoring | - |
| `credit.limit_changed` | Credit Scoring | - |
| `invoice.created` | Invoice Service | Ledger |
| `exposure.reserved` | Guarantee Engine | Ledger |
| `exposure.released` | Guarantee Engine | Ledger |
| `guarantee.activated` | Guarantee Engine | Ledger, Fintech |
| `payout.initiated` | Guarantee Engine | Ledger |
| `payout.completed` | Guarantee Engine | Ledger |
| `loan.requested` | Fintech Connector | Ledger |
| `loan.approved` | Fintech Connector | Ledger |
| `loan.declined` | Fintech Connector | Ledger |
| `payment.received` | Payments Service | Ledger |
| `entity.blocked` | Credit Scoring | - |
| `entity.unblocked` | Credit Scoring | - |

### 7.2 Fintech Partner Webhooks

**Inbound Webhooks (from NBFC partners):**

| Endpoint | Purpose | Security |
|----------|---------|----------|
| `/webhooks/fintech/{tenant}/{partner}/loan-approved` | Loan approved | HMAC-SHA256 |
| `/webhooks/fintech/{tenant}/{partner}/loan-declined` | Loan declined | HMAC-SHA256 |
| `/webhooks/fintech/{tenant}/{partner}/loan-disbursed` | Loan disbursed | HMAC-SHA256 |
| `/webhooks/fintech/{tenant}/{partner}/emi-paid` | EMI payment | HMAC-SHA256 |
| `/webhooks/fintech/{tenant}/{partner}/loan-closed` | Loan closed | HMAC-SHA256 |

**Webhook Signature Validation:**
```python
# X-Webhook-Signature header contains HMAC-SHA256 of request body
expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
if not hmac.compare_digest(signature, expected):
    raise InvalidSignature()
```

### 7.3 Payment Gateway (Mock)

Currently uses mock implementation. Ready for integration with:
- Razorpay
- PayU
- Cashfree
- UPI

**Callback Endpoint:** `POST /api/v1/payments/callback`

---

## 8. Security

### 8.1 Authentication Methods

**JWT Authentication:**
- Algorithm: HS256
- Access Token Expiry: 1 hour
- Refresh Token Expiry: 7 days
- Token contains: `user_id`, `email`, `role`, `tenant_id`, `jti`

### 8.2 Brute Force Protection

- **Threshold:** 5 failed attempts
- **Lockout Duration:** 15 minutes
- **Tracking:** By email identifier
- **Response:** HTTP 429 with `Retry-After` header

### 8.3 Token Blacklisting

- Logout invalidates current token
- Logout-all revokes all refresh tokens
- Blacklist checked on every authenticated request
- Expired blacklist entries auto-cleaned

### 8.4 Role-Based Access Control (RBAC)

| Role | Permissions |
|------|-------------|
| `retailer` | View own profile, invoices, credit, make payments |
| `supplier` | Manage invoices, view retailers, reserve exposure |
| `fintech` | Manage loans, view guarantees, process EMIs |
| `admin` | Full platform access, user management, overrides |

### 8.5 Data Protection

- Passwords hashed with PBKDF2-SHA256
- Sensitive fields (PAN, bank account) stored encrypted
- All API responses exclude password hashes
- Multi-tenant data isolation via `tenant_id` filtering

### 8.6 Webhook Security

- HMAC-SHA256 signature validation
- Partner-specific secrets
- Webhook logging for audit
- Replay protection via timestamps

---

## 9. Known Issues & Pending Work

### 9.1 Incomplete Modules

| Module | Status | Notes |
|--------|--------|-------|
| **Payments/Reconciliation** | Pending | Adapter pattern for UPI, bank transfer; reconciliation engine |
| **Collections/Notifications** | Pending | Scheduled reminders, automated escalation |
| **Inventory/POS** | Pending | Product catalog, stock management |
| **Background Scheduler** | Partial | Manual trigger endpoints exist; needs automated cron |

### 9.2 Missing Retailer Features

| Feature | Priority | Status |
|---------|----------|--------|
| Update Bank Details (separate endpoint) | High | Not implemented |
| View KYC History | Medium | Not implemented |
| View Credit History | Medium | Admin-only, needs retailer access |
| View Loan EMI Schedule | High | Fintech-only, needs retailer access |
| View Audit Trail | Low | Admin-only, needs retailer access |

### 9.3 Known Bugs

| Issue | Severity | Notes |
|-------|----------|-------|
| LSP type hints warnings | Low | Optional type annotations in security.py |
| Timezone handling | Fixed | LoginAttempt timezone mismatch resolved |

### 9.4 Improvements Needed

1. **Rate Limiting** - Add API rate limiting per user/IP
2. **Request Validation** - Add Pydantic field validators
3. **Caching** - Add Redis caching for frequent queries
4. **Async DB** - Consider async SQLAlchemy for better performance
5. **Testing** - Add unit and integration tests
6. **Monitoring** - Add Prometheus metrics, structured logging
7. **Documentation** - API examples for each endpoint

---

## Appendix A: Demo Accounts

| Role | Email | Password |
|------|-------|----------|
| Retailer | retailer@demo.com | demo123 |
| Supplier | supplier@demo.com | demo123 |
| Fintech | fintech@demo.com | demo123 |
| Admin | admin@demo.com | demo123 |

---

## Appendix B: Microservice Extraction Guide

To extract a service into an independent microservice:

1. **Create new FastAPI app** with the service's router
2. **Replace `get_db`** with direct database connection
3. **Replace event_bus** with Kafka producer/consumer
4. **Add service discovery** (Consul/Kubernetes)
5. **Add API gateway** (Kong/Traefik)
6. **Update environment variables** for service-specific config

---

**Document Maintainer:** Development Team  
**Last Review Date:** November 30, 2025
