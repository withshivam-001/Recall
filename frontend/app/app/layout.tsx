import AppShell from "@/components/app-shell";
import { auth } from "@clerk/nextjs/server";

export default async function Layout({ children }: { children: React.ReactNode }) {
  await auth.protect();
  return <AppShell>{children}</AppShell>;
}
