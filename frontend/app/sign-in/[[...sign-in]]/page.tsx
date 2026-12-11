import { SignIn } from "@clerk/nextjs";
import { Suspense } from "react";

export default function SignInPage() {
  return <main className="auth-wrap"><Suspense><SignIn path="/sign-in" signUpUrl="/sign-up" fallbackRedirectUrl="/app" /></Suspense></main>;
}
