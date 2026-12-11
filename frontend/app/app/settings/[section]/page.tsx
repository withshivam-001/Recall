"use client";

import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useParams } from "next/navigation";
import { Building2, Check, Clock3, MailPlus, UserRound, X } from "lucide-react";
import { api } from "@/lib/api";

type Role = "owner" | "admin" | "editor" | "viewer";
type UserInfo = { id: string; name: string; email: string; role: Role; workspace_name: string };
type Member = { id: string; name: string; email: string; role: Role; joined_at?: string };
type Invitation = { id: string; email: string; role: Exclude<Role, "owner">; created_at: string; status: "pending" };
type IncomingInvitation = { id: string; email: string; role: Exclude<Role, "owner">; workspace_name: string; created_at: string };

const roleCopy: Record<Role, string> = {
  owner: "Full workspace control",
  admin: "Manage members and workspace settings",
  editor: "Create and edit workspace notes",
  viewer: "Read published workspace notes",
};

export default function SettingSection() {
  const { section } = useParams<{ section: string }>();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [incomingInvitations, setIncomingInvitations] = useState<IncomingInvitation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [inviteOpen, setInviteOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<Exclude<Role, "owner">>("editor");
  const [sending, setSending] = useState(false);
  const [revokingId, setRevokingId] = useState("");
  const [acceptingId, setAcceptingId] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    void (async () => {
      try {
        const currentUser = await api<UserInfo>("/auth/me");
        if (!active) return;
        setUser(currentUser);

        if (section === "members") {
          const currentMembers = await api<{ items: Member[] }>("/workspaces/members");
          if (!active) return;
          setMembers(currentMembers.items);
          const incoming = await api<{ items: IncomingInvitation[] }>("/workspaces/my-invitations");
          if (!active) return;
          setIncomingInvitations(incoming.items);
          if (currentUser.role === "owner" || currentUser.role === "admin") {
            const pending = await api<{ items: Invitation[] }>("/workspaces/invitations");
            if (active) setInvitations(pending.items);
          }
        }
      } catch (reason) {
        if (active) setError((reason as Error).message || "Could not load workspace settings.");
      } finally {
        if (active) setLoading(false);
      }
    })();

    return () => { active = false; };
  }, [section]);

  const sendInvite = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSending(true);
    setError("");
    setNotice("");
    try {
      const invitation = await api<Invitation>("/workspaces/invitations", {
        method: "POST",
        body: JSON.stringify({ email: email.trim(), role }),
      });
      setInvitations((current) => [invitation, ...current]);
      setEmail("");
      setInviteOpen(false);
      setNotice(`Invitation sent to ${invitation.email}.`);
    } catch (reason) {
      setError((reason as Error).message || "Could not send the invitation.");
    } finally {
      setSending(false);
    }
  };

  const revokeInvite = async (invitation: Invitation) => {
    setRevokingId(invitation.id);
    setError("");
    setNotice("");
    try {
      await api(`/workspaces/invitations/${invitation.id}`, { method: "DELETE" });
      setInvitations((current) => current.filter((item) => item.id !== invitation.id));
      setNotice(`Invitation to ${invitation.email} was cancelled.`);
    } catch (reason) {
      setError((reason as Error).message || "Could not cancel the invitation.");
    } finally {
      setRevokingId("");
    }
  };

  const acceptInvite = async (invitation: IncomingInvitation) => {
    setAcceptingId(invitation.id);
    setError("");
    try {
      await api(`/workspaces/my-invitations/${invitation.id}/accept`, { method: "POST" });
      window.location.assign("/app");
    } catch (reason) {
      setError((reason as Error).message || "Could not join this workspace.");
      setAcceptingId("");
    }
  };

  const titles: Record<string, string> = {
    profile: "Profile",
    workspace: "Workspace",
    members: "Members",
    permissions: "Permissions",
  };
  const title = titles[section] ?? "Settings";
  const canManageMembers = user?.role === "owner" || user?.role === "admin";

  if (loading) {
    return <div className="content settings-page"><div className="loading-card">Loading {title.toLowerCase()}…</div></div>;
  }

  if (section === "members") {
    return (
      <div className="content settings-page">
        <div className="settings-heading">
          <div>
            <p className="eyebrow">Workspace</p>
            <h1 className="page-title">Members</h1>
            <p className="page-subtitle">Manage who can access {user?.workspace_name ?? "this workspace"}.</p>
          </div>
          {canManageMembers && (
            <button className="button primary" onClick={() => { setInviteOpen((open) => !open); setError(""); setNotice(""); }}>
              <MailPlus size={16} /> Invite member
            </button>
          )}
        </div>

        {incomingInvitations.length > 0 && (
          <section className="member-panel" aria-labelledby="your-invitations-title">
            <div className="panel-heading">
              <div><h2 id="your-invitations-title">Invitations for you</h2><p>Join a workspace using the email address on your account.</p></div>
              <span className="count-badge">{incomingInvitations.length}</span>
            </div>
            <div className="invitation-list">
              {incomingInvitations.map((invitation) => (
                <div className="invitation-row" key={invitation.id}>
                  <span className="invitation-mail-icon"><MailPlus size={17} /></span>
                  <span className="invitation-copy"><strong>{invitation.workspace_name}</strong><span>Invited as {invitation.role} · {new Date(invitation.created_at).toLocaleDateString()}</span></span>
                  <button className="button primary" onClick={() => void acceptInvite(invitation)} disabled={acceptingId === invitation.id}>
                    {acceptingId === invitation.id ? "Joining…" : "Join workspace"}
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}

        {error && <div className="notice error-notice" role="alert">{error}</div>}
        {notice && <div className="notice success-notice" role="status"><Check size={16} />{notice}</div>}

        {inviteOpen && canManageMembers && (
          <form className="invite-panel" onSubmit={sendInvite}>
            <div className="invite-panel-heading">
              <div className="invite-icon"><MailPlus size={18} /></div>
              <div><h2>Invite a teammate</h2><p>We’ll email them a secure link to join this workspace.</p></div>
              <button className="icon-button" type="button" aria-label="Close invitation form" onClick={() => setInviteOpen(false)}><X size={18} /></button>
            </div>
            <div className="invite-fields">
              <label className="form-field">
                <span>Email address</span>
                <input className="field" type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="teammate@example.com" autoComplete="email" required />
              </label>
              <label className="form-field">
                <span>Workspace role</span>
                <select className="select" value={role} onChange={(event) => setRole(event.target.value as Exclude<Role, "owner">)}>
                  {user?.role === "owner" && <option value="admin">Admin</option>}
                  <option value="editor">Editor</option>
                  <option value="viewer">Viewer</option>
                </select>
              </label>
              <p className="role-hint">{roleCopy[role]}</p>
            </div>
            <div className="invite-actions">
              <button className="button" type="button" onClick={() => setInviteOpen(false)}>Cancel</button>
              <button className="button primary" type="submit" disabled={sending || !email.trim()}>{sending ? "Sending…" : "Send invitation"}</button>
            </div>
          </form>
        )}

        <section className="member-panel" aria-labelledby="workspace-members-title">
          <div className="panel-heading">
            <div><h2 id="workspace-members-title">People with access</h2><p>Workspace members and their current roles.</p></div>
            <span className="count-badge">{members.length}</span>
          </div>
          {members.length ? (
            <div className="member-list">
              {members.map((member) => (
                <div className="member-row" key={member.id}>
                  <div className="member-identity">
                    <span className="member-avatar">{(member.name || member.email || "M").slice(0, 1).toUpperCase()}</span>
                  <span className="member-copy"><strong>{member.name}{member.id === user?.id ? " · You" : ""}</strong><span>{member.email}</span></span>
                  </div>
                  <span className={`role-badge role-${member.role}`}>{member.role}</span>
                  <span className="member-joined">{member.joined_at ? `Joined ${new Date(member.joined_at).toLocaleDateString()}` : "Member"}</span>
                </div>
              ))}
            </div>
          ) : <div className="empty-state">No workspace members found.</div>}
        </section>

        {canManageMembers && (
          <section className="member-panel pending-panel" aria-labelledby="pending-invitations-title">
            <div className="panel-heading">
              <div><h2 id="pending-invitations-title">Pending invitations</h2><p>Invitations waiting for someone to join.</p></div>
              <span className="count-badge subtle-count">{invitations.length}</span>
            </div>
            {invitations.length ? (
              <div className="invitation-list">
                {invitations.map((invitation) => (
                  <div className="invitation-row" key={invitation.id}>
                    <span className="invitation-mail-icon"><Clock3 size={17} /></span>
                    <span className="invitation-copy"><strong>{invitation.email}</strong><span>Invited as {invitation.role} · {new Date(invitation.created_at).toLocaleDateString()}</span></span>
                    <button className="button quiet-danger" onClick={() => void revokeInvite(invitation)} disabled={revokingId === invitation.id}>
                      {revokingId === invitation.id ? "Cancelling…" : "Cancel invite"}
                    </button>
                  </div>
                ))}
              </div>
            ) : <div className="empty-state compact-empty">No pending invitations.</div>}
          </section>
        )}
      </div>
    );
  }

  if (error) return <div className="content settings-page"><div className="notice error-notice" role="alert">{error}</div></div>;

  if (section === "permissions") {
    return (
      <div className="content settings-page">
        <p className="eyebrow">Workspace</p><h1 className="page-title">Permissions</h1><p className="page-subtitle">Roles determine what each person can do.</p>
        <div className="permission-grid">
          {(["owner", "admin", "editor", "viewer"] as Role[]).map((item) => (
            <article className="permission-card" key={item}><span className={`role-badge role-${item}`}>{item}</span><p>{roleCopy[item]}</p></article>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="content settings-page">
      <p className="eyebrow">Workspace settings</p><h1 className="page-title">{title}</h1><p className="page-subtitle">View your {section === "workspace" ? "workspace details" : "account details"}.</p>
      <section className="settings-detail-card">
        <div className="settings-detail-icon">{section === "workspace" ? <Building2 size={20} /> : <UserRound size={20} />}</div>
        <div><h2>{section === "workspace" ? user?.workspace_name : user?.name}</h2><p>{section === "workspace" ? `Your role: ${user?.role}` : user?.email}</p></div>
      </section>
    </div>
  );
}
