import { SignUp } from "@clerk/nextjs";
import { Suspense } from "react";

export default function SignUpPage() {
  return <main className="auth-wrap"><Suspense><SignUp path="/sign-up" signInUrl="/sign-in" fallbackRedirectUrl="/app" /></Suspense></main>;
}
