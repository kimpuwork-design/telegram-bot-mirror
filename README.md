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
   | `MAX_CONCURRENT` | `3` |
   | `DAILY_MAX_DOWNLOADS` | `10` (တစ်ဦးချင်း တစ်နေ့ အများဆုံး ဒေါင်းလုဒ် အရေအတွက်) |
   | `DAILY_MAX_MB` | `500` (တစ်ဦးချင်း တစ်နေ့ အများဆုံး ဆိုဒ် — ဖိုင်ကြီးတွေရင် မြှင့်ပါ) |
   | `QUOTA_FILE` | `quota.json` (ကန့်သတ်ချက် မှတ်တမ်း ဖိုင်) |
   | `OWNER_ID` | သင့် Telegram user ID (`/keimah` admin panel ကို ဒီသူပဲ သုံးနိုင်မယ်) |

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
   - `DAILY_MAX_MB` = `5000` (မဟုတ်ရင် ဖိုင်ကြီးတစ်ခုတည်းနဲ့ နေ့စဉ် ကန့်သတ်ချက် ပြည့်သွားမယ်)
4. Bot ပြန် deploy လုပ်ပါ။ Logs မှာ `starting as @your_bot via http://…` ဆိုတာ မြင်ရင်
   အဆင်ပြေပြီ — ဖိုင် ၂ GB အထိ ဆွဲ/ပို့နိုင်ပြီ။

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
