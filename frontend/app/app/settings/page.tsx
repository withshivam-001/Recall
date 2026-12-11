import Link from "next/link";
import { ArrowUpRight, Building2, ShieldCheck, UserRound, Users } from "lucide-react";

const settingsLinks = [
  { href: "/app/settings/profile", title: "Profile", description: "Your name and account details", icon: UserRound },
  { href: "/app/settings/workspace", title: "Workspace", description: "Workspace name and defaults", icon: Building2 },
  { href: "/app/settings/members", title: "Members", description: "Invite teammates and manage access", icon: Users },
  { href: "/app/settings/permissions", title: "Permissions", description: "Understand workspace roles", icon: ShieldCheck },
];

export default function Settings() {
  return (
    <div className="content settings-page">
      <p className="eyebrow">Preferences</p>
      <h1 className="page-title">Settings</h1>
      <p className="page-subtitle">Manage your account and workspace in one place.</p>
      <div className="settings-grid">
        {settingsLinks.map(({ href, title, description, icon: Icon }) => (
          <Link className="settings-link-card" href={href} key={href}>
            <span className="settings-link-icon"><Icon size={19} /></span>
            <span className="settings-link-copy"><strong>{title}</strong><span>{description}</span></span>
            <ArrowUpRight className="settings-link-arrow" size={17} />
          </Link>
        ))}
      </div>
    </div>
  );
}
