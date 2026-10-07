'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/navigation';
import { useRouter, usePathname } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import { UserRole } from '@/types';

interface NavItem {
  label: string;
  href: string;
  icon: string;
  roles: UserRole[];
  badge?: string;
}

const NAV_ITEMS: NavItem[] = [
  {
    label: 'Overview & Analytics',
    href: '/dashboard',
    icon: '📊',
    roles: ['STUDENT', 'FACULTY', 'HOD', 'ADMIN'],
  },
  {
    label: 'My Submissions',
    href: '/dashboard/submissions',
    icon: '📝',
    roles: ['STUDENT'],
  },
  {
    label: 'Department Review Queue',
    href: '/dashboard/review',
    icon: '📋',
    roles: ['FACULTY', 'HOD'],
  },
  {
    label: 'Student Participation',
    href: '/dashboard/students',
    icon: '🎓',
    roles: ['FACULTY', 'HOD', 'ADMIN'],
  },
  {
    label: 'Academic Year Config',
    href: '/dashboard/academic-years',
    icon: '📅',
    roles: ['HOD'],
  },
  {
    label: 'Institutional Benchmarks',
    href: '/dashboard/departments',
    icon: '🏛️',
    roles: ['ADMIN'],
  },
  {
    label: 'Security & Audit Logs',
    href: '/dashboard/audit',
    icon: '🛡️',
    roles: ['HOD', 'ADMIN'],
  },
];

