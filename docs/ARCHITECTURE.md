# Auth101 architecture

Auth101 is organized in **layers** so that domain logic stays independent of storage and framework details. Dependencies point **inward**: outer layers depend on inner layers, not the other way around.

## Layers and dependency rules

| Layer | Package | Role | Allowed to depend on |
|-------|---------|------|----------------------|
| **Domain** | `auth101.domain` | Shared entities: `User`, `Account`, `Session`, `Verification`. No I/O, no framework. | Nothing (innermost). |
| **Core** | `auth101.core` | Shared types (error codes), response helpers (`error_response`, `user_to_dict`). | Domain only. |
| **Security** | `auth101.security` | JWT create/verify, password hashing. Pure functions. | Nothing internal. |
| **Ports** | `auth101.providers.storage` | Abstract store interfaces (`UserStore`, `SessionStore`, etc.) in terms of domain types. | Domain only. |
| **Application / features** | `auth101.features.*` | Use cases: email/password service, session service, token issuer. | Domain, core, security, ports. **No feature → feature.** |
| **Adapters** | `auth101.adapters` | Implement ports (SQLAlchemy, Django ORM). Map DB ↔ domain entities. | Domain, ports, adapter base. |
| **Facade** | `auth101.auth101` | Single entry point: builds stores and services, exposes `sign_up`, `sign_in`, etc. | All of the above. |
| **Integrations** | `auth101.integrations` | Framework-specific HTTP and “current user” (FastAPI, Flask, Django). | Facade only. |

## Dependency flow (simplified)

```
integrations → auth101 (facade) → features, adapters, ports
features     → domain, core, security, ports
adapters     → domain, ports
ports        → domain
core         → domain
security     → (none)
domain       → (none)
```

## Backward compatibility

- `auth101.features.email_password.models.User` and similar are **re-exports** from `auth101.domain`, so existing imports like `from auth101.features.email_password.models import User` continue to work.
- New code can import entities from `auth101.domain` directly.

## Adding new features

- Put new **entities** in `auth101.domain` if they are shared.
- Put new **use cases** in `auth101.features.<feature_name>` and depend only on domain, core, security, and ports—not on other features.
- Implement new **storage** by adding a port in `providers.storage.base` (in terms of domain types) and an adapter in `adapters`.
