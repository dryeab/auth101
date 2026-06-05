// ── Domain models (mirrors Python backend user_to_dict) ────────────────────────

export interface User {
  id: string
  name: string
  email: string
  email_verified: boolean
  image: string
  created_at: string
  updated_at: string
}

// ── Request payloads ──────────────────────────────────────────────────────────

export interface SignUpInput {
  email: string
  password: string
  /** Optional display name. */
  name?: string
  /** Optional profile image URL. */
  image?: string
}

export interface SignInInput {
  email: string
  password: string
}

// ── Response shapes (mirrors Python backend) ──────────────────────────────────

/** Sign-up / sign-in response. With cookie-based auth, tokens are only in Set-Cookie (not in body). */
export interface AuthTokensResponse {
  user: User
  /** Optional; Python backend does not return this (session TTL is cookie-based). */
  expires_in?: number
  /** Omitted when using cookie-based auth; server sets HttpOnly cookies instead. */
  access_token?: string
  /** Omitted when using cookie-based auth; server sets HttpOnly cookies instead. */
  refresh_token?: string
}

export type SignUpResponse = AuthTokensResponse
export type SignInResponse = AuthTokensResponse

export interface SignOutResponse {
  success: boolean
}

export interface RevokeResponse {
  success: boolean
}

export interface SessionResponse {
  user: User
}

export interface BackendError {
  message: string
  code: string
}

// ── Client-facing result wrapper ──────────────────────────────────────────────

export interface AuthResult<T> {
  data: T | null
  error: BackendError | null
}

// ── Client options ────────────────────────────────────────────────────────────

export interface SignInSocialOptions {
  /** Provider id (e.g. "google", "github"). */
  provider: string
  /** URL the server will redirect to after OAuth (optional). */
  redirectURI?: string
  /** Where the app should land after tokens are applied (e.g. "/dashboard"). */
  frontendCallback?: string
}

export interface SignInSocialResponse {
  url: string
  state?: string
  frontend_callback?: string
}

export interface Auth101ClientOptions {
  /**
   * Base URL where auth101 is mounted on your backend, e.g.
   * `"http://localhost:8000/auth"` — no trailing slash.
   */
  baseURL: string

  /**
   * Default `RequestInit` options merged into every `fetch` call.
   * Useful for setting custom headers, credentials mode, etc.
   */
  fetchOptions?: RequestInit
}
