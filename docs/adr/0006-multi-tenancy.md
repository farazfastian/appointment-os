# ADR-0006 Multi-tenant from day one: shared database, business_id on every row

Status: Accepted (2026-12-08)

## Context

The system must host several businesses, possibly in different verticals, on one installation. Adding tenancy later means touching every table, query and test, and the first cross-tenant leak would be a serious incident. The options are a database per tenant, a schema per tenant (not available in SQLite), or a shared database with a tenant column.

## Decision

Shared database, with `Business` as the tenant. Every other table inherits the `TenantScoped` mixin (`app/shared/tenancy.py`) with a non-null, indexed `business_id`. Isolation is enforced in one place, not by hand in each repository:

1. **Request.** `get_tenant()` resolves the `X-Tenant` header (a business slug) to an active business: missing header gives 400, unknown or inactive gives 404.
2. **Session.** The tenant is attached to the database session. A `do_orm_execute` hook adds the tenant filter to every ORM select, update and delete on tenant-scoped models. A `before_flush` hook stamps `business_id` on inserts and rejects rows from another tenant (`CrossTenantWrite`). Touching tenant data on a session with no tenant raises `MissingTenant`.
3. **Database.** Foreign keys between tenant-owned tables are composite with `business_id`, so the database itself refuses cross-tenant links.

Asking for another tenant's record by id returns 404, the same as a missing record.

Until Phase 6, the tenant is chosen with a Business selector in the UI and a `?business=<slug>` link for the public form. This is a stand-in: Phase 6 takes the tenant from the signed-in user's membership and rejects a header that doesn't match.

The same rule extends to every later phase:

- **Audit:** every AuditEvent (and later AIInteraction) has `business_id`; audit views are scoped like any other query.
- **LLM (Phase 1):** prompts are built only from tenant-scoped service calls; no prompt, response or cache entry is shared across tenants.
- **RAG (Phase 3):** KnowledgeDocument and KnowledgeChunk carry `business_id`, and every vector search filters on it; the eval set includes a case where the answer exists only in another tenant's documents and must not be found.
- **Agents (Phase 4):** tools receive the tenant from the request context, never as an argument the model can choose.

## Consequences

One database and one deployment for all tenants, with cheap onboarding (a new Business row and its catalogue). Isolation rests on the session hooks and composite foreign keys, so both have dedicated tests in `tests/test_tenancy.py`, and a test fails if a new model forgets the mixin. Raw SQL bypasses the session hooks, so it is not allowed outside migrations and tests. A tenant that later needs physical separation would need a migration to its own database; acceptable for now. The selector stand-in means anyone running the UI can view any tenant until Phase 6; acceptable with synthetic data only.
