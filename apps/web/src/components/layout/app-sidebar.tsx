"use client";

import {
  Bell,
  Bot,
  CalendarCheck,
  ChevronLeft,
  FileText,
  FolderOpen,
  GitBranch,
  GraduationCap,
  LayoutDashboard,
  PenLine,
  Settings,
  Shield,
  Sparkles,
  User,
  Wallet,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSession } from "next-auth/react";
import { useEffect } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { NAV_ITEMS } from "@/lib/constants";
import { cn } from "@/lib/utils";
import { useAppStore } from "@/stores/app-store";

const ICONS = {
  LayoutDashboard,
  User,
  GraduationCap,
  Wallet,
  Bot,
  FolderOpen,
  FileText,
  GitBranch,
  Bell,
  CalendarCheck,
  Settings,
  PenLine,
} as const;

type SidebarNavProps = {
  collapsed?: boolean;
  onNavigate?: () => void;
};

function SidebarLogo() {
  return (
    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
      <Sparkles className="h-4 w-4" aria-hidden />
    </div>
  );
}

function SidebarNav({ collapsed = false, onNavigate }: SidebarNavProps) {
  const pathname = usePathname();
  const { data: session } = useSession();
  const unreadNotifications = useAppStore((s) => s.unreadNotifications);
  const isAdmin = session?.user?.role === "admin";

  return (
    <ScrollArea className="flex-1 px-2 py-4">
      <nav className="space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = ICONS[item.icon as keyof typeof ICONS];
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-sidebar-accent text-foreground"
                  : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-foreground",
              )}
              aria-current={active ? "page" : undefined}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden />
              {!collapsed && (
                <>
                  <span className="flex-1">{item.label}</span>
                  {item.href === "/notifications" && unreadNotifications > 0 && (
                    <Badge variant="default" className="h-5 min-w-5 px-1 text-[10px]">
                      {unreadNotifications}
                    </Badge>
                  )}
                </>
              )}
            </Link>
            );
          })}
        {isAdmin && (
          <>
            {!collapsed && (
              <p className="px-3 pb-1 pt-4 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
                Admin
              </p>
            )}
            <AdminNavLink
              href="/admin"
              label="Console"
              collapsed={collapsed}
              active={pathname === "/admin" || pathname.startsWith("/admin/")}
              onNavigate={onNavigate}
            />
          </>
        )}
      </nav>
    </ScrollArea>
  );
}

function AdminNavLink({
  href,
  label,
  collapsed,
  active,
  onNavigate,
}: {
  href: string;
  label: string;
  collapsed: boolean;
  active: boolean;
  onNavigate?: () => void;
}) {
  return (
    <Link
      href={href}
      onClick={onNavigate}
      className={cn(
        "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
        active
          ? "bg-sidebar-accent text-foreground"
          : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-foreground",
      )}
      aria-current={active ? "page" : undefined}
    >
      <Shield className="h-4 w-4 shrink-0" aria-hidden />
      {!collapsed && <span className="flex-1">{label}</span>}
    </Link>
  );
}

export function AppSidebar() {
  const { sidebarCollapsed, toggleSidebar } = useAppStore();

  return (
    <aside
      className={cn(
        "hidden h-screen flex-col border-r border-sidebar-border bg-sidebar transition-all duration-300 md:flex",
        sidebarCollapsed ? "w-[68px]" : "w-64",
      )}
      aria-label="Main navigation"
    >
      <div className="flex h-14 items-center gap-2 border-b border-sidebar-border px-4">
        <SidebarLogo />
        {!sidebarCollapsed && (
          <span className="font-semibold tracking-tight">GradPilot</span>
        )}
        <Button
          variant="ghost"
          size="icon"
          className={cn("ml-auto h-7 w-7", sidebarCollapsed && "ml-0")}
          onClick={toggleSidebar}
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          <ChevronLeft className={cn("h-4 w-4 transition-transform", sidebarCollapsed && "rotate-180")} />
        </Button>
      </div>

      <SidebarNav collapsed={sidebarCollapsed} />
    </aside>
  );
}

type MobileSidebarProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
};

export function MobileSidebar({ open, onOpenChange }: MobileSidebarProps) {
  // The dialog blocks the page behind it, so it must not stay open once CSS hides it at `md`.
  useEffect(() => {
    if (!open) return;
    const desktop = window.matchMedia("(min-width: 48rem)");
    const closeOnDesktop = () => {
      if (desktop.matches) onOpenChange(false);
    };
    closeOnDesktop();
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, [open, onOpenChange]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        id="mobile-navigation"
        className="left-0 top-0 flex h-dvh w-64 max-w-[85vw] translate-x-0 translate-y-0 flex-col gap-0 border-y-0 border-l-0 border-sidebar-border bg-sidebar p-0 sm:rounded-none md:hidden"
        aria-describedby={undefined}
      >
        <div className="flex h-14 shrink-0 items-center gap-2 border-b border-sidebar-border px-4">
          <SidebarLogo />
          <DialogTitle className="text-base tracking-tight">GradPilot</DialogTitle>
        </div>
        <SidebarNav onNavigate={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}
