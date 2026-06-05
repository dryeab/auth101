import type {
  Auth101ClientOptions,
  AuthResult,
  BackendError,
  SessionResponse,
  SignInInput,
  SignInResponse,
  SignInSocialOptions,
  SignInSocialResponse,
  SignOutResponse,
  SignUpInput,
  SignUpResponse,
} from "./types"

export class Auth101Client {
  private readonly _baseURL: string
  private readonly _fetchOptions: RequestInit

  constructor(options: Auth101ClientOptions) {
    if (!options.baseURL) {
      throw new Error("[auth101] baseURL is required")
    }

    this._baseURL = options.baseURL.replace(/\/$/, "")
    this._fetchOptions = options.fetchOptions ?? {}
  }

  // ── Auth methods ────────────────────────────────────────────────────────────

  /**
   * Register a new user with email and password.
   * On success the server sets session cookies; response body has `user`.
   */
  async signUp(input: SignUpInput): Promise<AuthResult<SignUpResponse>> {
    const result = await this._post<SignUpResponse>("/sign-up/email", input)
    // Server sets HttpOnly cookies; no client-side token storage
    return result
  }

  /**
   * Sign in with email and password.
   * On success the server sets session cookies; response body has `user`.
   */
  async signIn(input: SignInInput): Promise<AuthResult<SignInResponse>> {
    const result = await this._post<SignInResponse>("/sign-in/email", input)
    // Server sets HttpOnly cookies; no client-side token storage
    return result
  }

  /**
   * Sign out: POST /sign-out clears session cookies on the server.
   * The browser sends the cookie automatically; the server clears it.
   */
  async signOut(): Promise<AuthResult<SignOutResponse>> {
    const result = await this._post<SignOutResponse>("/sign-out", undefined)
    return result.data != null ? result : { data: { success: true }, error: null }
  }

  /**
   * Fetch the currently authenticated user from the backend.
   * Session is sent via HttpOnly cookie (credentials: include).
   */
  async getSession(): Promise<AuthResult<SessionResponse>> {
    return this._get<SessionResponse>("/me")
  }

  /**
   * Start OAuth sign-in: navigates to the backend /sign-in/social endpoint.
   * Uses top-level navigation (not fetch) so the browser handles the 302 redirect
   * natively—avoids CORS, opaque responses, and "Provisional headers" in DevTools.
   * The backend returns 302 to the OAuth provider; browser follows. After sign-in,
   * the server sets cookies and redirects to frontendCallback.
   */
  async signInSocial(
    options: SignInSocialOptions
  ): Promise<AuthResult<SignInSocialResponse>> {
    const provider = options.provider
    const frontendCallback = options.frontendCallback ?? options.redirectURI ?? ""
    const params = new URLSearchParams()
    params.set("provider", provider)
    if (frontendCallback) params.set("frontend_callback", frontendCallback)

    const url = `${this._baseURL}/sign-in/social?${params.toString()}`

    if (typeof window !== "undefined") {
      window.location.assign(url)
    }

    return {
      data: { url, frontend_callback: frontendCallback || undefined },
      error: null,
    }
  }

  // ── Internal HTTP helpers ───────────────────────────────────────────────────

  private async _post<T>(
    path: string,
    body: object | undefined,
  ): Promise<AuthResult<T>> {
    return this._request<T>("POST", path, body)
  }

  private async _get<T>(path: string): Promise<AuthResult<T>> {
    return this._request<T>("GET", path, undefined)
  }

  private async _request<T>(
    method: string,
    path: string,
    body: object | undefined,
  ): Promise<AuthResult<T>> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(this._fetchOptions.headers as Record<string, string> | undefined),
    }

    const init: RequestInit = {
      ...this._fetchOptions,
      method,
      headers,
      credentials: "include",
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    }

    let response: Response

    try {
      response = await fetch(`${this._baseURL}${path}`, init)
    } catch (cause) {
      return {
        data: null,
        error: {
          message: "Network error — could not reach the server",
          code: "NETWORK_ERROR",
        },
      }
    }

    let json: unknown

    try {
      json = await response.json()
    } catch {
      return {
        data: null,
        error: {
          message: `Unexpected response from server (status ${response.status})`,
          code: "PARSE_ERROR",
        },
      }
    }

    if (!response.ok || isBackendError(json)) {
      const err = isBackendError(json)
        ? (json as { error: BackendError }).error
        : isPythonError(json)
          ? (json as { code: string; message: string })
          : { message: `Request failed with status ${response.status}`, code: "HTTP_ERROR" }

      return { data: null, error: err }
    }

    return { data: json as T, error: null }
  }
}

function isBackendError(json: unknown): boolean {
  return (
    typeof json === "object" &&
    json !== null &&
    "error" in json &&
    typeof (json as { error: unknown }).error === "object"
  )
}

/** Python backend returns { code, message } at top level on error. */
function isPythonError(json: unknown): boolean {
  return (
    typeof json === "object" &&
    json !== null &&
    "code" in json &&
    "message" in json &&
    typeof (json as { code: unknown }).code === "string" &&
    typeof (json as { message: unknown }).message === "string"
  )
}

// ── Factory ───────────────────────────────────────────────────────────────────

/**
 * Create an `Auth101Client` instance.
 *
 * @example
 * ```ts
 * const auth = createAuth101Client({ baseURL: "http://localhost:8000/auth" })
 *
 * const { data, error } = await auth.signIn({ email, password })
 * if (data) console.log(data.user)
 * ```
 */
export function createAuth101Client(options: Auth101ClientOptions): Auth101Client {
  return new Auth101Client(options)
}
