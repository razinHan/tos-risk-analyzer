# Putting the app online (Streamlit Community Cloud, free)

The app runs on Streamlit's free hosting at an address like `https://tos-risk-analyzer.streamlit.app`.
It opens on any phone or computer. Your laptop does not need to be on.

## What you need

- A GitHub account (free): https://github.com/signup
- GitHub Desktop (free, no typing commands): https://desktop.github.com
- Your Gemini API key (the one in your `.env` file)

## 1. Put the project on GitHub (private)

1. Open GitHub Desktop and sign in.
2. **File → Add local repository…** and choose your project folder.
   It will say this is not a Git repository yet. Click **create a repository**, keep the name
   `tos-risk-analyzer`, and click **Create repository**.
3. Look at the list of files on the left **before** you publish.
   `.env` must **not** be in the list. (`.gitignore` keeps it out; if you ever see it, stop and untick it.)
   The `reports` folder **should** be in the list: those are the saved analyses the online app shows as examples.
4. Click **Publish repository**. Keep **Keep this code private** ticked. Click **Publish repository**.

## 2. Deploy

1. Go to https://share.streamlit.io and **Continue with GitHub**. Allow it to see your repositories.
2. Click **Create app** → **Deploy a public app from GitHub** (you can still make it private later).
3. Repository: `your-name/tos-analyzer` · Branch: `main` · Main file path: `app.py`.
   App URL: pick a name, for example `tos-risk-analyzer`.
4. Click **Advanced settings**:
   - Python version: **3.12**
   - Secrets: paste these two lines, with your real key and a passcode you choose:

     ```toml
     GEMINI_API_KEY = "paste-your-key-here"
     TOS_APP_PASSCODE = "choose-a-passcode"
     TOS_EMBEDDER = "hybrid"
     TOS_CHUNK_MAX_TOKENS = "150"
     TOS_TOP_K = "10"
     ```
     The last three lines are the final evaluated retrieval setting (the same as in your `.env`).
     Without them the online copy falls back to Gemini-only retrieval with 300-token passages.
5. Click **Deploy**. The first build takes a few minutes (it installs the packages in `requirements.txt`).

The key lives only in Streamlit's Secrets box. It is never in the code or on GitHub.

## 3. Who can open it

- A private GitHub repository gives a **private app** by default: only people you invite by email can open it.
  Invite people from **Share** (top right of the app) or **App settings → Sharing**.
- To let anyone with the link open it (for example for a demo), choose
  **App settings → Sharing → This app is public and searchable**.
- Either way, **new analyses need the passcode**. Saved analyses and the examples open for everyone,
  so visitors cannot use up your Gemini quota.

## 4. Things to know

- **Sleeping:** if nobody opens the app for 12 hours it goes to sleep. The next visitor sees a
  "wake up" button. It takes about a minute to start, then works normally. Open it yourself a few minutes
  before a demo.
- **Quota:** the online app uses the same free Gemini key, so the same 20 requests a day apply
  (reset 4 PM Malaysia time). One analysis takes about 6 to 10 requests, so plan on one or two new analyses
  a day. Opening saved analyses costs nothing.
- **Saved files online are temporary:** a new analysis made online is saved on Streamlit's server only until the
  app restarts or goes to sleep. Analyses you run on your laptop and push to GitHub stay for good.
- **Updating:** change the code on your laptop, then in GitHub Desktop write a short summary, click **Commit to main**
  and **Push origin**. The online app updates itself within a minute or two.
- **Phone:** the layout tightens on small screens. The sidebar (menu and settings) opens from the arrow at the top left.

## If the build fails

Open **Manage app** (bottom right of the app) to see the log. The most common causes:

- A package would not install: check that Python 3.12 was chosen in Advanced settings
  (to change it, delete the app and deploy again).
- "API key was not accepted": check the Secrets box (no spaces around the key, keep the quotes).
