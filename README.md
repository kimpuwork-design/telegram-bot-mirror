# Telegram File / Video Downloader Bot

လင့်တစ်ခုပို့လိုက်ရုံနဲ့ ဗီဒီယို၊ အသံ ဒါမှမဟုတ် ဖိုင်ကို ပြန်ပို့ပေးတဲ့ Telegram bot။
[yt-dlp](https://github.com/yt-dlp/yt-dlp) နဲ့ [gallery-dl](https://github.com/mikf/gallery-dl) ကို
အသုံးပြုထားတာမို့ YouTube, TikTok, Facebook, Instagram, X, Vimeo, Pinterest, Threads, Bluesky,
Reddit, Tumblr, Pixiv, DeviantArt, Flickr, Imgur, SoundCloud စတဲ့ ဆိုဒ်တွေ အများစုကို
ထောက်ပံ့ပါတယ်။ Google Drive နဲ့ Dropbox ရဲ့ share link တွေကိုလည်း တိုက်ရိုက်ဖိုင်လင့်အဖြစ်
ပြောင်းပေးတယ်။

## လုပ်ဆောင်နိုင်တာများ

- ဗီဒီယိုလင့် → ဗီဒီယို (ဖုန်းမှာ stream ကြည့်နိုင်တဲ့ mp4) ဒါမှမဟုတ် MP3
- တိုက်ရိုက်ဖိုင်လင့် (pdf, zip, apk, jpg, mp4 …) → ဖိုင်အတိုင်း
- ဖိုင် ၂ GB အထိ ဒေါင်းလုဒ်/ပို့နိုင်တယ် (`BOT_API_URL` နဲ့ ကိုယ်ပိုင် Bot API server
  ချိတ်ထားရင် — မချိတ်ထားရင် ၅၀ MB အထိ)
- ကန့်သတ်ဆိုဒ်ထက်ကြီးရင် အရည်အသွေးကို အလိုအလျောက် လျှော့ပြီး ထပ်ကြိုးစားပေးတယ်
- ဒေါင်းလုဒ် တိုးတက်မှုကို chat ထဲမှာ တိုက်ရိုက် ပြပေးတယ်
- Telegram ကနေ ပို့ထားတဲ့ / forward လုပ်ထားတဲ့ ဗီဒီယို၊ ဖိုင်၊ အသံ၊ ဓာတ်ပုံတွေကို
  bot ဆီ ပို့လိုက်ရင် "Forwarded from" မပါတဲ့ မိတ္တူအသစ်အဖြစ် ပြန်ပို့ပေးတယ်
  (Bot API limit အတိုင်း — မူလ ၂၀ MB၊ local Bot API နဲ့ ၂ GB အထိ)။
  Private group တွေထဲမှာတော့ ဖိုင်ကို reply လုပ်ပြီး `/save` ပို့ရင် သိမ်းပေးတယ်
  (bot ကို အဖွဲ့ထဲ ထည့်ထားရမယ်)။

## Railway ပေါ် တင်နည်း (ဖုန်းကနေ လုပ်နိုင်တယ်)

1. Telegram မှာ **@BotFather** ကို ဖွင့်ပြီး `/newbot` ပို့ကာ bot အမည်နဲ့ username ပေးပါ။
   ရလာတဲ့ **token** ကို မှတ်ထားပါ။
2. ဒီ folder ကို GitHub repository တစ်ခုအဖြစ် တင်ပါ (ဖုန်းပေါ်က GitHub app နဲ့ ရပါတယ်)။
3. [railway.app](https://railway.app) မှာ GitHub နဲ့ ဝင်ပြီး **New Project → Deploy from GitHub repo**
   ကို ရွေးကာ ဒီ repository ကို ချိတ်ပါ။ Railway က `Dockerfile` ကို အလိုအလျောက် သိပါတယ်
   (ffmpeg ပါ တပ်ဆင်ပြီးသား)။
4. Service ရဲ့ **Variables** မှာ ဒါတွေ ထည့်ပါ။

   | Key | Value |
   | --- | --- |
   | `BOT_TOKEN` | BotFather က ပေးတဲ့ token |
   | `BOT_API_URL` | ရွေးချယ်ခွင့် — ကိုယ်ပိုင် Bot API server URL (၂ GB အတွက်)၊ မထည့်ရင် cloud API |
   | `MAX_UPLOAD_MB` | `49` (cloud API) သို့မဟုတ် `1900` (`BOT_API_URL` ရှိရင်) |
   | `MAX_CONCURRENT` | `0` (စတင်ချိန် RAM အလိုက် ၁ မှ ၆ ခုအထိ အလိုအလျောက် သတ်မှတ်မယ်။ ကိုယ်တိုင် ကန့်သတ်လိုရင် သုညထက်ကြီးတဲ့ အရေအတွက် ထည့်ပါ) |
   | `DAILY_MAX_DOWNLOADS` | `10` (Free plan ရဲ့ တစ်လ အများဆုံး ဒေါင်းလုဒ် အရေအတွက် မူလတန်ဖိုး — ပိုင်ရှင်က `/setpremium free limit` နဲ့ ပြင်နိုင်တယ်) |
   | `QUOTA_FILE` | `quota.json` (ကန့်သတ်ချက် မှတ်တမ်း ဖိုင်) |
   | `STATE_DIR` | မှတ်တမ်းဖိုင်တွေ သိမ်းမယ့် folder (Docker volume ချိတ်ရင် `/data`) — မထည့်ရင် ကုဒ်ဘေးမှာပဲ |
   | `OWNER_ID` | သင့် Telegram user ID (`/keimah` admin panel ကို ဒီသူပဲ သုံးနိုင်မယ်) |
   | `ADMIN_PASSWORD` | ရွေးချယ်ခွင့် — Web Admin Panel ရဲ့ password (မထည့်ရင် web panel ပိတ်ထားမယ်) |
   | `PORT` | `8080` — Web Admin Panel ရဲ့ port (Railway က public domain နဲ့ ချိတ်တဲ့ port) |
   | `RAILWAY_API_TOKEN` | ရွေးချယ်ခွင့် — Admin Panel မှာ Railway credit balance ပြရန် Railway Account/Workspace token (railway.com/account/tokens) |
   | `RAILWAY_WORKSPACE_ID` | ရွေးချယ်ခွင့် — workspace id (မထည့်ရင် token ရဲ့ project ကနေ အလိုအလျောက် ရှာမယ်) |

5. Deploy ပြီးရင် Railway ရဲ့ **Logs** မှာ `starting as @your_bot` လို့ ပေါ်ရင် အဆင်ပြေပါပြီ။
   Telegram မှာ bot ကို ဖွင့်ပြီး လင့်တစ်ခု ပို့ကြည့်ပါ။

## ကိုယ်ပိုင် ကွန်ပျူတာ / VPS မှာ run ချင်ရင်

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# ffmpeg ကို အရင် သွင်းထားရမယ်:  sudo apt install ffmpeg
# (aria2c ရှိရင် direct file လင့်တွေကို ပိုမြန်အောင် အလိုအလျောက် သုံးမယ်:  sudo apt install aria2)
cp .env.example .env      # BOT_TOKEN ကို ထည့်ပါ
export $(grep -v '^#' .env | xargs)
python bot.py
```

Docker ရှိရင် ပိုလွယ်တယ် —

```bash
cp .env.example .env      # BOT_TOKEN, OWNER_ID ထည့်ပါ
docker compose up -d --build
```

မှတ်တမ်းဖိုင်တွေ (`quota.json`, `stats.json`, `bans.json`, `tg_sessions.json`,
`cookies.txt`) က `botdata` volume ထဲမှာ (`STATE_DIR=/data`) သိမ်းတယ်၊ container
restart/redeploy လုပ်ရင်လည်း မပျက်ဘူး။

## Oracle Cloud Always Free ပေါ် တင်နည်း (အခမဲ့ အမြဲ)

Oracle က ARM 2 core / 12 GB RAM / 200 GB disk / 10 TB egress ကို အခမဲ့အမြဲ ပေးတယ်။
User များများ တစ်ပြိုင်နက် ဒေါင်းလုဒ်ဆွဲဖို့ အကောင်းဆုံးပါ။

1. [signup.oraclecloud.com](https://signup.oraclecloud.com) မှာ Visa/Master (prepaid/virtual
   မဟုတ်) နဲ့ အကောင့်ဖွင့်ပါ။ **Home region** ကို Singapore ရွေးပါ။
2. Console → **Compute → Instances → Create instance**
   - Image: **Ubuntu 24.04**
   - Shape: **VM.Standard.A1.Flex** — 2 OCPU, 12 GB RAM
   - Boot volume: 50 GB → SSH key ထည့် → **Create**
   - ARM capacity မရရင် ("Out of host capacity") နောက်မှ ထပ်စမ်းပါ။
3. Instance ထဲမှာ (Cloud Shell / SSH နဲ့) —

   ```bash
   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
   sudo mkswap /swapfile && sudo swapon /swapfile
   echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
   sudo usermod -aG docker $USER
   git clone https://github.com/kimpuwork-design/telegram-bot-mirror.git bot
   cd bot && cp .env.example .env     # BOT_TOKEN, OWNER_ID ထည့်ပါ
   docker compose up -d --build
   ```

4. Logs စစ်ရန် — `docker compose logs -f bot` (`Start polling` ပေါ်ရမယ်)။
   `docker-compose.yml` ထဲက `keepalive` service က Oracle ရဲ့ 7 ရက်အတွင်း idle
   ပြန်သိမ်းတာကို မခံရအောင် CPU ကို အနည်းငယ် သုံးထားတယ်။
5. Bot token တစ်ခုတည်းကို poller နှစ်ခု တစ်ချိန်တည်း မမောင်းရ — ရွှေ့ပြီးရင်
   Railway service ကို ရပ်ပါ။

## ClawCloud Run ပေါ် တင်နည်း (ကတ်မလိုပဲ တစ်လ $5 credit အခမဲ့)

1. [run.claw.cloud](https://run.claw.cloud) → **Get Started For Free** → GitHub နဲ့ ဝင်ပါ
   (account က ၁၈၀ ရက်ကျော်ရင် တစ်လ $5 credit အမြဲ ရမယ်)။
2. **App Launchpad** → public GitHub repo `kimpuwork-design/telegram-bot-mirror`
   (Dockerfile) ကို ရွေး → region **Singapore** → **0.5 vCPU / 1 GB** →
   env: `BOT_TOKEN`, `OWNER_ID`, `STATE_DIR=/data`, `MAX_CONCURRENT=0` →
   volume 1 GB ကို `/data` မှာ mount → Deploy။
3. Logs မှာ `Start polling` ပေါ်ရင် အဆင်ပြေပြီ။ RAM 1 GB ပဲ ရလို့ လူများကြီး
   တစ်ပြိုင်နက် ဆွဲရင် Oracle လောက် မခံနိုင်ပါ။

## ၂ GB အထိ ဖိုင်ကြီးတွေ လိုရင်

Telegram ရဲ့ cloud Bot API က upload ကို ၅၀ MB၊ getFile download ကို ၂၀ MB ပဲ ပေးတယ်။
ကိုယ်ပိုင် **Local Bot API server** (`telegram-bot-api`) တစ်ခု တင်ပြီး `BOT_API_URL` ချိတ်ရင်
ဖိုင် **၂၀၀၀ MB (၂ GB) အထိ** upload ရော download ရော ရသွားတယ်။

1. [my.telegram.org](https://my.telegram.org) → API development tools မှာ `api_id` နဲ့
   `api_hash` ယူပါ။
2. Railway (သို့မဟုတ် VPS) မှာ `telegram-bot-api` ကို တင်ပါ — ဥပမာ Docker image
   `aiogram/telegram-bot-api` ကို `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`,
   `TELEGRAM_LOCAL=0` variable တွေနဲ့ run ပါ။ ဖိုင်သိမ်းဖို့ disk (volume) လိုတယ်။
3. ဒီ bot service ရဲ့ variable တွေမှာ —
   - `BOT_API_URL` = `http://<server host>:8081` (Railway private network ဆိုရင်
     `http://<service>.railway.internal:8081`)
   - `MAX_UPLOAD_MB` = `1900`
   (ဆိုဒ် ကန့်သတ်ချက် မရှိတော့သလို့ ဖိုင်ကြီးတွေအတွက် ထပ်မြှင့်စရာ မလိုပါ)
4. Bot ပြန် deploy လုပ်ပါ။ Logs မှာ `starting as @your_bot via http://…` ဆိုတာ မြင်ရင်
   အဆင်ပြေပြီ — ဖိုင် ၂ GB အထိ ဆွဲ/ပို့နိုင်ပြီ။

## Web Admin Panel (browser ကနေ ကြည့်/ပြင်ရန်)

Bot command တွေအပြင် browser ကနေ သုံးနိုင်တဲ့ web panel လည်း ပါတယ်။

1. Service ရဲ့ **Variables** မှာ `ADMIN_PASSWORD` (ဥပမာ ရှည်တဲ့ စကားဝှက်) ထည့်ပါ။
2. Railway ရဲ့ **Settings → Networking → Generate Domain** မှာ port `8080`
   (သို့မဟုတ် `PORT` သတ်မှတ်ထားတဲ့ port) ကို ရွေးပြီး domain ဖွင့်ပါ။
3. ရလာတဲ့ `https://…up.railway.app/` ကို browser နဲ့ ဖွင့်ပါ။ username ဘာမဆို၊
   password က `ADMIN_PASSWORD` ထည့်ရပါမယ်။

Telegram ထဲကနေ mini app အဖြစ်လည်း ဖွင့်နိုင်ပါတယ် — ပိုင်ရှင်က `/keimah` ပို့ရင်
"📊 Admin Panel ဖွင့်ရန်" ခလုတ် ပေါ်လာပြီး နှိပ်လိုက်ရင် Telegram ထဲမှာ panel ပွင့်လာမယ်
(Railway domain ရှိရင် `RAILWAY_PUBLIC_DOMAIN` ကို အလိုအလျောက် သုံးမယ်၊ တခြား host ဆိုရင်
`PUBLIC_URL=https://your.domain` ကို variable ထည့်ပါ)။ ခလုတ်က ပိုင်ရှင်ဆီပဲ ပို့တဲ့ လင့်ထဲမှာ
ခေါ်သွားပြီး တစ်ခါဖွင့်ပြီးရင် ၃၀ ရက်စာ cookie နဲ့ ပြန်မဝင်ရပါဘူး။

ပါဝင်တာတွေ — စုစုပေါင်း ဒေါင်းလုဒ်/သုံးစွဲသူ/မှတ်ဉာဏ်နဲ့ အခု လုပ်နေတဲ့ ဒေါင်းလုဒ်များ (live)၊
၇ ရက်တိုးတက်မှု ဂရပ်၊ platform အလိုက် စာရင်း၊ ငွေဝင်မှုနဲ့ နောက်ဆုံး ငွေပေးချေမှုများ (user id နဲ့
စစ်ထုတ်နိုင်ခြင်း၊ CSV သိမ်းနိုင်ခြင်း)၊ စောင့်နေတဲ့ ငွေပေးချေမှုကို ✅ အတည်ပြု / ❌ ပယ်၊
သုံးစွဲသူ ရှာပြီး subscription ပေး/ဖျက်၊ ban/unban၊ subscriber စာရင်း၊ ပရိုမိုကုဒ်
ထည့်/ဖျက်/သုံးမှုစာရင်း၊ Free/Premium/VIP ဈေးနှုန်း၊ ရက်၊ တစ်လ ကန့်သတ်ချက်၊
ငွေလွှဲအကောင့်နဲ့ platform ရွေးချယ်မှု ပြင်ခြင်း။ `ADMIN_PASSWORD` မထည့်ရင် web panel
လုံးဝ ပိတ်ထားပြီး port မဖွင့်ပါဘူး။

## ကိုယ်ပိုင် Telegram account နဲ့ private / paid ချန်နယ် ဒေါင်းလုဒ်

`t.me/c/…` လင့်တွေကို ဘော့တစ်ခုတည်းနဲ့ ဖတ်လို့မရပါဘူး (ဘော့ ထဲမှာ မရှိတဲ့ ချန်နယ်ကို
မမြင်နိုင်လို့ပါ)။ ကိုယ်ပိုင် account နဲ့ ချိတ်ထားရင် ငွေပေးဝင်ထားတဲ့ ချန်နယ်/ဂရုပ်
ဗီဒီယိုတွေကိုပါ ဒေါင်းလုဒ်လုပ်ပေးနိုင်ပါတယ်။

1. Bot မှာ `/tglogin` ပို့ပါ။
2. [my.telegram.org](https://my.telegram.org) → API development tools မှာ `api_id` နဲ့
   `api_hash` ယူပြီး ပို့ပါ (Railway မှာ `TG_API_ID`, `TG_API_HASH` ထည့်ထားရင်တော့
   မေးမှာမဟုတ်ဘူး)။
3. ဖုန်းနံပါတ် (နိုင်ငံကုဒ်ပါ)၊ Telegram က ပို့လာတဲ့ code နဲ့ 2FA password (ရှိရင်) ကို
   တစ်ဆင့်ချင်း ပို့ပါ။
4. ပြီးရင် `t.me/c/…` လင့် ပို့လိုက်ရုံပါပဲ — account နဲ့ ဖတ်ပြီး ဘော့က ပြန်ပို့ပေးမယ်။
   ဖိုင် ၄၉ MB ကျော်ရင် ၂၀ MB အပိုင်းတွေခွဲပို့ပါတယ်။
5. ဖြုတ်ချင်ရင် `/tglogout`။

Session က `tg_sessions.json` မှာ သိမ်းထားတယ် (`.gitignore` မှာ ပိတ်ထားပြီး)။
Railway ပေါ်မှာ redeploy လုပ်တိုင်း container disk အသစ်ဖြစ်တာမို့ `/tglogin`
ပြန်လုပ်ရနိုင်ပါတယ်။

## သတိထားရန်

- **Cloud Bot API (default) က ဖိုင် ၅၀ MB အထက်ကို လက်မခံပါ။** ပိုကြီးတဲ့ ဖိုင်တွေအတွက်
  အပေါ်ကအတိုင်း `BOT_API_URL` နဲ့ ကိုယ်ပိုင် Bot API server ချိတ်ပါ (၂ GB အထိ)။
- Telegram ကနေ ပို့ထားတဲ့ ဖိုင်ကို bot က ဆွဲယူရင် cloud API နဲ့ဆိုရင် **၂၀ MB အထိပဲ**
  ရပါတယ် (`BOT_API_URL` ရှိရင် ၂ GB အထိ)။ ပိုကြီးတဲ့ ဗီဒီယိုတွေအတွက် လင့်အနေနဲ့ ပို့ပါ။
  အဖွဲ့ထဲမှာ bot က ဖိုင်တွေကို မြင်ရဖို့ @BotFather မှာ `/setprivacy` → Disable
  လုပ်ထားဖို့ လိုပါတယ် (ဒါမှမဟုတ် bot ကို အဖွဲ့ရဲ့ admin လုပ်ပါ)။
- YouTube က "Sign in to confirm you're not a bot" လို့ တောင်းခံတာမျိုးရှိရင် ဘော့က IPv6၊
  player client အမျိုးမျိုးနဲ့ cookie မပါဘဲ အလိုအလျောက် ထပ်စမ်းပါတယ်
  (Railway မှာ Outbound IPv6 ဖွင့်ထားရမယ်)။ Dockerfile မှာ deno နဲ့ yt-dlp-ejs ကို
  အလိုအလျောက် တပ်ဆင်ထားပြီးသားပါ။ လိုအပ်ရင်သာ cookies.txt ကို `/setcookies`
  နဲ့ ထည့်နိုင်ပါတယ်။
- Cookie လိုတဲ့ တခြား platform (TikTok, Instagram, Facebook, X, Threads …) တွေအတွက်လည်း
  ဘော့က cookie မပါဘဲ browser အလားတူ (TLS fingerprint + headers) နဲ့ အလိုအလျောက်
  ထပ်စမ်းပါတယ် (curl_cffi နဲ့ gallery-dl ရဲ့ browser emulation ကို သုံးပြီး)။
  ဒါကြောင့် cookies.txt မထည့်ဘဲ လွတ်လွတ်လပ်လပ် ဒေါင်းလုဒ်လုပ်နိုင်ပါတယ်။
  ပုဂ္ဂလိက/လော့ဂ်အင် လိုတဲ့ content တွေမှာသာ cookies သို့ /tglogin ကို သုံးပါ။
- ပုဂ္ဂလိက၊ လော့ဂ်အင် လိုတဲ့၊ ဒါမှမဟုတ် ငွေပေးရတဲ့ content တွေအတွက် `/tglogin` နဲ့
  ကိုယ်ပိုင် account ချိတ်ထားရင် ရပါတယ်။ မချိတ်ထားရင် bot က အဖွဲ့ဝင်ဖြစ်တဲ့
  ချန်နယ်/ဂရုပ်တွေနဲ့ တိုက်ရိုက် ဖိုင်လင့်တွေပဲ ရပါတယ်။
- ကိုယ်ပိုင်မဟုတ်တဲ့ content ကို ဒေါင်းလုဒ် လုပ်တာက သက်ဆိုင်ရာ ဆိုဒ်ရဲ့ စည်းမျဉ်းနဲ့
  မူပိုင်ခွင့် ဥပဒေတွေနဲ့ ညီဖို့ ကိုယ်တိုင် တာဝန်ရှိပါတယ်။
- `cookies.txt` လို ဖိုင်တွေကို repository ထဲ မတင်ပါနဲ့ (`.gitignore` မှာ ပိတ်ထားပြီး)။
  လိုအပ်ရင် Railway မှာ `COOKIES_FILE` variable နဲ့ ချိတ်ပါ။
