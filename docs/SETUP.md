# Setup, one step at a time

Do step 1 and look at a real video before doing anything else. Button names on other websites can change a little.

**Never paste a key into a chat, a code file or `.env.example`.**

## Before you start: get it running on your computer

1. Install [Python 3.13](https://www.python.org/downloads/) and [ffmpeg](https://ffmpeg.org/download.html).
2. Download this project from GitHub: **Code > Download ZIP**, then unzip it.
3. Open a terminal in that folder and run:

```bash
pip install -r requirements.txt
```

```bash
python -m reels preview
```

This makes a free test video in the `output` folder. No account needed.

## Step 1: fal.ai (makes the pictures and clips)

1. Go to https://fal.ai and sign up.
2. Open **Billing** and add **$10**. That covers one full Reel and some redone shots. Leave automatic top-up off.
3. Open https://fal.ai/dashboard/keys and click **Create Key**. Choose the **API** permission.
4. Copy the key. It is shown only once.
5. In the project folder, copy `.env.example` to a new file named `.env`. Paste the key after `FAL_KEY=` and save.
6. Make the first real Reel:

```bash
python -m reels make
```

This first draws the 7 pictures (about $0.56) and stops. Open the link it prints and look for mistakes. To redraw pictures, for example 3 and 5:

```bash
python -m reels make NAME --redo 3,5
```

When the pictures are right, buy the clips (about $2.45):

```bash
python -m reels approve NAME
```

Watch the video. Look hard at hands, knives and whether the food changes between shots. If only the movement is wrong, keep the picture and make a new clip:

```bash
python -m reels make NAME --redo-clips 3
```

Only continue when you are happy with the quality.

## Step 2: Instagram (posts the Reels)

1. In the Instagram app, create the account for the page. In its settings, switch to a **professional account** (Creator or Business).
2. Go to https://developers.facebook.com, log in with a Facebook account and register as a developer.
3. Click **Create app** and pick the Instagram use case (manage messaging and content on Instagram).
4. In the app's menu, open **Instagram > API setup with Instagram login**.
5. Add your Instagram account. If it asks for a tester role, accept the invitation in Instagram's settings under apps and websites.
6. Click **Generate token** next to your account and allow posting. You only post to your own account, so Meta's app review is not needed.
7. In `.env`, fill in `IG_ACCESS_TOKEN`, `IG_USER_ID` (the number beside your account) and `IG_TOKEN_DATE` (today, like `2027-01-15`).
8. Test it. This posts nothing:

```bash
python -m reels check-keys
```

If it shows a different `IG_USER_ID`, use the number it shows.

Also turn on the AI label for your whole profile in the Instagram app if it is offered. The pipeline labels each Reel, not the profile.

## Step 3: post the first one yourself

```bash
python -m reels approve ethiopia-misir-wat
```

```bash
python -m reels publish
```

Open the post and check that Instagram shows **AI info**.

## Step 4: make it daily (choose one)

### A. GitHub does it (your computer can be off)

This keeps a copy of the keys in GitHub's encrypted secrets. The run writes them into a temporary `.env` and the machine is deleted afterwards.

1. In the GitHub repository, open **Settings > Secrets and variables > Actions**.
2. Under **Secrets**, add `FAL_KEY`, `IG_USER_ID` and `IG_ACCESS_TOKEN`.
3. Under **Variables**, add `IG_TOKEN_DATE`, then `REELS_ENABLED` with the value `true`. This is the on switch.
4. If you already made Reels on your computer, upload your `ledger.json` to the repository so they are not made or posted again.

It runs daily at 15:17 UTC; GitHub can start late. Each Reel needs two approvals: first the pictures (this buys the clips), then the finished video. To approve: **Actions > Daily Reel**, open the latest run, open its link, then **Run workflow > approve** with the recipe name. Change the time in `.github/workflows/daily.yml`.

The repository is currently **public**. Keys stay hidden, but anyone can see the recipes, run logs and links to unposted videos. To change that: **Settings > General > Change visibility**.

### B. Your computer does it (keys stay only in `.env`)

The computer must be on and online at that time. Use only A or B, never both.

- Mac or Linux: run `crontab -e` and add this line with your real folder:
  `17 17 * * * cd /path/to/project && python3 -m reels daily >> daily.log 2>&1`
- Windows: open **Task Scheduler > Create Basic Task > Daily > Start a program**. Program: `python`. Arguments: `-m reels daily`. Start in: the project folder.

## Every 45 days: renew the Instagram token

It stops working after 60 days. From day 45 the daily run ends with a reminder (GitHub normally emails you about failed runs).

```bash
python -m reels refresh-token
```

This updates `.env`. If you use option A, also copy the new token into the GitHub secret and change `IG_TOKEN_DATE`.
