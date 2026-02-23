# Auth101 architecture

Auth101 is organized in **layers** so that domain logic stays independent of storage and framework details. Dependencies point **inward**: outer layers depend on inner layers, not the other way around.

## Layers and dependency rules

| Layer | Package | Role | Allowed to depend on |
|-------|---------|------|----------------------|
| **Domain** | `auth101.domain` | Shared entities: `User`, `Account`, `Session`, `Verification`. No I/O, no framework. | Nothing (innermost). |
| **Core** | `auth101.core` | Shared types (`ErrorCode`, error-code constants in `core.types`), response helpers (`error_response`, `user_to_dict` in `core.responses`), and base `Plugin` protocol (`core.plugin`) for future extensibility. | Domain only. |
| **Security** | `auth101.security` | JWT create/verify, password hashing. Pure functions. | Nothing internal. |
| **Ports** | `auth101.providers.storage` | Abstract store interfaces (`UserStore`, `SessionStore`, etc.) in terms of domain types. | Domain only. |
| **Application / features** | `auth101.features.*` | Use cases: email/password service, session service, token issuer. | Domain, core, security, ports. **No feature → feature.** |
| **Adapters** | `auth101.adapters` | Implement ports (SQLAlchemy, Django ORM). Map DB ↔ domain entities. | Domain, ports, adapter base. |
| **Factory** | `auth101.factory` | Config resolution and object-graph wiring: `build_auth101_wiring()`, `create_auth101()`, `Auth101Wiring`. Used by the facade and by the CLI for migrations. | Adapters, features, ports. |
| **Facade** | `auth101.auth101` | Single entry point: uses factory to build stores and services, exposes `sign_up`, `sign_in`, etc. | Factory, domain. |
| **Integrations** | `auth101.integrations` | Framework-specific HTTP and “current user” (FastAPI, Flask, Django). | Facade only. |

## Dependency flow (simplified)

```
integrations → auth101 (facade) → factory
factory      → features, adapters, ports
features     → domain, core, security, ports
adapters     → domain, ports
ports        → domain
core         → domain
security     → (none)
domain       → (none)
```

## Factory and explicit composition

- The **facade** (`Auth101`) delegates wiring to `auth101.factory.build_auth101_wiring()`. You can also use the factory directly:
  - **`build_auth101_wiring(...)`** — Resolves entity config, obtains stores from the adapter, and returns an `Auth101Wiring` dataclass (adapter, entity config, resolved tables/mappings, and wired services). Used by the CLI for migrations.
  - **`create_auth101(...)`** — Same parameters as `Auth101(...)`; builds the wiring and returns an `Auth101` instance. Use when you want to separate wiring from the facade or need `Auth101Wiring` for tests or custom tooling.

## Backward compatibility

- `auth101.features.email_password.models.User` and similar are **re-exports** from `auth101.domain`, so existing imports like `from auth101.features.email_password.models import User` continue to work.
- New code can import entities from `auth101.domain` directly.

## Adding new features

- Put new **entities** in `auth101.domain` if they are shared.
- Put new **use cases** in `auth101.features.<feature_name>` and depend only on domain, core, security, and ports—not on other features.
- Implement new **storage** by adding a port in `providers.storage.base` (in terms of domain types) and an adapter in `adapters`.
