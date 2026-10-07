import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import LoginPage from '@/app/login/page';
import { AuthProvider } from '@/context/AuthContext';
import { api, ApiClientError } from '@/lib/api';

const mockPush = vi.fn();
const mockReplace = vi.fn();

vi.mock('next/navigation', () => ({
  useRouter: () => ({
    push: mockPush,
    replace: mockReplace,
  }),
}));

describe('Login Page', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
  });

  it('renders login form elements with accessible labels', () => {
    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    );

    expect(screen.getByRole('heading', { name: /cddp portal/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/institutional email/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/enter your password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in to dashboard/i })).toBeInTheDocument();
  });

  it('validates empty email and password submission', async () => {
    const user = userEvent.setup();
    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    );

    const submitBtn = screen.getByRole('button', { name: /sign in to dashboard/i });
    await user.click(submitBtn);

    expect(await screen.findByText(/please enter your institutional email address/i)).toBeInTheDocument();
  });

  it('validates invalid email format', async () => {
    const user = userEvent.setup();
    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    );

    const emailInput = screen.getByLabelText(/institutional email/i);
    await user.type(emailInput, 'notanemail');

    const submitBtn = screen.getByRole('button', { name: /sign in to dashboard/i });
    await user.click(submitBtn);

    expect(await screen.findByText(/please enter a valid email format/i)).toBeInTheDocument();
  });

  it('validates missing password when email is provided', async () => {
    const user = userEvent.setup();
    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    );

    const emailInput = screen.getByLabelText(/institutional email/i);
    await user.type(emailInput, 'user@cddp.edu');

    const submitBtn = screen.getByRole('button', { name: /sign in to dashboard/i });
    await user.click(submitBtn);

    expect(await screen.findByText(/please enter your account password/i)).toBeInTheDocument();
  });

  it('handles successful login and redirects to /dashboard', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'post').mockResolvedValueOnce({
      access_token: 'fake-jwt-token',
      token_type: 'bearer',
    });
    vi.spyOn(api, 'get').mockResolvedValueOnce({
      id: 'user-uuid-123',
      email: 'dev.admin@cddp.edu',
      role: 'ADMIN',
      is_active: true,
      created_at: '2026-10-07T00:00:00Z',
    });

    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    );

    await user.type(screen.getByLabelText(/institutional email/i), 'dev.admin@cddp.edu');
    await user.type(screen.getByPlaceholderText(/enter your password/i), 'DevSecret123!');
    await user.click(screen.getByRole('button', { name: /sign in to dashboard/i }));

    await waitFor(() => {
      expect(mockReplace).toHaveBeenCalledWith('/dashboard');
    });
  });

  it('handles failed login and displays error banner', async () => {
    const user = userEvent.setup();
    vi.spyOn(api, 'post').mockRejectedValueOnce(
      new ApiClientError(401, 'Invalid email or password')
    );

    render(
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    );

    await user.type(screen.getByLabelText(/institutional email/i), 'dev.admin@cddp.edu');
    await user.type(screen.getByPlaceholderText(/enter your password/i), 'WrongPassword!');
    await user.click(screen.getByRole('button', { name: /sign in to dashboard/i }));

    expect(await screen.findByText(/invalid email or password/i)).toBeInTheDocument();
    expect(mockReplace).not.toHaveBeenCalledWith('/dashboard');
  });
});
