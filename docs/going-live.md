# Going live: Neon, Cloudflare R2, Render, Vercel, Google sign-in and Instagram

Do the parts in this order; each one needs the address or key from the one before.
Nothing here costs money on the free plans.

| Part | Service | What it holds |
|---|---|---|
| Database | Neon (free Postgres, 0.5 GB) | every campaign, post, version, comment, decision |
| Files | Cloudflare R2 (10 GB free) | post images and every version of them, logos, brand fonts |
| API | Render (free web service) | FastAPI, the AI loop, the publishing scheduler |
| Website | Vercel (Hobby) | the React app |
| Staying awake | your GitHub Action | pings the API so Render doesn't sleep |

Never paste a key or password into a chat, a commit or a screenshot. They go only in the
services' own settings pages and in your `.env` files.

---

## 1. Neon: the database

1. Go to https://console.neon.tech, sign up, and press **New project**.
   Name it `vibe-studio`, pick the region closest to where Render will run (for India: **Singapore**),
   Postgres 17.
2. On the project page press **Connect**. Copy the connection string. It looks like
   `postgresql://neondb_owner:...@ep-...-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`.
   This is a secret: it contains the password.
3. Copy everything on your laptop into it (same ids, so every version and comment comes along):

   ```powershell
   cd backend
   python -m app.move_data --database "PASTE-THE-NEON-CONNECTION-STRING"
   ```

   It builds the tables first, then copies. It refuses if the Neon database already has data, so it
   can't copy twice by mistake. It also copies the Integrations page's saved logins (Bluesky, Facebook...).

## 2. Cloudflare R2: the files

1. Go to https://dash.cloudflare.com (you already have an account for the AI images) > **R2 Object Storage**.
   Cloudflare may ask for a payment method to switch R2 on; the free tier (10 GB) costs nothing.
2. **Create bucket**: name `vibe-studio-files`, location Automatic. Leave it private (no public access).
3. Note the **Account ID** shown on the R2 overview page.
4. **Manage R2 API Tokens** > **Create API token**: permission **Object Read & Write**, limited to the
   `vibe-studio-files` bucket. Press create, then copy the **Access Key ID** and **Secret Access Key**
   (the secret is shown once).
5. Copy your laptop's files into the bucket. Add these four lines to `backend/.env` for a moment:

   ```
   R2_ACCOUNT_ID=...
   R2_ACCESS_KEY_ID=...
   R2_SECRET_ACCESS_KEY=...
   R2_BUCKET=vibe-studio-files
   ```

   then run:

   ```powershell
   cd backend
   python -m app.move_data --files
   ```

   It lists each file as it goes (about 36 MB today). Afterwards take the four lines out of
   `backend/.env` again, or your laptop's uploads will go to the bucket too.

## 3. Render: the API

1. Push your branch and merge it, so `render.yaml` is on GitHub.
2. Go to https://dashboard.render.com > **New** > **Blueprint**, connect GitHub, pick this repository.
   Render reads `render.yaml` and asks for the secret values:

   | Setting | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string |
   | `CORS_ORIGINS` | leave `http://localhost:5173` for now; step 4 replaces it |
   | `PUBLIC_BASE_URL` | leave empty for now; step 3.4 fills it |
   | `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` | from part 2 |
   | `R2_BUCKET` | `vibe-studio-files` |
   | `GOOGLE_CLIENT_ID` | empty for now; part 5 fills it |
   | `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | the same values as in your `backend/.env` |

   `SECRET_KEY` is made for you (a long random value). `APP_ENV` is `production`.
3. Press **Apply**. The first build takes a few minutes. Every start runs the migrations, then the API.
4. Copy the service address (like `https://vibe-studio-api.onrender.com`). Open `<address>/health`:
   it should say ok. Then in the service's **Environment** tab set `PUBLIC_BASE_URL` to that address.
5. Point your GitHub keep-alive Action at `<address>/health`, every 10 minutes.

## 4. Vercel: the website

1. Go to https://vercel.com > **Add New** > **Project**, import this repository.
2. **Root Directory**: `frontend`. Vercel reads `frontend/vercel.json` (build command, and every page
   address served by the app, so refreshing `/dashboard` works).
3. **Environment Variables**:

   | Setting | Value |
   |---|---|
   | `VITE_API_BASE` | the Render address, no slash at the end |
   | `VITE_GOOGLE_CLIENT_ID` | empty for now; part 5 fills it |

4. **Deploy**. Copy the site address (like `https://vibe-studio.vercel.app`).
5. Back on Render, set `CORS_ORIGINS` to the Vercel address (several addresses: separate them with commas).
   Render restarts by itself.
6. Open the Vercel address and sign in with one of the copied accounts (for example `manager@demo.dev`,
   password `123456`). The quick-login buttons only show on your laptop (`npm run dev`), not on the live site.

