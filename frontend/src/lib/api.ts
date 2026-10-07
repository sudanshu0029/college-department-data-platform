import { ApiErrorResponse } from '@/types';

export class ApiClientError extends Error {
  public status: number;
  public details?: any;

  constructor(status: number, message: string, details?: any) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.details = details;
  }
}

type UnauthorizedHandler = () => void;

class ApiClient {
  private baseUrl: string;
  private token: string | null = null;
  private unauthorizedHandlers: Set<UnauthorizedHandler> = new Set();

  constructor() {
    this.baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://127.0.0.1:8000';
    if (typeof window !== 'undefined') {
      this.token = localStorage.getItem('cddp_access_token');
    }
  }

  public setBaseUrl(url: string) {
    this.baseUrl = url;
  }

  public getBaseUrl(): string {
    return this.baseUrl;
  }

  public setToken(token: string | null) {
    this.token = token;
    if (typeof window !== 'undefined') {
      if (token) {
        localStorage.setItem('cddp_access_token', token);
      } else {
        localStorage.removeItem('cddp_access_token');
      }
    }
  }

  public getToken(): string | null {
    if (typeof window !== 'undefined' && !this.token) {
      this.token = localStorage.getItem('cddp_access_token');
    }
    return this.token;
  }

  public onUnauthorized(handler: UnauthorizedHandler): () => void {
    this.unauthorizedHandlers.add(handler);
    return () => {
      this.unauthorizedHandlers.delete(handler);
    };
  }

  private notifyUnauthorized() {
    this.setToken(null);
    this.unauthorizedHandlers.forEach((handler) => {
      try {
        handler();
      } catch (err) {
        // Silently catch handler errors
      }
    });
  }

  public async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${this.baseUrl.replace(/\/+$/, '')}/${endpoint.replace(/^\/+/, '')}`;
    const headers: Record<string, string> = {
      'Accept': 'application/json',
      ...(options.headers as Record<string, string>),
    };

    const token = this.getToken();
    if (token && !headers['Authorization']) {
      headers['Authorization'] = `Bearer ${token}`;
    }

    if (
      options.body &&
      !(options.body instanceof FormData) &&
      !headers['Content-Type']
    ) {
      headers['Content-Type'] = 'application/json';
    }

    let response: Response;
    try {
      response = await fetch(url, {
        ...options,
        headers,
      });
    } catch (networkError: any) {
      throw new ApiClientError(
        0,
        `Network connection failed. Unable to connect to backend service: ${networkError?.message || 'Check server status.'}`
      );
    }

    if (response.status === 401) {
      this.notifyUnauthorized();
      let errorMsg = 'Session expired or invalid credentials. Please log in again.';
      try {
        const body: ApiErrorResponse = await response.json();
        if (typeof body.detail === 'string') {
          errorMsg = body.detail;
        }
      } catch {
        // Ignore json parse error
      }
      throw new ApiClientError(401, errorMsg);
    }

    if (!response.ok) {
      let errorMessage = `Request failed with status ${response.status}`;
      let errorDetails: any = null;

      try {
        const errorBody: ApiErrorResponse = await response.json();
        errorDetails = errorBody;

        if (typeof errorBody.detail === 'string') {
          errorMessage = errorBody.detail;
        } else if (Array.isArray(errorBody.detail)) {
          // Format FastAPI validation errors (422)
          errorMessage = errorBody.detail
            .map((err) => `${err.loc ? err.loc.join('.') + ': ' : ''}${err.msg || 'Invalid value'}`)
            .join('; ');
        } else if (errorBody.message) {
          errorMessage = errorBody.message;
        }
      } catch {
        if (response.status === 403) {
          errorMessage = 'You do not have permission to access this resource.';
        } else if (response.status === 404) {
          errorMessage = 'The requested resource was not found.';
        } else if (response.status >= 500) {
          errorMessage = 'An internal server error occurred. Please try again later.';
        }
      }

      if (response.status === 403 && !errorMessage.includes('permission')) {
        errorMessage = errorMessage || 'You do not have permission to access this resource.';
      }

      throw new ApiClientError(response.status, errorMessage, errorDetails);
    }

    if (response.status === 204) {
      return {} as T;
    }

    try {
      return await response.json();
    } catch {
      return {} as T;
    }
  }

  public get<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'GET' });
  }

  public post<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: body !== undefined ? (body instanceof FormData ? body : JSON.stringify(body)) : undefined,
    });
  }

  public put<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PUT',
      body: body !== undefined ? (body instanceof FormData ? body : JSON.stringify(body)) : undefined,
    });
  }

  public patch<T>(endpoint: string, body?: any, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PATCH',
      body: body !== undefined ? (body instanceof FormData ? body : JSON.stringify(body)) : undefined,
    });
  }

  public delete<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'DELETE' });
  }
}

export const api = new ApiClient();
