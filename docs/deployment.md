# Deployment

Deploy the Next.js frontend to Vercel and the FastAPI backend to a Python ASGI host such as Render or Railway. Vercel does not run this repository's MongoDB-backed Python API as part of the Next.js deployment; use MongoDB Atlas (or another reachable hosted MongoDB service) for production.

## Vercel frontend

1. Import the repository into Vercel and set **Root Directory** to `frontend`.
2. Use the default Next.js build settings (`npm install` and `npm run build`).
3. In **Project → Settings → Environment Variables**, add these for each deployment environment:

   ```dotenv
   NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_live_...
   CLERK_SECRET_KEY=sk_live_...
   NEXT_PUBLIC_API_URL=https://<your-backend-host>/api/v1
   ```

   The Clerk publishable and secret keys must come from the same Clerk instance. Use `pk_test_...` and its matching `sk_test_...` for preview/testing deployments; use the matching live pair for production. Never prefix `CLERK_SECRET_KEY` with `NEXT_PUBLIC_`.

4. After adding or changing variables, redeploy so the build and middleware receive the new values. `NEXT_PUBLIC_API_URL` is embedded in the frontend build, so it must point to the public HTTPS backend URL, not `localhost`.
5. For Clerk production keys, use a custom domain configured in Clerk. Use Clerk development keys to test a Vercel preview URL.

## Backend host

Set these server-side variables on the Python host:

```dotenv
MONGODB_URL=mongodb+srv://<user>:<password>@<cluster>/<database>
MONGODB_DATABASE=recall
CLERK_SECRET_KEY=sk_live_...
CLERK_AUTHORIZED_PARTIES=https://<your-frontend-domain>
FRONTEND_URL=https://<your-frontend-domain>
COOKIE_SECURE=true
```

Use the same Clerk secret key as the Vercel frontend. `FRONTEND_URL` must exactly match the browser origin because FastAPI uses it for CORS. `CLERK_AUTHORIZED_PARTIES` can contain a comma-separated list of exact HTTPS origins if you need more than one. Add the production domain in Clerk's allowed origins/redirect URLs as required by the selected sign-in methods. Keep database credentials and Clerk secret keys in each host's server-side environment settings.

Create the Atlas Search index before setting `ATLAS_SEARCH_ENABLED=true`. Redis and the Compose MongoDB service are for local development; the current app does not require Redis. See [clerk-auth.md](clerk-auth.md).

## `MIDDLEWARE_INVOCATION_FAILED` on Vercel

The frontend's `middleware.ts` initializes Clerk on every matching page request. Missing Clerk keys, a publishable/secret key pair from different Clerk instances, or stale deployment variables can make middleware throw and produce Vercel's generic `500 MIDDLEWARE_INVOCATION_FAILED` page. Check that both Clerk variables are set in the Vercel environment serving that deployment, then redeploy. If it still fails, open the Vercel project's **Logs**, filter for **Routing Middleware**, and inspect the exception for the failed request. The error code by itself does not identify the underlying exception.
