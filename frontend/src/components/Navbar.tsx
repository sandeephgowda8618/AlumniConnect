'use client';

import React, { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import { useRouter, usePathname } from 'next/navigation';
import { Bell, LogOut } from 'lucide-react';
import Logo from '@/components/Logo';
import { Avatar } from '@/components/ui';
import { api } from '@/lib/api';
import { User, NotificationItem } from '@/types';
import { formatDateTime } from '@/lib/format';

export default function Navbar() {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<User | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [showNotifications, setShowNotifications] = useState(false);

  // If on login or register page, user profile pill must never be displayed
  const isAuthPage = pathname === '/login' || pathname === '/register';

  const syncUserState = useCallback(() => {
    if (isAuthPage) {
      setUser(null);
      setNotifications([]);
      setShowNotifications(false);
      return;
    }

    const storedUser = api.getStoredUser();
    setUser(storedUser);

    if (storedUser) {
      api.getNotifications()
        .then(setNotifications)
        .catch(err => {
          if (err.message?.includes('401') || err.message?.includes('Unauthorized')) {
            setUser(null);
            setNotifications([]);
          }
        });
    } else {
      setNotifications([]);
      setShowNotifications(false);
    }
  }, [isAuthPage]);

  useEffect(() => {
    syncUserState();

    const handleAuthEvent = () => {
      syncUserState();
    };

    window.addEventListener('auth-change', handleAuthEvent);
    window.addEventListener('storage', handleAuthEvent);

    return () => {
      window.removeEventListener('auth-change', handleAuthEvent);
      window.removeEventListener('storage', handleAuthEvent);
    };
  }, [syncUserState]);

  const handleLogout = () => {
    api.clearAuth();
    setUser(null);
    setNotifications([]);
    setShowNotifications(false);
    router.push('/login');
  };

  const markAsRead = async (id: number) => {
    try {
      await api.markNotificationRead(id);
      setNotifications(prev => prev.map(n => n.notification_id === id ? { ...n, is_read: true } : n));
    } catch (e) {
      console.error(e);
    }
  };

  const markAllAsRead = async () => {
    try {
      await api.markAllNotificationsRead();
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })));
    } catch (e) {
      console.error(e);
    }
  };

  const unreadCount = notifications.filter(n => !n.is_read).length;

  return (
    <header className="sticky top-0 z-40 h-16 border-b border-ink-200 bg-white">
      <div className="flex h-full items-center justify-between px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-2.5">
          <Logo />
          <span className="text-lg font-bold tracking-tight text-ink-900">AlumniConnect</span>
        </Link>

        {user ? (
          <div className="flex items-center gap-1 sm:gap-2">
            <div className="relative">
              <button
                type="button"
                onClick={() => setShowNotifications(!showNotifications)}
                className="relative rounded-lg p-2.5 text-ink-600 hover:bg-ink-100 hover:text-ink-900"
                title="Notifications"
                aria-label={`Notifications, ${unreadCount} unread`}
                aria-expanded={showNotifications}
              >
                <Bell className="h-5 w-5" />
                {unreadCount > 0 && (
                  <span className="absolute right-0.5 top-0.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-marigold-400 px-1 text-[11px] font-bold text-ink-900 ring-2 ring-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {showNotifications && (
                <div className="absolute -right-24 z-50 mt-2 w-[min(22rem,calc(100vw-2rem))] overflow-hidden rounded-xl border border-ink-200 bg-white shadow-raised sm:right-0">
                  <div className="flex items-center justify-between border-b border-ink-200 px-4 py-3">
                    <span className="font-bold text-ink-900">Notifications</span>
                    {unreadCount > 0 && (
                      <button type="button" onClick={markAllAsRead} className="link text-sm">Mark all as read</button>
                    )}
                  </div>
                  <div className="max-h-96 divide-y divide-ink-100 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <p className="px-4 py-8 text-center text-sm text-ink-500">Nothing new yet.</p>
                    ) : notifications.map(n => (
                      <button
                        type="button"
                        key={n.notification_id}
                        onClick={() => markAsRead(n.notification_id)}
                        className={`block w-full px-4 py-3 text-left hover:bg-ink-50 ${n.is_read ? '' : 'bg-pine-50'}`}
                      >
                        <span className="flex items-start justify-between gap-3 text-sm font-semibold text-ink-900">
                          {n.title}
                          {!n.is_read && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-marigold-400" />}
                        </span>
                        <span className="mt-0.5 block text-sm text-ink-600">{n.body}</span>
                        <span className="mt-1 block text-[13px] text-ink-500">{formatDateTime(n.created_at)}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="flex items-center gap-2.5 border-l border-ink-200 pl-3 sm:pl-4">
              <Avatar name={user.display_name} className="h-9 w-9 text-[13px]" />
              <div className="hidden leading-tight sm:block">
                <p className="text-sm font-semibold text-ink-900">{user.display_name}</p>
                <p className="text-[13px] capitalize text-ink-500">{user.role.toLowerCase()}</p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="rounded-lg p-2.5 text-ink-500 hover:bg-ink-100 hover:text-ink-900"
                title="Log out"
                aria-label="Log out"
              >
                <LogOut className="h-[18px] w-[18px]" />
              </button>
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            {pathname !== '/login' && (
              <Link href="/login" className="btn px-3 text-ink-700 hover:bg-ink-100">Sign in</Link>
            )}
            {pathname !== '/register' && (
              <Link href="/register" className="btn-primary hidden sm:inline-flex">Create account</Link>
            )}
          </div>
        )}
      </div>
    </header>
  );
}
