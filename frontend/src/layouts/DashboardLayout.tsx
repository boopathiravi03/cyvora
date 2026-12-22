import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bell,
  History,
  LayoutDashboard,
  Link2,
  LogOut,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
  ShieldAlert,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { useAuth } from "@/hooks/useAuth";
import { api } from "@/services/api";
import { cn } from "@/lib/utils";
import type { HealthResponse } from "@/types/api";

const NAV_ITEMS = [
  { label: "Overview", to: "/app", icon: LayoutDashboard, end: true },
  { label: "AI Message Scanner", to: "/app/scanner", icon: ShieldAlert },
  { label: "URL Analyzer", to: "/app/url-analyzer", icon: Link2 },
  { label: "Scan History", to: "/app/history", icon: History },
  { label: "Analytics", to: "/app/analytics", icon: BarChart3 },
  { label: "Settings", to: "/app/settings", icon: Settings },
];

const PAGE_TITLES: Record<string, string> = {
  "/app": "Overview",
  "/app/scanner": "AI Message Scanner",
  "/app/url-analyzer": "URL Analyzer",
  "/app/history": "Scan History",
  "/app/analytics": "Analytics",
  "/app/settings": "Settings",
};

export function DashboardLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [quickSearch, setQuickSearch] = useState("");
  const actionsRef = useRef<HTMLDivElement>(null);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  useEffect(() => {
    let active = true;
    api
      .getHealth()
      .then((res) => {
        if (active) setHealth(res);
      })
      .catch(() => {
        if (active) setHealth(null);
      });
    return () => {
      active = false;
    };
  }, [location.pathname]);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (actionsRef.current && !actionsRef.current.contains(e.target as Node)) {
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setNotifOpen(false);
        setProfileOpen(false);
        setMobileOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  const pageTitle = PAGE_TITLES[location.pathname] ?? "CYVORA Workspace";

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickSearch.trim()) return;
    navigate(`/app/history?search=${encodeURIComponent(quickSearch.trim())}`);
    setQuickSearch("");
  };

  const handleSignOut = async () => {
    await logout();
    setProfileOpen(false);
    navigate("/login", { replace: true });
  };

  const displayName = user?.full_name ?? "User";
  const allHealthy = Boolean(health?.model_loaded && health?.database_connected);

  const sidebarContent = (isMobile = false) => (
    <div className="flex h-full flex-col bg-[#111114] border-r border-[#27272A]">
      <div
        className={cn(
          "flex h-16 items-center border-b border-[#27272A] px-4",
          collapsed && !isMobile ? "justify-center px-2" : "justify-between"
        )}
      >
        <NavLink to="/" className="focus-visible:outline-none">
          <BrandLogo compact={collapsed && !isMobile} />
        </NavLink>
        {isMobile && (
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded-md p-1.5 text-[#A1A1AA] hover:bg-[#18181B] hover:text-[#FAFAFA]"
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <nav className="flex-1 space-y-1 p-3" aria-label="Primary">
        {NAV_ITEMS.map(({ label, to, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setMobileOpen(false)}
            title={collapsed && !isMobile ? label : undefined}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                collapsed && !isMobile && "justify-center px-2",
                isActive
                  ? "bg-[#10B981]/10 text-[#10B981] ring-1 ring-inset ring-[#10B981]/25"
                  : "text-[#A1A1AA] hover:bg-[#18181B] hover:text-[#FAFAFA]"
              )
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {(!collapsed || isMobile) && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-[#27272A] p-3">
        {!collapsed || isMobile ? (
          <div className="rounded-lg border border-[#27272A] bg-[#18181B] p-3">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#10B981]">
              Sprint 3 Active
            </p>
            <p className="mt-1 text-[11px] leading-relaxed text-[#A1A1AA]">
              JWT auth, PostgreSQL persistence, and synthetic-trained TF-IDF + LogReg.
            </p>
          </div>
        ) : (
          <div
            title="Sprint 3 — Live ML & PostgreSQL"
            className="mx-auto flex h-8 w-8 items-center justify-center rounded-lg border border-[#10B981]/30 bg-[#10B981]/10 text-[10px] font-bold text-[#10B981]"
          >
            S3
          </div>
        )}

        {!isMobile && (
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="mt-2 flex w-full items-center justify-center gap-2 rounded-lg border border-[#27272A] bg-[#18181B] px-2.5 py-2 text-xs text-[#A1A1AA] transition-colors hover:bg-[#202024] hover:text-[#FAFAFA]"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" />
            ) : (
              <>
                <PanelLeftClose className="h-4 w-4" />
                <span>Collapse sidebar</span>
              </>
            )}
          </button>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#09090B] text-[#FAFAFA]">
      {/* Desktop sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 transition-all duration-200 md:block",
          collapsed ? "w-[68px]" : "w-64"
        )}
      >
        <div className="sticky top-0 h-screen">{sidebarContent(false)}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 h-full w-64">{sidebarContent(true)}</div>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-[#27272A] bg-[#09090B]/90 px-4 backdrop-blur-md md:px-6">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-[#27272A] bg-[#18181B] p-2 text-[#A1A1AA] hover:text-[#FAFAFA] md:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <NavLink to="/" className="md:hidden">
              <BrandLogo compact />
            </NavLink>
            <h1 className="truncate text-base font-semibold tracking-tight text-[#FAFAFA]">
              {pageTitle}
            </h1>
          </div>

          <div ref={actionsRef} className="flex items-center gap-2.5">
            <form onSubmit={handleQuickSearch} className="relative hidden lg:block">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#A1A1AA]" />
              <input
                type="search"
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder="Search scan history..."
                className="h-9 w-56 rounded-lg border border-[#27272A] bg-[#18181B] pl-8 pr-3 text-xs text-[#FAFAFA] placeholder:text-[#A1A1AA] focus:border-[#10B981]/60 focus:outline-none"
              />
            </form>

            {/* Notifications popover */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((v) => !v);
                  setProfileOpen(false);
                }}
                className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-[#27272A] bg-[#18181B] text-[#A1A1AA] transition-colors hover:bg-[#202024] hover:text-[#FAFAFA]"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                <span
                  className={cn(
                    "absolute right-2 top-2 h-1.5 w-1.5 rounded-full",
                    health === null
                      ? "bg-[#F59E0B]"
                      : allHealthy
                      ? "bg-[#10B981]"
                      : "bg-[#EF4444]"
                  )}
                />
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-72 rounded-xl border border-[#27272A] bg-[#18181B] p-3 shadow-2xl">
                  <p className="text-xs font-semibold text-[#FAFAFA]">System Status</p>
                  <div className="mt-2 space-y-2 text-xs text-[#A1A1AA]">
                    <div className="rounded-lg border border-[#27272A] bg-[#111114] p-2.5 space-y-1">
                      <p className={health?.model_loaded ? "font-medium text-[#10B981]" : "font-medium text-[#EF4444]"}>
                        ML Model: {health?.model_loaded ? health.model_version ?? "Loaded" : "Unavailable"}
                      </p>
                      <p className={health?.database_connected ? "font-medium text-[#10B981]" : "font-medium text-[#EF4444]"}>
                        PostgreSQL: {health?.database_connected ? "Connected" : "Disconnected"}
                      </p>
                      {health?.database_error && (
                        <p className="text-[11px] text-[#FCA5A5]">{health.database_error}</p>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Profile menu */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((v) => !v);
                  setNotifOpen(false);
                }}
                className="flex h-9 items-center gap-2 rounded-lg border border-[#27272A] bg-[#18181B] px-2.5 text-xs transition-colors hover:bg-[#202024]"
                aria-label="User menu"
              >
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#10B981]/15 text-[11px] font-semibold text-[#10B981]">
                  {displayName.slice(0, 1).toUpperCase()}
                </span>
                <span className="hidden max-w-[110px] truncate font-medium text-[#FAFAFA] sm:inline">
                  {displayName}
                </span>
              </button>
              {profileOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-xl border border-[#27272A] bg-[#18181B] p-2 shadow-2xl">
                  <div className="border-b border-[#27272A] px-2.5 py-2">
                    <p className="truncate text-xs font-semibold text-[#FAFAFA]">{displayName}</p>
                    <p className="truncate text-[11px] text-[#A1A1AA]">{user?.email}</p>
                    <p className="mt-1 text-[10px] font-medium text-[#10B981]">
                      Authenticated ({user?.role ?? "user"})
                    </p>
                  </div>
                  <div className="pt-1.5 space-y-0.5">
                    <button
                      type="button"
                      onClick={() => {
                        setProfileOpen(false);
                        navigate("/app/settings");
                      }}
                      className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs text-[#A1A1AA] hover:bg-[#202024] hover:text-[#FAFAFA]"
                    >
                      <Settings className="h-3.5 w-3.5" />
                      Settings
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleSignOut()}
                      className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-xs text-[#EF4444] hover:bg-[#EF4444]/10"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Sign out
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1400px] flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
