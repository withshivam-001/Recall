# Clerk authentication setup

Recall uses Clerk for sign-up, sign-in, sessions, and account profile management. The FastAPI backend verifies Clerk session tokens and creates or links a Recall user and workspace on first API use. Existing Recall users are linked by their verified primary email address.

## Create a Clerk application

If you do not have a Clerk application yet, from the `frontend` directory run:

```powershell
npx -y clerk@latest init
```

Clerk's CLI can create a claimable development application and write temporary keys without an account. If you already have an application, copy its keys from the Clerk Dashboard instead; don't initialize another instance.

1. Create or select the Clerk application in the [Clerk Dashboard](https://dashboard.clerk.com/).
2. Configure the sign-in methods you want under **User & Authentication**. Enable email/password, email code, or social sign-in as needed.
3. To offer Google sign-in, enable Google as a social connection in Clerk. Do not use `GOOGLE_CLIENT_ID` or `GOOGLE_CLIENT_SECRET` in Recall; Clerk handles the provider connection.
4. In **API keys**, copy the development publishable key and secret key. The publishable key begins with `pk_test_`; the secret key begins with `sk_test_`.

## Set local keys

The CLI writes keys to `frontend/.env.local`. The Next.js server needs both keys for Clerk middleware and server-side page protection. Copy `CLERK_SECRET_KEY` into the repository root `.env` as well; the FastAPI backend reads the root file. The secret must stay server-side and must never use a `NEXT_PUBLIC_` name.

The root `.env` should contain:

```dotenv
CLERK_SECRET_KEY=sk_test_replace_with_your_key
CLERK_AUTHORIZED_PARTIES=http://localhost:3000
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_replace_with_your_key
```

For the Next.js dev server, create `frontend/.env.local` from `frontend/.env.local.example` and set the same Clerk key pair there. This file is read by the Next.js server and must stay out of source control; only the publishable key is sent to the browser.

`CLERK_AUTHORIZED_PARTIES` is a comma-separated list of permitted frontend origins. Add each exact origin that should be allowed to send API requests, for example `http://localhost:3000` for local development. Restart the backend and frontend after changing environment files.

## Run and manage users

Use `/sign-up` to register and `/sign-in` to log in. The API creates a Recall workspace for a new Clerk user. The avatar menu opens Clerk's account management UI.

Workspace owners and admins can invite teammates from **Settings → Members → Invite member**. Choose an email and role; Clerk sends the invitation email. When the invited person accepts and signs in, Recall adds them to the workspace and applies the invited role. Owners can invite admins; admins can invite editors and viewers. Managers can cancel pending invitations from the same page. Existing Recall members are shown in the member list.

Clerk owns authentication and invitation delivery; Recall stores workspace membership and roles in MongoDB. Invitations carry a Recall workspace reference in Clerk invitation metadata, and the API only applies it when the invitee signs in with the invited, verified email. Creating an invitation does not disable public sign-up for other addresses.

## Docker Compose

The Compose stack uses the root `.env` for both Clerk keys. Make sure `CLERK_SECRET_KEY` and `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` are set before building the frontend image; the publishable key is embedded at build time.

## Production

Use Clerk production keys, HTTPS frontend origins in `CLERK_AUTHORIZED_PARTIES`, and your production frontend origin as the authorized party. Keep the secret key in the backend secret manager. Configure any social OAuth provider in Clerk Dashboard with the production redirect information Clerk provides.
