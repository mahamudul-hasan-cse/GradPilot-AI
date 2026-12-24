/** The API's answer to a valid token whose user no longer exists, for example deleted on another device. */
export const ACCOUNT_GONE_DETAIL = "User not found";

/** Holds the id of a deleted user, so the middleware ignores any session cookie left for that user. */
export const DELETED_USER_COOKIE = "gradpilot-deleted-user";
