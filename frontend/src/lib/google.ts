export function googleStartUrl(next: string): string {
  return `/api/v1/auth/google/start?next=${encodeURIComponent(next)}`;
}

export function googleErrorMessage(code?: string | null): string {
  switch ((code || "").trim()) {
    case "not_configured":
      return "Google sign-in is not configured on the server yet. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to enable it.";
    case "access_denied":
      return "Google sign-in was cancelled.";
    case "invalid_state":
      return "Google sign-in expired or could not be verified. Please try again.";
    case "exchange_failed":
      return "We couldn't complete Google sign-in. Please try again.";
    case "email_unverified":
      return "Your Google email address must be verified to sign in.";
    case "account_conflict":
      return "This email is already linked to a different Google account.";
    case "account_inactive":
      return "This account has been deactivated. Contact an administrator.";
    case "not_allowed":
      return "This Google account is not allowed to sign in.";
    case "signup_disabled":
      return "New accounts cannot be created with Google right now.";
    case "google_error":
      return "Google sign-in failed. Please try again.";
    case "":
      return "";
    default:
      return "Google sign-in failed. Please try again.";
  }
}
