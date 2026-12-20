"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Compass,
  FileBarChart2,
  FolderLock,
  GitCompareArrows,
  History,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  ReceiptText,
  SearchCheck,
  Settings,
  ShieldCheck,
  ShoppingBag,
  UserCircle2,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import {
  clearAuthSession,
  getStoredUser,
  getToken,
  saveAuthSession,
  type AuthUser,
} from "@/lib/auth";
import { ModeBadge } from "./StatusBadge";
import { getStoredLocale, LOCALE_LABELS, setStoredLocale, type VerixaLocale } from "@/lib/i18n";

const NAV_GROUPS = [
  {
    label: "Discovery",
    items: [
      { href: "/explore", label: "Explore", icon: Compass },
      { href: "/shopping", label: "Smart Shopping", icon: ShoppingBag },
    ],
  },
  {
    label: "Verification",
    items: [
      { href: "/verify", label: "Verify Product", icon: SearchCheck },
      { href: "/verify/invoice", label: "Upload Bill", icon: ReceiptText },
      { href: "/compare", label: "Compare", icon: GitCompareArrows },
    ],
  },
  {
    label: "Workspace",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/history", label: "History", icon: History },
      { href: "/vault", label: "Evidence Vault", icon: FolderLock },
      { href: "/reports", label: "Reports", icon: FileBarChart2 },
    ],
  },
  {
    label: "System",
    items: [{ href: "/settings", label: "Settings", icon: Settings }],
  },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [mode, setMode] = useState<"gemini" | "local_demo" | undefined>(undefined);
  const [apiDown, setApiDown] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [demoLoading, setDemoLoading] = useState(false);
  const [locale, setLocale] = useState<VerixaLocale>("en");

  useEffect(() => {
    const syncLoc = () => setLocale(getStoredLocale());
    syncLoc();
    window.addEventListener("verixa-locale-changed", syncLoc);
    return () => window.removeEventListener("verixa-locale-changed", syncLoc);
  }, []);

  useEffect(() => {
    const syncUser = () => setUser(getStoredUser());
    syncUser();
    window.addEventListener("verixa-auth-changed", syncUser);
    return () => window.removeEventListener("verixa-auth-changed", syncUser);
  }, []);

  useEffect(() => {
    let active = true;
    api
      .health()
      .then((h) => {
        if (active) {
          setMode(h.mode);
          setApiDown(false);
        }
      })
      .catch(() => {
        if (active) setApiDown(true);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleQuickDemo = async () => {
    setDemoLoading(true);
    try {
      const res = await api.loginDemo();
      saveAuthSession(res.access_token, res.user);
      router.refresh();
      window.location.reload();
    } finally {
      setDemoLoading(false);
    }
  };

  const handleSignOut = () => {
    clearAuthSession();
    router.push("/login");
  };

  const hasToken = Boolean(getToken());

  const SidebarContent = (
    <div className="flex h-full flex-col bg-white border-r border-slate-200 text-slate-600">
      <div className="flex items-center justify-between px-5 py-5 border-b border-slate-100">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-navy-900 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-navy-900">VERIXA</div>
            <div className="text-[11px] text-slate-500">Verify Before You Buy</div>
          </div>
        </Link>
        <button
          type="button"
          className="lg:hidden rounded p-1 text-slate-400 hover:text-navy-900"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-4 px-3 py-4 overflow-y-auto">
        {NAV_GROUPS.map((group) => (
          <div key={group.label} className="space-y-0.5">
            <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              {group.label}
            </div>
            {group.items.map((item) => {
              const Icon = item.icon;
              const isActive =
                pathname === item.href ||
                (item.href === "/history" && pathname.startsWith("/results/"));
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                    isActive
                      ? "bg-slate-100 text-navy-900 font-semibold"
                      : "text-slate-600 hover:bg-slate-50 hover:text-navy-900"
                  }`}
                >
                  <Icon className={`h-4 w-4 shrink-0 ${isActive ? "text-accent-600" : "text-slate-400"}`} />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      <div className="border-t border-slate-100 p-4 space-y-3">
        {user ? (
          <div className="rounded-lg border border-slate-200 bg-[#F7F8FA] px-3 py-2 text-xs space-y-1">
            <div className="flex items-center gap-1.5 text-navy-900 font-medium truncate">
              <UserCircle2 className="h-3.5 w-3.5 text-accent-600 shrink-0" />
              <span className="truncate">{user.full_name}</span>
            </div>
            <div className="text-slate-500 truncate text-[11px]">{user.email}</div>
            <button
              type="button"
              onClick={handleSignOut}
              className="inline-flex items-center gap-1 text-[11px] text-slate-600 hover:text-navy-900 pt-0.5"
            >
              <LogOut className="h-3 w-3" /> Sign out
            </button>
          </div>
        ) : (
          <Link
            href="/login"
            className="flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-[#F7F8FA] px-3 py-2 text-xs font-medium text-navy-900 hover:bg-slate-100"
          >
            <LogIn className="h-3.5 w-3.5" /> Sign In / Demo User
          </Link>
        )}

        <div className="flex items-center gap-2">
          <select
            aria-label="Interface language"
            value={locale}
            onChange={(e) => {
              const next = e.target.value as VerixaLocale;
              setLocale(next);
              setStoredLocale(next);
            }}
            className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-medium text-navy-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent-600"
          >
            {(Object.keys(LOCALE_LABELS) as VerixaLocale[]).map((loc) => (
              <option key={loc} value={loc}>
                {LOCALE_LABELS[loc]}
              </option>
            ))}
          </select>
        </div>

        <div>
          <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
            Verification Engine
          </div>
          {apiDown ? (
            <div className="rounded-lg border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs text-red-700">
              Backend offline
            </div>
          ) : (
            <div className="rounded-lg border border-slate-200 bg-[#F7F8FA] px-2.5 py-1.5 text-xs text-navy-900">
              {mode === "gemini" ? "Gemini + Python rules" : "Local demo mode"}
            </div>
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-64 lg:flex-col">
        {SidebarContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-navy-950/60"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative flex w-64 max-w-full flex-col z-10">
            {SidebarContent}
          </aside>
        </div>
      )}

      <div className="flex-1 flex flex-col lg:pl-64 min-w-0">
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3 max-w-7xl mx-auto">
            <div className="flex items-center gap-3 min-w-0">
              <button
                type="button"
                className="lg:hidden rounded-lg border border-slate-200 p-2 text-navy-800 hover:bg-slate-50"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1 className="text-xl font-bold text-navy-900 truncate">{title}</h1>
                  {mode && <ModeBadge mode={mode} />}
                </div>
                {subtitle && (
                  <p className="text-sm text-slate-500 mt-0.5 truncate">{subtitle}</p>
                )}
              </div>
            </div>
            {actions && <div className="flex items-center gap-2 flex-wrap">{actions}</div>}
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          {!hasToken && pathname !== "/login" && (
            <div className="mb-5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-navy-900 flex flex-wrap items-center justify-between gap-3">
              <div>
                <span className="font-semibold">Sign in required</span> to view or save your
                private analyses, snapshots, and Evidence Vault items.
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleQuickDemo}
                  disabled={demoLoading}
                  className="btn-primary py-1.5 text-xs"
                >
                  {demoLoading ? "Signing in..." : "Continue as Demo User"}
                </button>
                <Link href="/login" className="btn-secondary py-1.5 text-xs">
                  Sign In
                </Link>
              </div>
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
