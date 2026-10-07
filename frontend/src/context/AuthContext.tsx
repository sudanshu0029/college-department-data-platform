'use client';

import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { User, TokenResponse } from '@/types';
import { api, ApiClientError } from '@/lib/api';

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
  refreshUser: () => Promise<User | null>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const router = useRouter();

  const logout = useCallback(() => {
    api.setToken(null);
    setToken(null);
    setUser(null);
    router.push('/login');
  }, [router]);

  // Fetch current user from /auth/me using token
  const refreshUser = useCallback(async (): Promise<User | null> => {
    const currentToken = api.getToken();
    if (!currentToken) {
      setUser(null);
      setToken(null);
      return null;
    }

    try {
      const userData = await api.get<User>('auth/me');
      setUser(userData);
      setToken(currentToken);
      return userData;
    } catch (error) {
      if (error instanceof ApiClientError && error.status === 401) {
        logout();
      }
      return null;
    }
  }, [logout]);

  // Initial load
  useEffect(() => {
    const initAuth = async () => {
      setIsLoading(true);
      const savedToken = api.getToken();
      if (savedToken) {
        setToken(savedToken);
        await refreshUser();
      }
      setIsLoading(false);
    };

    initAuth();

    // Register 401 interceptor
    const unsubscribe = api.onUnauthorized(() => {
      setToken(null);
      setUser(null);
      router.push('/login');
    });

    return () => {
      unsubscribe();
    };
  }, [refreshUser, router]);

  const login = async (email: string, password: string): Promise<User> => {
    setIsLoading(true);
    try {
      const tokenResponse = await api.post<TokenResponse>('auth/login', {
        email: email.trim(),
        password,
      });

      api.setToken(tokenResponse.access_token);
      setToken(tokenResponse.access_token);

      const profile = await api.get<User>('auth/me');
      setUser(profile);
      return profile;
    } finally {
      setIsLoading(false);
    }
  };

  const value: AuthContextType = {
    user,
    token,
    isLoading,
    isAuthenticated: Boolean(user && token),
    login,
    logout,
    refreshUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
