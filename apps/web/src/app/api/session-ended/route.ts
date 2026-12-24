import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { api, ApiError } from "@/lib/api";
import { auth, signOut } from "@/lib/auth";
import { ACCOUNT_GONE_DETAIL, DELETED_USER_COOKIE } from "@/lib/deleted-session";

const SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7;

async function accountIsGone(accessToken: string): Promise<boolean> {
  try {
    await api.auth.me(accessToken);
    return false;
  } catch (error) {
    return error instanceof ApiError && error.message === ACCOUNT_GONE_DETAIL;
  }
}

/**
 * Ends the session of a deleted account. It does nothing to an account that still exists, so a link to
 * this address can't sign anyone out.
 *
 * Clearing the session cookie is not enough: requests still in flight can renew it afterwards, and the
 * login page would then send the deleted user back into the app. The second cookie rules that out.
 */
export async function GET(request: NextRequest) {
  const session = await auth();
  if (session && !session.error) {
    if (!(await accountIsGone(session.accessToken))) redirect("/dashboard");
    (await cookies()).set(DELETED_USER_COOKIE, session.user.id, {
      httpOnly: true,
      maxAge: SESSION_MAX_AGE_SECONDS,
      path: "/",
      sameSite: "lax",
      secure: request.nextUrl.protocol === "https:",
    });
  }
  await signOut({ redirect: false });
  redirect(request.nextUrl.searchParams.has("deleted") ? "/account-deleted" : "/login");
}