function DashboardLayoutContent({
  children,
}: {
  children: React.ReactNode;
}) {
  const { user, isAuthenticated, isLoading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace('/login');
    }
  }, [isAuthenticated, isLoading, router]);

  if (isLoading || !user) {
    return (
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          minHeight: '100vh',
          backgroundColor: 'var(--bg-main)',
          color: 'var(--text-secondary)',
        }}
      >
        <div style={{ textAlign: 'center' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              border: '3px solid rgba(59, 130, 246, 0.2)',
              borderTopColor: 'var(--accent-primary)',
              borderRadius: '50%',
              animation: 'spin 1s linear infinite',
              margin: '0 auto 1rem auto',
            }}
          />
          <p>Authenticating session...</p>
        </div>
        <style jsx>{`
          @keyframes spin {
            to {
              transform: rotate(360deg);
            }
          }
        `}</style>
      </div>
    );
  }

  // Filter navigation items by current user role
  const visibleNavItems = NAV_ITEMS.filter((item) =>
    item.roles.includes(user.role)
  );

  const getRoleBadgeClass = (role: UserRole) => {
    switch (role) {
      case 'ADMIN':
        return 'badge-role-admin';
      case 'HOD':
        return 'badge-role-hod';
      case 'FACULTY':
        return 'badge-role-faculty';
      case 'STUDENT':
        return 'badge-role-student';
      default:
        return 'badge-draft';
    }
  };

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--bg-main)' }}>
      {/* SIDEBAR NAVIGATION */}
      <aside
        className={`sidebar ${mobileMenuOpen ? 'open' : ''}`}
        style={{
          width: '260px',
          backgroundColor: 'var(--bg-surface)',
          borderRight: '1px solid var(--border-subtle)',
          display: 'flex',
          flexDirection: 'column',
          zIndex: 40,
        }}
      >
        {/* Brand / Logo */}
        <div
          style={{
            padding: '1.5rem',
            borderBottom: '1px solid var(--border-subtle)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <span style={{ fontSize: '1.5rem' }}>🏛️</span>
            <div>
              <div style={{ fontWeight: '700', fontSize: '1.125rem', letterSpacing: '-0.025em' }}>
                CDDP
              </div>
              <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                Data Platform
              </div>
            </div>
          </div>
          {mobileMenuOpen && (
            <button
              onClick={() => setMobileMenuOpen(false)}
              className="btn btn-secondary"
              style={{ padding: '0.25rem 0.5rem', fontSize: '0.75rem' }}
              aria-label="Close menu"
            >
              ✕
            </button>
          )}
        </div>

        {/* User Scope / Role Indicator */}
        <div
          style={{
            padding: '1.25rem 1.5rem',
            borderBottom: '1px solid var(--border-subtle)',
            backgroundColor: 'rgba(255, 255, 255, 0.01)',
          }}
        >
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
            Active Session
          </div>
          <div
            style={{
              fontSize: '0.875rem',
              fontWeight: '600',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
              whiteSpace: 'nowrap',
            }}
            title={user.email}
          >
            {user.email}
          </div>
          <div style={{ marginTop: '0.5rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <span className={`badge ${getRoleBadgeClass(user.role)}`}>
              {user.role}
            </span>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '0.25rem',
                fontSize: '0.75rem',
                color: user.is_active ? 'var(--status-approved)' : 'var(--status-rejected)',
              }}
            >
              <span
                style={{
                  width: '6px',
                  height: '6px',
                  borderRadius: '50%',
                  backgroundColor: user.is_active ? 'var(--status-approved)' : 'var(--status-rejected)',
                }}
              />
              {user.is_active ? 'Active' : 'Disabled'}
            </span>
          </div>
        </div>

        {/* Navigation Menu */}
        <nav
          aria-label="Sidebar Navigation"
          style={{ flex: 1, padding: '1rem', overflowY: 'auto' }}
        >
          <div
            style={{
              fontSize: '0.7rem',
              textTransform: 'uppercase',
              letterSpacing: '0.05em',
              color: 'var(--text-muted)',
              marginBottom: '0.5rem',
              paddingLeft: '0.5rem',
            }}
          >
            Navigation ({user.role})
          </div>
          <ul style={{ listStyle: 'none' }}>
            {visibleNavItems.map((item) => {
              const isActive =
                item.href === '/dashboard'
                  ? pathname === '/dashboard'
                  : pathname.startsWith(item.href);
              return (
                <li key={item.label} style={{ marginBottom: '0.25rem' }}>
                  <button
                    onClick={() => {
                      if (!item.badge) {
                        router.push(item.href);
                      }
                      setMobileMenuOpen(false);
                    }}
                    style={{
                      width: '100%',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      padding: '0.625rem 0.75rem',
                      borderRadius: 'var(--radius-md)',
                      backgroundColor: isActive ? 'var(--accent-primary)' : 'transparent',
                      color: isActive ? '#FFFFFF' : 'var(--text-secondary)',
                      border: 'none',
                      textAlign: 'left',
                      fontSize: '0.875rem',
                      fontWeight: isActive ? '600' : '500',
                      cursor: item.badge ? 'default' : 'pointer',
                      transition: 'all 0.15s ease',
                      opacity: item.badge ? 0.7 : 1,
                    }}
                  >
                    <span style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
                      <span aria-hidden="true">{item.icon}</span>
                      <span>{item.label}</span>
                    </span>
                    {item.badge && (
                      <span
                        style={{
                          fontSize: '0.65rem',
                          padding: '0.15rem 0.4rem',
                          borderRadius: 'var(--radius-sm)',
                          backgroundColor: 'rgba(255, 255, 255, 0.1)',
                          color: 'var(--text-muted)',
                        }}
                      >
                        {item.badge}
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        {/* Sidebar Footer / Logout */}
        <div style={{ padding: '1rem', borderTop: '1px solid var(--border-subtle)' }}>
          <button
            onClick={logout}
            className="btn btn-secondary"
            style={{ width: '100%', justifyContent: 'flex-start' }}
            aria-label="Sign out from session"
          >
            <span aria-hidden="true">🚪</span>
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        {/* Top Header */}
        <header
          style={{
            height: '64px',
            borderBottom: '1px solid var(--border-subtle)',
            backgroundColor: 'var(--bg-surface)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '0 1.5rem',
            position: 'sticky',
            top: 0,
            zIndex: 30,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            {/* Mobile Hamburger Button */}
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="btn btn-secondary mobile-only"
              style={{ padding: '0.4rem 0.6rem' }}
              aria-label="Toggle navigation menu"
            >
              ☰
            </button>
            <h2
              style={{
                fontSize: '1.125rem',
                fontWeight: '600',
                color: 'var(--text-primary)',
              }}
            >
              Departmental Analytics Dashboard
            </h2>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <span
              style={{
                fontSize: '0.75rem',
                color: 'var(--text-muted)',
                display: 'none',
              }}
              className="desktop-only"
            >
              Warehouse Connected (cddp_analytics)
            </span>
            <button
              onClick={logout}
              className="btn btn-secondary"
              style={{ fontSize: '0.75rem', padding: '0.4rem 0.75rem' }}
            >
              Log out
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main style={{ flex: 1, padding: '1.5rem', overflowY: 'auto' }}>
          {children}
        </main>
      </div>

      <style jsx>{`
        @media (max-width: 768px) {
          .sidebar {
            position: fixed;
            top: 0;
            bottom: 0;
            left: 0;
            transform: translateX(-100%);
            transition: transform 0.25s ease-in-out;
          }
          .sidebar.open {
            transform: translateX(0);
          }
          .mobile-only {
            display: inline-flex !important;
          }
          .desktop-only {
            display: none !important;
          }
        }
        @media (min-width: 769px) {
          .mobile-only {
            display: none !important;
          }
          .desktop-only {
            display: inline !important;
          }
        }
      `}</style>
    </div>
  );
}

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <React.Suspense
      fallback={
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            minHeight: '100vh',
            backgroundColor: 'var(--bg-main)',
            color: 'var(--text-secondary)',
          }}
        >
          <p>Loading session...</p>
        </div>
      }
    >
      <DashboardLayoutContent>{children}</DashboardLayoutContent>
    </React.Suspense>
  );
}

