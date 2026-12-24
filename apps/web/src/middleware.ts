import { auth } from "@/lib/auth";
import { DELETED_USER_COOKIE } from "@/lib/deleted-session";

const protectedRoutes = [
  "/dashboard",
  "/profile",
  "/universities",
  "/scholarships",
  "/advisor",
  "/sop-studio",
  "/planner",
  "/applications",
  "/documents",
  "/timeline",
  "/notifications",
  "/settings",
  "/admin",
];

const adminRoutes = ["/admin"];

export default auth((req) => {
  const { pathname } = req.nextUrl;

  if (
    pathname === "/unsubscribe" ||
    pathname.startsWith("/unsubscribe/") ||
    pathname === "/forgot-password" ||
    pathname === "/reset-password"
  ) {
    return;
  }

  const isProtected = protectedRoutes.some(
    (route) => pathname === route || pathname.startsWith(`${route}/`),
  );

  const sessionExpired = req.auth?.expires ? new Date(req.auth.expires).getTime() <= Date.now() : false;
  const accountDeleted = !!req.auth && req.cookies.get(DELETED_USER_COOKIE)?.value === req.auth.user.id;
  const sessionInvalid = req.auth?.error === "RefreshAccessTokenError" || accountDeleted;

  if (isProtected && (!req.auth || sessionExpired || sessionInvalid)) {
    const loginUrl = new URL("/login", req.nextUrl.origin);
    // Only pass callbackUrl for non-error redirects so a broken session does
    // not keep bouncing the user to the same protected route on re-login.
    if (!sessionInvalid && !sessionExpired) {
      loginUrl.searchParams.set("callbackUrl", pathname);
    }
    return Response.redirect(loginUrl);
  }

  const isAdminRoute = adminRoutes.some(
    (route) => pathname === route || pathname.startsWith(`${route}/`),
  );
  if (isAdminRoute && req.auth?.user?.role !== "admin") {
    return Response.redirect(new URL("/dashboard", req.nextUrl.origin));
  }

  // Only redirect away from auth pages if the session is valid (no error state).
  // If there is a RefreshAccessTokenError the session exists but is broken —
  // letting the user stay on /login breaks the redirect loop and lets them
  // re-authenticate cleanly.
  if ((pathname === "/login" || pathname === "/register") && req.auth && !sessionInvalid) {
    return Response.redirect(new URL("/dashboard", req.nextUrl.origin));
  }
});

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