## 5. Google sign-in

Google signs in people who already have an account with the same email. It never creates accounts.

1. Go to https://console.cloud.google.com, create a project `vibe-studio`.
2. **APIs & Services** > **OAuth consent screen** (Google Auth Platform):
   - **Branding**: app name `Vibe Studio`, your support email.
   - **Audience**: External. While it says *Testing*, only the emails you add under **Test users** can sign
     in; add yours and your teammates'. (Press **Publish app** later to let anyone in; the basic email
     scope needs no Google review.)
3. **Clients** (or Credentials) > **Create client** > type **Web application**.
   **Authorised JavaScript origins**: `http://localhost:5173` and your Vercel address.
   No redirect URI is needed. Press create and copy the **Client ID** (ends in `.apps.googleusercontent.com`).
   It isn't a secret.
4. Put the client ID in:
   - Render: `GOOGLE_CLIENT_ID`
   - Vercel: `VITE_GOOGLE_CLIENT_ID`, then **Redeploy** (Vite reads it when it builds)
   - to try it on your laptop: `GOOGLE_CLIENT_ID` in `backend/.env` and `VITE_GOOGLE_CLIENT_ID` in
     `frontend/.env`, then restart both.
5. The sign-in page now shows **Sign in with Google** under the password form. Sign in with a Google
   account whose email matches a Vibe Studio account. Another email gets "No Vibe Studio account uses ...".

## 6. Instagram: connect and post for real

Instagram posts through Meta's Instagram API with Instagram Login. No Facebook Page is needed.

1. **Make the Instagram account professional.** In the Instagram app: Settings > Account type and tools >
   Switch to professional account > Business (or Creator).
2. **Make a Meta app.** https://developers.facebook.com > My Apps > **Create app**. Pick the use case for
   managing messaging and content on **Instagram**, type Business. Name it `Vibe Studio`.
3. **Connect the account.** In the app dashboard: **Instagram** > **API setup with Instagram business login** >
   **Generate token** (or **Add account**) next to your account. Log in to Instagram and allow the
   permissions (it needs `instagram_business_basic` and `instagram_business_content_publish`).
   While the app is in development mode only accounts added here can post. If Instagram shows a tester
   invite, accept it in the Instagram app: Settings > Apps and websites > Tester invites.
4. **Copy the token.** It starts with `IG`. It lasts about 60 days; generate a new one when posts start failing
   with an expired-token error.
5. **Find the account id.** Open this in your own browser, with your token at the end:
   `https://graph.instagram.com/v24.0/me?fields=user_id,username&access_token=YOUR-TOKEN`
   The `user_id` number is the **Instagram account id**.
6. **Let Instagram reach the images.** Instagram downloads each post's image from the API, so the API must have a
   public address:
   - on the live site: `PUBLIC_BASE_URL` on Render is already the Render address (part 3.4);
   - on your laptop: run `ngrok http 8000`, put the `https://...ngrok-free.app` address in `PUBLIC_BASE_URL`
     in `backend/.env`, restart the API.
7. **Fill in Vibe Studio.** As the Manager: Integrations > Instagram > manage. Paste the account id and the token,
   then **save** > **test connection** (it should say "Signed in to Instagram as @...") > **send test post**
   (a brand-colour square appears on the account, with a link to it).
8. **Publish a post.** Open an approved Instagram post that has an image (Instagram has no text-only posts),
   choose publish now or schedule it, and tick Instagram. The image is turned into a JPEG and padded to a shape
   Instagram accepts, if needed.

Limits to know: about 100 posts a day per account through the API, 2,200 characters, up to 30 hashtags
(our brand rules keep 3).

## If something doesn't work

| What you see | Why, and what to do |
|---|---|
| The website says it can't reach the API | `VITE_API_BASE` on Vercel is wrong, or `CORS_ORIGINS` on Render doesn't have the exact Vercel address (https, no slash). |
| Refreshing a page on Vercel gives 404 | Vercel isn't using `frontend` as the root directory, so it missed `vercel.json`. |
| Render's log says `SECRET_KEY is the development default` | `SECRET_KEY` was removed; set it to any random text of 32+ characters. |
| Images, logos or fonts missing on the live site | The R2 settings on Render are incomplete, or `move_data --files` wasn't run. |
| The Google button doesn't appear | `VITE_GOOGLE_CLIENT_ID` was added after the last Vercel build: redeploy. |
| Google says the origin isn't allowed | Add the exact site address to **Authorised JavaScript origins** (it can take a few minutes). |
| Instagram: "couldn't fetch the image" | `PUBLIC_BASE_URL` doesn't reach the API from the internet (check `<address>/health` from your phone). |
