"use client";

import { LogOut, Menu, Search } from "lucide-react";
import { signOut, useSession } from "next-auth/react";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { ThemeToggle } from "@/components/shared/theme-toggle";

type AppHeaderProps = {
  title: string;
  description?: string;
  mobileNavOpen: boolean;
  onOpenMobileNav: () => void;
};

export function AppHeader({ title, description, mobileNavOpen, onOpenMobileNav }: AppHeaderProps) {
  const { data: session } = useSession();
  const initials = session?.user?.name
    ?.split(" ")
    .map((n) => n[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <header className="sticky top-0 z-30 flex min-h-14 shrink-0 items-center gap-2 border-b bg-background/80 px-4 py-1.5 backdrop-blur-xl md:h-14 md:gap-4 md:px-6 md:py-0">
      <Button
        variant="ghost"
        size="icon"
        className="-ml-2 shrink-0 md:hidden"
        onClick={onOpenMobileNav}
        aria-label="Open navigation menu"
        aria-haspopup="dialog"
        aria-expanded={mobileNavOpen}
      >
        <Menu className="h-5 w-5" aria-hidden />
      </Button>

      <div className="min-w-0 flex-1">
        <h1 className="text-base font-semibold leading-tight tracking-tight md:text-lg">{title}</h1>
        {description && <p className="text-xs text-muted-foreground">{description}</p>}
      </div>

      <div className="relative hidden max-w-sm flex-1 md:block">
        <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
        <Input placeholder="Search..." className="pl-9" aria-label="Global search" />
      </div>

      <ThemeToggle />

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" className="relative h-9 w-9 rounded-full" aria-label="User menu">
            <Avatar className="h-9 w-9">
              <AvatarFallback>{initials ?? "GP"}</AvatarFallback>
            </Avatar>
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-56">
          <div className="px-2 py-1.5">
            <p className="text-sm font-medium">{session?.user?.name}</p>
            <p className="text-xs text-muted-foreground">{session?.user?.email}</p>
          </div>
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={() => signOut({ callbackUrl: "/" })}>
            <LogOut className="mr-2 h-4 w-4" />
            Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </header>
  );
}
