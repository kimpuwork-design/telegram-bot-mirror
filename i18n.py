"""User-facing text in Myanmar ("my") and English ("en")."""

from __future__ import annotations

LANGS = ("my", "en")
DEFAULT = "my"

_STRINGS: dict[str, dict[str, str]] = {
    "help": {
        "my": (
            "<b>📥 လင့်ပို့ရုံနဲ့ ဒေါင်းလုဒ်ရမယ်</b>\n\n"
            "• ဗီဒီယို/ပိုစ့် — YouTube, TikTok, Facebook, Instagram, X, Pinterest, Threads, Reddit …\n"
            "• ဖိုင်လင့် — mp4, mp3, pdf, zip, apk · Google Drive, Dropbox\n"
            "• Playlist — ပထမ ၁၀ ပုဒ်၊ တစ်ပုဒ်ချင်း သို့ အားလုံး\n"
            "• Telegram မှ ဗီဒီယို/ဖိုင် — ပို့ရုံနဲ့ ပြန်ပို့မယ် (အဖွဲ့မှာ /save)\n"
            "• Private ချန်နယ် — /tglogin နဲ့ ချိတ်ပါ\n\n"
            "🎬 360p / 720p / 1080p / Best · 🎵 MP3 · 🎧 M4A · 🎼 FLAC · 📝 စာတန်းထိုး\n"
            "⚙️ /settings — platform အလိုက် မူလအရည်အသွေး\n"
            "👑 /premium — Premium/VIP · 🤝 /invite — မိတ်ဆက်လင့်\n"
            "🎁 /redeem — လက်ဆောင် Premium/VIP ကုဒ်\n"
            "⚠️ ဖိုင်အများဆုံး {upload_limit} "
            "(ကြီးရင် အရည်အသွေး အလိုအလျောက် လျှော့မယ်)"
        ),
        "en": (
            "<b>📥 Send a link to download</b>\n\n"
            "• Video/posts — YouTube, TikTok, Facebook, Instagram, X, Pinterest, Threads, Reddit …\n"
            "• File links — mp4, mp3, pdf, zip, apk · Google Drive, Dropbox\n"
            "• Playlist — first 10 items, one or all\n"
            "• Telegram videos/files — forward here (in groups: /save)\n"
            "• Private channels — link your account with /tglogin\n\n"
            "🎬 360p / 720p / 1080p / Best · 🎵 MP3 · 🎧 M4A · 🎼 FLAC · 📝 Subtitles\n"
            "⚙️ /settings — default quality per platform\n"
            "👑 /premium — Premium/VIP · 🤝 /invite — invite link\n"
            "🎁 /redeem — gift Premium/VIP code\n"
            "⚠️ Up to {upload_limit} per file "
            "(bigger files retry at a lower quality automatically)"
        ),
    },
    "choose_lang": {
        "my": "ဘာသာစကား ရွေးပါ\nChoose your language:",
        "en": "ဘာသာစကား ရွေးပါ\nChoose your language:",
    },
    "lang_saved": {
        "my": "ဘာသာစကား သိမ်းပြီးပါပြီ",
        "en": "Language saved",
    },
    "need_link": {
        "my": "လင့် မတွေ့ပါဘူး။ ဒေါင်းလုဒ် လုပ်ချင်တဲ့ လင့်ကို ပို့ပေးပါ။\n/help မှာ အသေးစိတ် ကြည့်နိုင်တယ်။",
        "en": "No link found. Send the link you want to download.\n/help shows how it works.",
    },
    "status_checking": {
        "my": "🔎 <b>လင့်ကို စစ်ဆေးနေတယ်…</b>",
        "en": "🔎 <b>Checking the link…</b>",
    },
    "probe_failed": {
        "my": (
            "❌ <b>ဒီလင့်ကို ဖတ်လို့ မရပါဘူး</b>\n\n"
            "ဗီဒီယိုလင့် ဒါမှမဟုတ် တိုက်ရိုက် ဖိုင်လင့် ဖြစ်ရပါမယ်။\n"
            "ပုဂ္ဂလိက ချန်နယ်ဆိုရင် /tglogin နဲ့ account ချိတ်ထားပါ။"
        ),
        "en": (
            "❌ <b>Could not read this link</b>\n\n"
            "It must be a video link or a direct file link.\n"
            "For private channels, link your account with /tglogin."
        ),
    },
    "probe_youtube_signin": {
        "my": (
            "🤖 <b>YouTube က ခဏတာ အတည်ပြုချက် တောင်းနေတယ်</b>\n\n"
            "ဘော့က IPv6 နဲ့ player client အမျိုးမျိုးကို အလိုအလျောက် ပြောင်းပြီး "
            "ထပ်စမ်းပေးထားပါတယ် (cookie မလိုပါ)။ ခဏနေပြီး လင့်ကို ပြန်ပို့ကြည့်ပါ။"
        ),
        "en": (
            "🤖 <b>YouTube asked to confirm you're not a bot</b>\n\n"
            "The bot already retried automatically over IPv6 and with other player "
            "clients (no cookies needed). Please send the link again in a little while."
        ),
    },
    "probe_error": {
        "my": "⚠️ လင့်ကို စစ်လို့ မရဖြစ်နေတယ်။ ခဏနေပြီး ပြန်ကြိုးစားပါ။",
        "en": "⚠️ Could not check the link. Please try again in a moment.",
    },
    "playlist_count": {
        "my": "🎞 ပုဒ်ရေ {total} ခု",
        "en": "🎞 {total} items",
    },
    "playlist_partial": {
        "my": " — ပထမ {shown} ပုဒ် ပြထားတယ်။",
        "en": " — showing the first {shown}.",
    },
    "playlist_pick": {
        "my": "တစ်ပုဒ်ချင်း ဒါမှမဟုတ် အားလုံးကို ရွေးနိုင်ပါတယ်။",
        "en": "Pick one item or download them all.",
    },
    "playlist_page": {
        "my": "🎞 ပုဒ်ရေ {total} ခု — စာမျက်နှာ {page}/{pages}",
        "en": "🎞 {total} items — page {page}/{pages}",
    },
    "playlist_next": {
        "my": "➡️ နောက်ထပ် ၁၀ ပုဒ်",
        "en": "➡️ Next 10",
    },
    "playlist_prev": {
        "my": "⬅️ ရှေ့သို့",
        "en": "⬅️ Previous",
    },
    "playlist_all_button": {
        "my": "⬇️ အားလုံး ({total} ပုဒ်)",
        "en": "⬇️ All ({total})",
    },
    "playlist_mp3_button": {
        "my": "🎵 အားလုံး MP3",
        "en": "🎵 All as MP3",
    },
    "playlist_selected_button": {
        "my": "⬇️ ရွေးထားတာ ({count})",
        "en": "⬇️ Selected ({count})",
    },
    "playlist_selected_mp3_button": {
        "my": "🎵 ရွေးထားတာ MP3",
        "en": "🎵 Selected as MP3",
    },
    "nothing_selected": {
        "my": "ဘာမှ မရွေးရသေးပါဘူး။",
        "en": "Nothing selected yet.",
    },
    "too_long": {
        "my": "🎬 ဒီဗီဒီယိုက နှစ်နာရီထက် ရှည်နေတယ်။ ဒီဗော့နဲ့ ဒေါင်းလုဒ် မလုပ်ပေးနိုင်ပါဘူး။",
        "en": "🎬 This video is longer than two hours. The bot cannot download it.",
    },
    "limit_line": {
        "my": "ဖိုင်အများဆုံး {limit} အထိ ပို့နိုင်တယ်။",
        "en": "Up to {limit} per file.",
    },
    "ask_format": {
        "my": "ဘယ်ပုံစံ လိုချင်လဲ?",
        "en": "What would you like?",
    },
    "button_best": {
        "my": "🎬 Best (အကောင်းဆုံး)",
        "en": "🎬 Best quality",
    },
    "button_video": {
        "my": "🎬 ဗီဒီယို ဒေါင်းလုဒ်",
        "en": "🎬 Download video",
    },
    "button_file": {
        "my": "📄 ဖိုင် ဒေါင်းလုဒ်",
        "en": "📄 Download file",
    },
    "button_audio": {
        "my": "🎵 MP3 သာ (အသံ)",
        "en": "🎵 MP3 (audio only)",
    },
    "button_audio_m4a": {
        "my": "🎧 M4A",
        "en": "🎧 M4A",
    },
    "button_audio_flac": {
        "my": "🎼 FLAC",
        "en": "🎼 FLAC",
    },
    "flac_used": {
        "my": "🎼 FLAC (lossless) — အသံ မပျက်ဘဲ သိမ်းထားပါတယ်",
        "en": "🎼 FLAC (lossless)",
    },
    "button_subs": {
        "my": "📝 {lang} စာတန်းထိုး",
        "en": "📝 {lang} subtitles",
    },
    "subtitle_lang_my": {
        "my": "မြန်မာ",
        "en": "Myanmar",
    },
    "subtitle_lang_en": {
        "my": "English",
        "en": "English",
    },
    "caption_subs": {
        "my": "📝 <b>{lang} စာတန်းထိုး</b>",
        "en": "📝 <b>{lang} subtitles</b>",
    },
    "subtitle_prompt": {
        "my": "📝 <b>စာတန်းထိုးကို ဘယ်လို ပို့ပေးရမလဲ?</b>",
        "en": "📝 <b>How should the subtitle be delivered?</b>",
    },
    "button_subs_file": {
        "my": "📄 ဖိုင်နဲ့ပဲ",
        "en": "📄 As a file",
    },
    "button_subs_burn": {
        "my": "🎬 ဗီဒီယိုထဲ ထည့်မယ်",
        "en": "🎬 Burn into video",
    },
    "button_trim": {
        "my": "✂️ အပိုင်းဖြတ်",
        "en": "✂️ Cut a part",
    },
    "button_thumbnail": {
        "my": "🖼 ပြခန်းပုံ",
        "en": "🖼 Thumbnail",
    },
    "button_compress": {
        "my": "🗜️ ဆိုဒ်လျှော့",
        "en": "🗜️ Compress",
    },
    "button_details": {
        "my": "ℹ️ အသေးစိတ်",
        "en": "ℹ️ Details",
    },
    "details_header": {
        "my": "ℹ️ <b>ဗီဒီယို အသေးစိတ်</b>",
        "en": "ℹ️ <b>Video details</b>",
    },
    "details_title": {
        "my": "📺 <b>ခေါင်းစဉ်</b>\n{title}",
        "en": "📺 <b>Title</b>\n{title}",
    },
    "details_channel": {
        "my": "👤 <b>ချန်နယ်</b> — {channel}",
        "en": "👤 <b>Channel</b> — {channel}",
    },
    "details_duration": {
        "my": "⏱ <b>ကြာချိန်</b> — {duration}",
        "en": "⏱ <b>Duration</b> — {duration}",
    },
    "details_views": {
        "my": "👁 <b>ကြည့်ရှုသူ</b> — {views}",
        "en": "👁 <b>Views</b> — {views}",
    },
    "details_quality_header": {
        "my": "🎞 <b>ရနိုင်တဲ့ အရည်အသွေးနဲ့ ခန့်မှန်းဆိုဒ်</b>",
        "en": "🎞 <b>Available quality and estimated size</b>",
    },
    "details_quality_line": {
        "my": "• {height}p — {size}",
        "en": "• {height}p — {size}",
    },
    "details_size_line": {
        "my": "• ခန့်မှန်းဆိုဒ် {size}",
        "en": "• Estimated size {size}",
    },
    "details_no_quality": {
        "my": "• အရည်အသွေး အချက်အလက် မရပါ",
        "en": "• Quality details not available",
    },
    "details_unknown": {
        "my": "မသိရ",
        "en": "unknown",
    },
    "details_error": {
        "my": "ℹ️ အသေးစိတ် ကြည့်လို့ မရပါ။",
        "en": "ℹ️ Could not read the details.",
    },
    "done_compressed": {
        "my": "✅ <b>ပြီးပါပြီ</b> — မူလ {original} → ဆိုဒ်လျှော့ပြီး {size}",
        "en": "✅ <b>Done</b> — was {original} → compressed to {size}",
    },
    "forward_button": {
        "my": "📤 ပို့မယ်",
        "en": "📤 Send to…",
    },
    "forward_prompt": {
        "my": (
            "📤 <b>ဘယ်ချတ်ကို ပို့မလဲ?</b>\n\n"
            "• @username / t.me/username — bot ရှိတဲ့ ဂရုပ်/ချန်နယ်\n"
            "• chat id — ဥပမာ -1001234567890\n\n"
            "ပယ်ဖျက်ရန် /cancel"
        ),
        "en": (
            "📤 <b>Where should it go?</b>\n\n"
            "• @username / t.me/username — a group or channel the bot is in\n"
            "• chat id — for example -1001234567890\n\n"
            "Send /cancel to stop"
        ),
    },
    "forward_sent": {
        "my": "✅ ပို့ပြီးပါပြီ",
        "en": "✅ Sent",
    },
    "forward_failed": {
        "my": (
            "❌ မပို့နိုင်ပါ။ @username မှန်ကန်မှုနဲ့ bot အဲဒီချတ်ထဲ "
            "ရှိမရှိ စစ်ပါ။"
        ),
        "en": (
            "❌ Could not send. Check that the @username is right "
            "and the bot is in that chat."
        ),
    },
    "forward_expired": {
        "my": "⌛ သက်တမ်းကုန်ပါပြီ။",
        "en": "⌛ This expired.",
    },
    "forward_cancelled": {
        "my": "📤 ပယ်ဖျက်ပါပြီ",
        "en": "📤 Cancelled",
    },
    "retry_empty": {
        "my": "🔁 မအောင်မြင်ခဲ့တဲ့ လင့် မရှိသေးပါဘူး။",
        "en": "🔁 No failed links saved yet.",
    },
    "quota_override_usage": {
        "my": (
            "📊 အသုံးပြုနည်း — /setquota &lt;user_id&gt; &lt;count&gt;\n"
            "ဖျက်ချင်ရင် /delquota &lt;user_id&gt;"
        ),
        "en": (
            "📊 Usage — /setquota &lt;user_id&gt; &lt;count&gt;\n"
            "To remove — /delquota &lt;user_id&gt;"
        ),
    },
    "quota_override_set": {
        "my": "📊 <b>{user_id}</b> — တစ်လ {count} ခု သတ်မှတ်ပြီး။",
        "en": "📊 <b>{user_id}</b> — set to {count} files per month.",
    },
    "quota_override_removed": {
        "my": "📊 <b>{user_id}</b> ရဲ့ သီးသန့် ကန့်သတ်ချက် ဖျက်ပြီးပါပြီ။",
        "en": "📊 Removed the custom limit for <b>{user_id}</b>.",
    },
    "quota_override_missing": {
        "my": "📊 <b>{user_id}</b> မှာ သီးသန့် ကန့်သတ်ချက် မရှိပါဘူး။",
        "en": "📊 No custom limit for <b>{user_id}</b>.",
    },
    "no_thumbnail": {
        "my": "🖼 ဒီဗီဒီယိုမှာ ပြခန်းပုံ မရှိပါဘူး။",
        "en": "🖼 This video has no thumbnail.",
    },
    "thumbnail_caption": {
        "my": "🖼 <b>{title}</b>",
        "en": "🖼 <b>{title}</b>",
    },
    "trim_prompt": {
        "my": (
            "✂️ <b>အပိုင်းဖြတ်မယ့် အချိန်</b>\n"
            "စတင်-ပြီးဆုံး အချိန်ကို 1:20-2:45 ဆိုသလို ရိုက်ထည့်ပါ။ "
            "(ဥပမာ 0:30-1:15)"
        ),
        "en": (
            "✂️ <b>Which part do you want?</b>\n"
            "Type the start and end time like 1:20-2:45. (for example 0:30-1:15)"
        ),
    },
    "trim_invalid": {
        "my": "⚠️ အချိန် ဖော်မက် မှားနေတယ်။ 1:20-2:45 ဆိုသလို ရိုက်ပါ။",
        "en": "⚠️ Invalid time format. Write it like 1:20-2:45.",
    },
    "trim_out_of_range": {
        "my": (
            "⚠️ ဖော်မက် မှားနေတယ် — ဗီဒီယိုကြာချိန် {duration} ထဲက "
            "အပိုင်းကိုပဲ ရွေးရပါမယ်။ (ဥပမာ 1:20-2:45)"
        ),
        "en": (
            "⚠️ Invalid range — pick a part inside the video's {duration}. "
            "(for example 1:20-2:45)"
        ),
    },
    "subs_burned": {
        "my": "🎬 စာတန်းထိုးကို ဗီဒီယိုထဲ ထည့်ပြီးပါပြီ။",
        "en": "🎬 Subtitles are burned into the video.",
    },
    "progress_downloading": {
        "my": "⏳ <b>ဒေါင်းလုဒ် လုပ်နေတယ်…</b>",
        "en": "⏳ <b>Downloading…</b>",
    },
    "progress_converting": {
        "my": "🔄 <b>ဖိုင်ကို ပြင်ဆင်နေတယ်…</b> (ဗီဒီယို + အသံ ပေါင်းခြင်း)",
        "en": "🔄 <b>Preparing the file…</b> (merging video and audio)",
    },
    "progress_uploading": {
        "my": "📤 <b>Telegram ကို ပို့နေတယ်…</b>",
        "en": "📤 <b>Uploading to Telegram…</b>",
    },
    "eta_left": {
        "my": "ကျန် {eta}s",
        "en": "{eta}s left",
    },
    "bad_choice": {
        "my": "မမှန်ကန်တဲ့ ရွေးချယ်မှု။",
        "en": "Invalid choice.",
    },
    "expired": {
        "my": "⌛ သက်တမ်း ကုန်သွားပြီ။ လင့်ကို ပြန်ပို့ပေးပါ။",
        "en": "⌛ This expired. Please send the link again.",
    },
    "started": {
        "my": "စတင်လိုက်ပြီ!",
        "en": "Starting!",
    },
    "quota_full": {
        "my": (
            "⏳ <b>ဒီလ ဒေါင်းလုဒ် ကန့်သတ်ချက် ပြည့်သွားပါပြီ</b>\n\n"
            "• ကျန်ရှိတဲ့ အရေအတွက် — {remaining_count} ခု "
            "(ဒီလ {count} ခု ဒေါင်းလုဒ်လုပ်ပြီး၊ {used_mb} MB)\n\n"
            "ဒီလအတွက် ကန့်သတ်ချက် ပြည့်နေပါပြီ။ "
            "နောက်လ ၁ ရက်နေ့ ရက်လွန်ရင် ပြန်သုံးနိုင်ပါတယ်။"
        ),
        "en": (
            "⏳ <b>This month's download limit is reached</b>\n\n"
            "• Downloads left — {remaining_count} ({count} used this month, "
            "{used_mb} MB)\n\n"
            "You have used this month's allowance. You can download again "
            "once the next month starts."
        ),
    },
    "done": {
        "my": "✅ <b>ပြီးပါပြီ</b> — {size}",
        "en": "✅ <b>Done</b> — {size}",
    },
    "subs_sent": {
        "my": "📝 စာတန်းထိုးဖိုင်ပါ ထည့်ပို့ပြီးပါပြီ။",
        "en": "📝 Subtitle file sent too.",
    },
    "subs_missing": {
        "my": "⚠️ ဒီဗီဒီယိုမှာ ရွေးထားတဲ့ စာတန်းထိုး မရနိုင်ပါဘူး။",
        "en": "⚠️ This video has no subtitles in the language you picked.",
    },
    "too_large": {
        "my": (
            "🚫 <b>ဖိုင်က ကြီးလွန်းနေတယ်</b>\n\n"
            "အကောင်းဆုံး ရနိုင်တာက {best} ဖြစ်ပြီး "
            "Telegram က {limit} အထက်ကို လက်မခံပါဘူး။\n\n"
            "💡 <b>🎵 MP3</b> ကို ရွေးကြည့်ပါ — ဆိုဒ်အများကြီး သေးပါတယ်။"
        ),
        "en": (
            "🚫 <b>The file is too large</b>\n\n"
            "The best available is {best}, and Telegram accepts nothing above {limit}.\n\n"
            "💡 Try <b>🎵 MP3</b> — it is much smaller."
        ),
    },
    "unsupported": {
        "my": (
            "❌ <b>ဒီလင့်ကို မရနိုင်ပါဘူး</b>\n\n"
            "• ပုဂ္ဂလိက / လော့ဂ်အင် လိုတဲ့ လင့် ဖြစ်နိုင်ပါတယ်\n"
            "• လင့် မှားနေတာ ဒါမှမဟုတ် ဖိုင် ဖျက်ထားတာ ဖြစ်နိုင်ပါတယ်"
        ),
        "en": (
            "❌ <b>This link could not be downloaded</b>\n\n"
            "• It may be private or require a login\n"
            "• The link may be wrong or the file may have been removed"
        ),
    },
    "error_generic": {
        "my": "⚠️ <b>အမှား ဖြစ်သွားတယ်။</b>\nခဏနေပြီး ပြန်ကြိုးစားကြည့်ပါ။",
        "en": "⚠️ <b>Something went wrong.</b>\nPlease try again in a moment.",
    },
    "whoops_error": {
        "my": "⚠️ <b>တစ်ခုခု မှားသွားပါတယ်။</b>\nခဏနေရင် ထပ်စမ်းပေးပါ။",
        "en": "⚠️ <b>Something went wrong.</b>\nPlease try again in a moment.",
    },
    "playlist_done": {
        "my": "✅ <b>Playlist ပြီးပါပြီ — {done}/{total} ပုဒ် ပို့ပြီး</b>",
        "en": "✅ <b>Playlist finished — {done}/{total} sent</b>",
    },
    "playlist_stopped": {
        "my": "⏸ <b>ကန့်သတ်ချက် ပြည့်လို့ ရပ်ထားတယ် — {done}/{total} ပုဒ် ပို့ပြီး</b>",
        "en": "⏸ <b>Stopped by the monthly limit — {done}/{total} sent</b>",
    },
    "playlist_failures": {
        "my": "<b>မအောင်မြင်တာများ</b>",
        "en": "<b>Not delivered</b>",
    },
    "fail_too_large": {
        "my": "{n}. {title} — ဖိုင် ကြီးလွန်း",
        "en": "{n}. {title} — file too large",
    },
    "fail_unsupported": {
        "my": "{n}. {title} — မရနိုင်",
        "en": "{n}. {title} — unavailable",
    },
    "fail_error": {
        "my": "{n}. {title} — အမှား",
        "en": "{n}. {title} — error",
    },
    "item_n": {
        "my": "ပုဒ် {n}",
        "en": "Item {n}",
    },
    "progress_label": {
        "my": "📥 <b>{index}/{total}</b> — {title}",
        "en": "📥 <b>{index}/{total}</b> — {title}",
    },
    "progress_label_initial": {
        "my": "📥 <b>0/{total}</b>",
        "en": "📥 <b>0/{total}</b>",
    },
    "admin_panel": {
        "my": (
            "🛡 <b>Admin Panel</b>\n\n"
            "📥 စုစုပေါင်း ဒေါင်းလုဒ် — {downloads}\n"
            "👥 ရောက်ခဲ့တဲ့ သုံးစွဲသူ — {users}\n"
            "🔗 ပျက်သွားတဲ့ လင့် — {failed}\n"
            "🖥 ဆာဗာ မှတ်ဉာဏ် ကျန် — {memory}"
        ),
        "en": (
            "🛡 <b>Admin Panel</b>\n\n"
            "📥 Total downloads — {downloads}\n"
            "👥 Users reached — {users}\n"
            "🔗 Failed links — {failed}\n"
            "🖥 Server memory free — {memory}"
        ),
    },
    "admin_denied": {
        "my": "⛔ ဒီကော်မန့်ကို ဘော့ပိုင်ရှင်ပဲ သုံးနိုင်ပါတယ်။",
        "en": "⛔ This command is only for the bot owner.",
    },
    "queue_done": {
        "my": "✅ <b>လင့် {done}/{total} ခု ပို့ပြီး</b>",
        "en": "✅ <b>{done}/{total} links sent</b>",
    },
    "queue_stopped": {
        "my": "⏸ <b>ကန့်သတ်ချက် ပြည့်လို့ ရပ်ထားတယ် — {done}/{total} ခု ပို့ပြီး</b>",
        "en": "⏸ <b>Stopped by the monthly limit — {done}/{total} sent</b>",
    },
    "queue_sent_header": {
        "my": "<b>ပို့ပြီးသော လင့်များ</b>",
        "en": "<b>Links sent</b>",
    },
    "queue_failed_header": {
        "my": "<b>မအောင်မြင်တဲ့ လင့်များ</b>",
        "en": "<b>Links not delivered</b>",
    },
    "fail_too_long": {
        "my": "{n}. {title} — နှစ်နာရီထက် ရှည်",
        "en": "{n}. {title} — longer than 2 hours",
    },
    "bitrate_prompt": {
        "my": "🎵 <b>MP3 bitrate ရွေးပါ</b>\n128 / 192 / 320 kbps",
        "en": "🎵 <b>Choose an MP3 bitrate</b>\n128 / 192 / 320 kbps",
    },
    "bitrate_used": {
        "my": "🎵 {bitrate} kbps MP3 နဲ့ ပြောင်းထားတယ်။",
        "en": "🎵 Converted at {bitrate} kbps MP3.",
    },
    "m4a_prompt": {
        "my": "🎧 <b>M4A bitrate ရွေးပါ</b>\n128 / 192 / 256 kbps",
        "en": "🎧 <b>Choose an M4A bitrate</b>\n128 / 192 / 256 kbps",
    },
    "m4a_used": {
        "my": "🎧 {bitrate} kbps M4A နဲ့ ပြောင်းထားတယ်။",
        "en": "🎧 Converted at {bitrate} kbps M4A.",
    },
    "stop_button": {
        "my": "🛑 ရပ်မယ်",
        "en": "🛑 Stop",
    },
    "stopped_text": {
        "my": "🛑 <b>ရပ်လိုက်ပါပြီ</b>",
        "en": "🛑 <b>Stopped</b>",
    },
    "stopping": {
        "my": "ရပ်နေပြီ…",
        "en": "Stopping…",
    },
    "nothing_to_stop": {
        "my": "ရပ်စရာ မရှိပါဘူး။",
        "en": "Nothing to stop.",
    },
    "history_empty": {
        "my": "🕘 မှတ်တမ်း မရှိသေးပါဘူး။ လင့်တစ်ခု ဒေါင်းလုဒ်လုပ်ပြီးရင် ဒီမှာ ပေါ်လာမယ်။",
        "en": "🕘 No history yet. Links you download will show up here.",
    },
    "history_search_header": {
        "my": "🔎 <b>ရှာဖွေမှု — {query}</b> ({count} ခု)",
        "en": "🔎 <b>Search — {query}</b> ({count})",
    },
    "history_search_empty": {
        "my": "🔎 “{query}” နဲ့ ကိုက်ညီတဲ့ မှတ်တမ်း မတွေ့ပါ။",
        "en": "🔎 No history matches “{query}”.",
    },
    "history_page_line": {
        "my": "📄 စာမျက်နှာ {page}/{pages}",
        "en": "📄 Page {page}/{pages}",
    },
    "invite_text": {
        "my": (
            "🤝 <b>မိတ်ဆက်လင့်နဲ့ အပိုဒေါင်းလုဒ်</b>\n\n"
            "{link}\n\n"
            "ဖိတ်ခဲ့တဲ့ ဦးရေ — {count} ဦး\n"
            "ဒီလ ရထားတဲ့ အပိုဒေါင်းလုဒ် — +{bonus} ခု\n\n"
            "ဒီလင့်ကနေ မိတ်ဆွေသစ် စတင်ရင် နှစ်ဦးစလုံး "
            "ဒီလအတွက် ဒေါင်းလုဒ် +{per} ခု ရပါမယ်။"
        ),
        "en": (
            "🤝 <b>Invite friends, earn extra downloads</b>\n\n"
            "{link}\n\n"
            "Invited so far — {count}\n"
            "Extra downloads this month — +{bonus}\n\n"
            "When someone new starts the bot from your link, "
            "you both get +{per} downloads this month."
        ),
    },
    "invite_joined": {
        "my": (
            "🎉 <b>{name}</b> က သင့်မိတ်ဆက်လင့်ကနေ စတင်ပါပြီ — "
            "ဒီလအတွက် ဒေါင်းလုဒ် +{per} ခု ရပါပြီ။"
        ),
        "en": (
            "🎉 <b>{name}</b> started the bot from your invite link — "
            "you got +{per} downloads this month."
        ),
    },
    "invite_new_bonus": {
        "my": (
            "🎉 မိတ်ဆက်လင့်ကနေ ရောက်လာပါတယ် — "
            "ဒီလအတွက် ဒေါင်းလုဒ် +{per} ခု အပိုရပါပြီ။"
        ),
        "en": (
            "🎉 You joined through an invite link — "
            "you got +{per} extra downloads this month."
        ),
    },
    "invite_next_milestone": {
        "my": (
            "🎯 နောက် milestone — {invites} ဦး ဖိတ်ရင် "
            "<b>{plan}</b> {days} ရက် (နောက်ထပ် {remaining} ဦး)"
        ),
        "en": (
            "🎯 Next milestone — invite {invites} friends for "
            "<b>{plan}</b> {days} days ({remaining} more to go)"
        ),
    },
    "referral_milestone_reached": {
        "my": (
            "🎉 <b>မိတ်ဆက် milestone ရပြီ!</b>\n\n"
            "သူငယ်ချင်း {invites} ဦး ဖိတ်ခဲ့လို့ "
            "<b>{plan}</b> {days} ရက် — {until} အထိ ရပါပြီ။"
        ),
        "en": (
            "🎉 <b>Referral milestone reached!</b>\n\n"
            "You invited {invites} friend(s) and earned "
            "<b>{plan}</b> for {days} days — valid until {until}."
        ),
    },
    "history_header": {
        "my": "🕘 <b>မှတ်တမ်း</b>\n\nပြန်ဒေါင်းလုဒ်လုပ်ချင်တာကို ရွေးပါ။",
        "en": "🕘 <b>Your history</b>\n\nPick one to download again.",
    },
    "media_downloading": {
        "my": "⬇️ <b>Telegram ကနေ ဖိုင်ကို သိမ်းနေတယ်…</b>",
        "en": "⬇️ <b>Saving the file from Telegram…</b>",
    },
    "media_saved": {
        "my": "✅ <b>သိမ်းပြီးပါပြီ</b> — {size}",
        "en": "✅ <b>Saved</b> — {size}",
    },
    "media_too_big": {
        "my": (
            "🚫 ဒီဖိုင်က {limit} ထက်ကြီးနေတယ်။\n"
            "Telegram ဘော့က {limit} အထက်ဖိုင်ကို ဆွဲလို့ မရပါဘူး။ "
            "လင့်ရှိရင် လင့်အနေနဲ့ ပို့ပေးပါ။"
        ),
        "en": (
            "🚫 This file is larger than {limit}.\n"
            "A Telegram bot cannot download files above {limit}. "
            "Send it as a link instead if you have one."
        ),
    },
    "media_usage": {
        "my": "ဖိုင် ဒါမှမဟုတ် ဗီဒီယိုကို reply လုပ်ပြီး /save ပို့ပါ။",
        "en": "Reply to a file or video with /save.",
    },
    "cookies_usage": {
        "my": "🍪 cookies.txt ဖိုင်ကို ပို့ပြီး အဲဒါကို reply လုပ်ကာ /setcookies ပို့ပါ။",
        "en": "Send the cookies.txt file and reply to it with /setcookies.",
    },
    "cookies_saved": {
        "my": (
            "🍪 <b>cookies သိမ်းပြီးပါပြီ</b>\n"
            "လော့ဂ်အင် လိုတဲ့ ဆိုက်တွေကို ဒေါင်းလုဒ်လုပ်ရာမှာ အသုံးပြုပါမယ်။"
        ),
        "en": (
            "🍪 <b>Cookies saved</b>\n"
            "They will be used when downloading from login-only sites."
        ),
    },
    "cookies_empty": {
        "my": "⚠️ ဖိုင်က အလွတ် ဖြစ်နေတယ်။ cookies.txt ဖိုင်ကို ပြန်စစ်ပါ။",
        "en": "⚠️ The file is empty. Please check cookies.txt.",
    },
    "cookies_error": {
        "my": "⚠️ cookies ဖိုင်ကို သိမ်းလို့ မရ ဖြစ်နေတယ်။ ခဏနေပြီး ပြန်စမ်းပါ။",
        "en": "⚠️ Could not save the cookies file. Please try again in a moment.",
    },
    "cookies_deleted": {
        "my": "🍪 cookies ဖျက်ပြီးပါပြီ။",
        "en": "🍪 Cookies deleted.",
    },
    "cookies_none": {
        "my": "🍪 သိမ်းထားတဲ့ cookies မရှိပါဘူး။",
        "en": "🍪 No cookies stored.",
    },
    "announce_prompt": {
        "my": (
            "📣 ပို့ချင်တဲ့ စာကို နောက်မက်ဆေ့ခ်ျအနေနဲ့ ပို့ပါ။\n"
            "ဒါမှမဟုတ် /announce &lt;စာ&gt; လို့ တစ်ခါတည်း ရေးနိုင်တယ်။"
        ),
        "en": (
            "📣 Send the message you want to broadcast next.\n"
            "Or write /announce &lt;text&gt; in one go."
        ),
    },
    "announce_progress": {
        "my": "📣 ပို့နေတယ်… {done}/{total}",
        "en": "📣 Sending… {done}/{total}",
    },
    "announce_done": {
        "my": "✅ <b>စာ ပို့ပြီးပါပြီ</b> — {sent}/{total} ဦးဆီ ရောက်တယ်။",
        "en": "✅ <b>Broadcast sent</b> — reached {sent}/{total} users.",
    },
    "announce_failed": {
        "my": "⚠️ မရောက်ခဲ့တဲ့ ဦးရေ — {failed}",
        "en": "⚠️ Not reached — {failed} users",
    },
    "announce_no_users": {
        "my": "📣 အသုံးပြုသူ မရှိသေးပါဘူး။",
        "en": "📣 No users yet.",
    },
    "announce_media_usage": {
        "my": "📣 ဓာတ်ပုံ သို့မဟုတ် ဗီဒီယိုကို caption မှာ /announce ရေးပြီး ပို့ပါ။",
        "en": "📣 Send a photo or video with /announce in its caption.",
    },
    "groupauto_usage": {
        "my": "👥 အသုံးပြုနည်း — /groupauto on သို့မဟုတ် /groupauto off",
        "en": "👥 Usage — /groupauto on or /groupauto off",
    },
    "groupauto_on": {
        "my": (
            "👥 <b>အဖွဲ့ အော်တို သိမ်းခြင်း ဖွင့်ထားတယ်</b>\n"
            "အဖွဲ့ထဲမှာ ဘော့မြင်ရတဲ့ ဗီဒီယို/ဖိုင်တိုင်းကို အလိုအလျောက် သိမ်းပြီး ပြန်ပို့ပေးမယ်။"
        ),
        "en": (
            "👥 <b>Group auto-save is on</b>\n"
            "Every video or file the bot can see in a group is saved and sent back."
        ),
    },
    "groupauto_off_msg": {
        "my": "👥 <b>အဖွဲ့ အော်တို သိမ်းခြင်း ပိတ်ထားတယ်</b>",
        "en": "👥 <b>Group auto-save is off</b>",
    },
    "maintenance_usage": {
        "my": "🚧 အသုံးပြုနည်း — /maintenance on သို့မဟုတ် /maintenance off",
        "en": "🚧 Usage — /maintenance on or /maintenance off",
    },
    "maintenance_on_msg": {
        "my": (
            "🚧 <b>ပြုပြင်ထိန်းသိမ်းမှု ဖွင့်ထားတယ်</b>\n"
            "သုံးစွဲသူတွေ လင့်ပို့ရင် ခေတ္တရပ်ထားကြောင်း ပြန်ဖြေမယ်။"
        ),
        "en": (
            "🚧 <b>Maintenance is on</b>\n"
            "Users who send a link get a notice that downloads are paused."
        ),
    },
    "maintenance_off_msg": {
        "my": "🚧 <b>ပြုပြင်ထိန်းသိမ်းမှု ပိတ်ထားတယ်</b>",
        "en": "🚧 <b>Maintenance is off</b>",
    },
    "maintenance_text": {
        "my": (
            "🚧 <b>ခဏနေမှ ပြန်လာပါ</b>\n"
            "ဘော့ကို ပြုပြင်နေတာမို့ ဒေါင်းလုဒ် ခေတ္တရပ်ထားပါတယ်။"
        ),
        "en": (
            "🚧 <b>Please come back in a moment</b>\n"
            "The bot is under maintenance, so downloads are paused."
        ),
    },
    "autodelete_usage": {
        "my": (
            "🗑 အသုံးပြုနည်း — /autodelete 30 (မိနစ်)၊ ပိတ်ချင်ရင် /autodelete 0။\n"
            "လက်ရှိ သတ်မှတ်ချက် — {minutes} မိနစ်"
        ),
        "en": (
            "🗑 Usage — /autodelete 30 (minutes), or /autodelete 0 to turn it off.\n"
            "Current setting — {minutes} minutes"
        ),
    },
    "autodelete_on": {
        "my": "🗑 ပို့ပြီးသား ဖိုင်တွေကို {minutes} မိနစ်ကြာရင် အလိုအလျောက် ဖျက်ပါမယ်။",
        "en": "🗑 Delivered files will be deleted automatically after {minutes} minutes.",
    },
    "autodelete_off": {
        "my": "🗑 အလိုအလျောက် ဖျက်တာ ပိတ်ပြီးပါပြီ။",
        "en": "🗑 Auto-delete is now off.",
    },
    "autodelete_notice": {
        "my": "🗑 ဖိုင်ကို ဖျက်လိုက်ပါပြီ။",
        "en": "🗑 The file has been deleted.",
    },
    "queue_waiting": {
        "my": "⏳ <b>တန်းစီနေတယ်…</b> — နံပါတ် {position}",
        "en": "⏳ <b>Waiting in line…</b> — #{position}",
    },
    "retrying": {
        "my": "🔄 <b>ထပ်စမ်းနေတယ် ({attempt}/{total})</b>",
        "en": "🔄 <b>Retrying ({attempt}/{total})</b>",
    },
    "part_progress": {
        "my": "📦 အပိုင်း {index}/{total} ကို ပို့နေတယ်…",
        "en": "📦 Sending part {index}/{total}…",
    },
    "part_caption": {
        "my": "📦 အပိုင်း {index}/{total}",
        "en": "📦 Part {index}/{total}",
    },
    "done_split": {
        "my": "✅ <b>ပြီးပါပြီ</b> — {size} ({parts} ပိုင်း ခွဲပြီး ပို့တယ်)",
        "en": "✅ <b>Done</b> — {size} ({parts} parts sent)",
    },
    "album_progress": {
        "my": "🖼 အစုထဲက {index}/{total} ခုမြောက်",
        "en": "🖼 Album item {index} of {total}",
    },
    "album_done": {
        "my": "✅ <b>ပြီးပါပြီ</b> — အစုထဲက {count} ခု ({size})",
        "en": "✅ <b>Done</b> — {count} items from the album ({size})",
    },
    "banned_text": {
        "my": "⛔ <b>သုံးခွင့် ပိတ်ထားပါတယ်</b>\nဒီဘော့ကို သုံးခွင့် မရှိတော့ပါဘူး။",
        "en": "⛔ <b>Your access is blocked</b>\nYou can no longer use this bot.",
    },
    "ban_usage": {
        "my": "🚫 အသုံးပြုနည်း — /ban &lt;user_id&gt; သို့မဟုတ် /unban &lt;user_id&gt;",
        "en": "🚫 Usage — /ban &lt;user_id&gt; or /unban &lt;user_id&gt;",
    },
    "ban_done": {
        "my": "🚫 <b>{user_id}</b> ကို ပိတ်လိုက်ပါပြီ။",
        "en": "🚫 Blocked <b>{user_id}</b>.",
    },
    "unban_done": {
        "my": "✅ <b>{user_id}</b> ကို ပြန်ဖွင့်ပေးလိုက်ပါပြီ။",
        "en": "✅ Unblocked <b>{user_id}</b>.",
    },
    "unban_missing": {
        "my": "ℹ️ <b>{user_id}</b> က ပိတ်ထားတဲ့ စာရင်းထဲ မရှိပါဘူး။",
        "en": "ℹ️ <b>{user_id}</b> was not blocked.",
    },
    "export_col_no": {
        "my": "နံပါတ်",
        "en": "No",
    },
    "export_col_title": {
        "my": "ခေါင်းစဉ်",
        "en": "Title",
    },
    "export_col_url": {
        "my": "လင့်",
        "en": "Link",
    },
    "export_caption": {
        "my": "📄 <b>ဒေါင်းလုဒ် မှတ်တမ်း</b> — {count} ခု",
        "en": "📄 <b>Download history</b> — {count} items",
    },
    "export_error": {
        "my": "⚠️ CSV ဖိုင် ပို့လို့ မရ ဖြစ်နေတယ်။ ခဏနေပြီး ပြန်စမ်းပါ။",
        "en": "⚠️ Could not send the CSV file. Please try again in a moment.",
    },
    "backup_empty": {
        "my": "🗄 သိမ်းထုတ်စရာ မှတ်တမ်းဖိုင် မရှိသေးပါဘူး။",
        "en": "🗄 No data files to back up yet.",
    },
    "backup_caption": {
        "my": "🗄 <b>Backup</b> — ဖိုင် {count} ခု",
        "en": "🗄 <b>Backup</b> — {count} files",
    },
    "backup_error": {
        "my": "⚠️ backup လုပ်လို့ မရ ဖြစ်နေတယ်။ ခဏနေပြီး ပြန်စမ်းပါ။",
        "en": "⚠️ Could not create the backup. Please try again in a moment.",
    },
    "quality_best": {
        "my": "Best (အကောင်းဆုံး)",
        "en": "Best",
    },
    "button_auto": {
        "my": "⚡ မူလအတိုင်း ဒေါင်းလုဒ်",
        "en": "⚡ Download with my default",
    },
    "settings_text": {
        "my": (
            "⚙️ <b>မူလ သတ်မှတ်ချက်များ</b>\n\n"
            "🎬 ဗီဒီယို အရည်အသွေး — {quality}\n"
            "🌐 Platform အလိုက် — {platforms}\n"
            "🎵 MP3 bitrate — {bitrate} kbps\n\n"
            "ရွေးချယ်စရာ မက်ဆေ့ခ်ျက ⚡ ခလုတ်နဲ့ တစ်ချက်တည်း ဒေါင်းလုဒ်လုပ်နိုင်မယ်။"
        ),
        "en": (
            "⚙️ <b>Your defaults</b>\n\n"
            "🎬 Video quality — {quality}\n"
            "🌐 Per-platform — {platforms}\n"
            "🎵 MP3 bitrate — {bitrate} kbps\n\n"
            "The ⚡ button on the choice message downloads with these settings in one tap."
        ),
    },
    "settings_saved": {
        "my": "သတ်မှတ်ချက် သိမ်းပြီးပါပြီ",
        "en": "Settings saved",
    },
    "settings_platform_button": {
        "my": "🌐 Platform အလိုက် မူလအရည်အသွေး",
        "en": "🌐 Per-platform default quality",
    },
    "settings_platform_none": {
        "my": "မသတ်မှတ်",
        "en": "Not set",
    },
    "settings_platform_clear": {
        "my": "↩️ မသတ်မှတ်တော့ပါ",
        "en": "↩️ Clear setting",
    },
    "settings_back": {
        "my": "⬅️ နောက်သို့",
        "en": "⬅️ Back",
    },
    "settings_platforms_header": {
        "my": "🌐 <b>Platform အလိုက် မူလအရည်အသွေး</b>",
        "en": "🌐 <b>Default quality by platform</b>",
    },
    "settings_platforms_line": {
        "my": "• {platform} — {quality}",
        "en": "• {platform} — {quality}",
    },
    "settings_platforms_hint": {
        "my": (
            "Platform တစ်ခုကို ရွေးပြီး အဲဒီ platform အတွက် မူလအရည်အသွေးကို "
            "သတ်မှတ်ပါ။ မသတ်မှတ်ထားတဲ့ platform တွေမှာ အပေါ်က မူလ "
            "အရည်အသွေးကို သုံးပါမယ်။"
        ),
        "en": (
            "Pick a platform to set its default quality. Platforms without "
            "one use the main default quality above."
        ),
    },
    "settings_platform_prompt": {
        "my": (
            "🌐 <b>{platform}</b> — မူလအရည်အသွေး\n\n"
            "လက်ရှိ — {quality}\n\n"
            "ခလုတ်တစ်ခုကို နှိပ်ပြီး ရွေးပါ။"
        ),
        "en": (
            "🌐 <b>{platform}</b> — default quality\n\n"
            "Current — {quality}\n\n"
            "Tap a button to choose."
        ),
    },
    "tg_post_sent": {
        "my": "✅ ပို့ပြီးပါပြီ",
        "en": "✅ Sent",
    },
    "tg_post_failed": {
        "my": (
            "🔒 <b>ဒီလင့်ကို ဖွင့်လို့ မရပါဘူး</b>\n\n"
            "ပုဂ္ဂလိက ချန်နယ်/ဂရုပ် လင့်ကို ဖွင့်ဖို့ ဘော့က အဲဒီချန်နယ်/ဂရုပ်ထဲ "
            "ရှိဖို့ လိုပါတယ် (admin ပေးထားရင် ပိုကောင်းတယ်)။ "
            "ကိုယ်ပိုင် account ကို /tglogin နဲ့ ချိတ်ထားရင်တော့ "
            "paid/private ချန်နယ်တွေကိုလည်း ဖတ်နိုင်ပါပြီ။\n\n"
            "ဒါမှမဟုတ် ဒီလိုလည်း ရပါတယ် —\n"
            "• ဗီဒီယို/ဖိုင်ကို ဒီဘော့ဆီ တိုက်ရိုက် forward ပို့ပါ\n"
            "• ဂရုပ်ထဲမှာ ဘော့ကို ထည့်ပြီး အဲဒီစာကို reply လုပ်ကာ /save ပို့ပါ\n"
            "• ဂရုပ်ထဲက ဖိုင်တွေကို အလိုအလျောက် သိမ်းချင်ရင် /groupauto on ဖွင့်ပါ"
        ),
        "en": (
            "🔒 <b>Could not open this link</b>\n\n"
            "A private channel or group link only works when the bot is a member "
            "of that chat (admin is best) — or link your own account with /tglogin "
            "to reach paid/private channels you joined.\n\n"
            "Or do one of these:\n"
            "• Forward the video or file straight to this bot\n"
            "• In the group, reply to that message with /save\n"
            "• To save group files automatically, turn on /groupauto on"
        ),
    },
    "tglogin_ask_api_id": {
        "my": (
            "🔑 <b>ကိုယ်ပိုင် Telegram account ချိတ်ခြင်း (1/4)</b>\n\n"
            "ပထမဆုံး <b>api_id</b> ကို ပို့ပါ။\n"
            "my.telegram.org → ဖုန်းနံပါတ်နဲ့ ဝင်ပါ → API development tools → "
            "App တစ်ခုဖန်တီးပြီး api_id နဲ့ api_hash ကို ယူပါ။\n"
            "ဗီဒီယိုတွေ ဒေါင်းလုဒ်လုပ်ဖို့ ဒါကို ဘော့ဆီ ပို့ပေးရုံပါပဲ။"
        ),
        "en": (
            "🔑 <b>Link your own Telegram account (1/4)</b>\n\n"
            "First send your <b>api_id</b>.\n"
            "Open my.telegram.org → log in with your phone number → "
            "API development tools → create an app and copy api_id and api_hash."
        ),
    },
    "tglogin_ask_api_hash": {
        "my": "🔑 <b>အဆင့် 2/4</b> — အခု <b>api_hash</b> ကို ပို့ပါ။",
        "en": "🔑 <b>Step 2/4</b> — now send your <b>api_hash</b>.",
    },
    "tglogin_ask_phone": {
        "my": (
            "📱 <b>အဆင့် 3/4</b> — account ရဲ့ ဖုန်းနံပါတ်ကို နိုင်ငံကုဒ်ပါ ပို့ပါ။\n"
            "ဥပမာ +959xxxxxxxxx"
        ),
        "en": (
            "📱 <b>Step 3/4</b> — send the phone number of the account, "
            "with the country code.\nExample: +959xxxxxxxxx"
        ),
    },
    "tglogin_ask_code": {
        "my": (
            "💬 <b>အဆင့် 4/4</b> — Telegram က ဖုန်းဆီ ပို့လိုက်တဲ့ login code ကို "
            "ပို့ပါ။\n(Telegram app ရဲ့ chat ထဲမှာ ပေါ်လာတဲ့ ကုဒ်ပါ)"
        ),
        "en": (
            "💬 <b>Step 4/4</b> — send the login code Telegram just sent to your "
            "phone.\n(It also shows up in the Telegram app's chat list.)"
        ),
    },
    "tglogin_ask_password": {
        "my": (
            "🔐 account မှာ 2FA ဖွင့်ထားတယ်။ <b>password</b> ကို ပို့ပါ။\n"
            "ပို့ပြီးရင် ဘော့က ဖျက်ပေးပါလိမ့်မယ်။"
        ),
        "en": (
            "🔐 This account has two-step verification on. Send its "
            "<b>password</b>.\nThe bot deletes your message right after reading it."
        ),
    },
    "tglogin_bad_api_id": {
        "my": "api_id က နံပါတ်ဖြစ်ရပါမယ်။ ပြန်ပို့ပါ။",
        "en": "api_id must be a whole number. Send it again.",
    },
    "tglogin_bad_api_hash": {
        "my": "api_hash က စာလုံး ၃၂ လုံးလောက်ရှိတဲ့ hex ဖြစ်ရပါမယ်။ ပြန်ပို့ပါ။",
        "en": "api_hash should be a 32 character hex string. Send it again.",
    },
    "tglogin_bad_phone": {
        "my": "ဖုန်းနံပါတ် မှားနေတယ် ဒါမှမဟုတ် Telegram က ခဏစောင့်ခိုင်းထားတယ်။ + နဲ့စပြီး ပြန်ပို့ပါ။",
        "en": "That phone number did not work (or Telegram asked to wait a bit). Send it with + and the country code.",
    },
    "tglogin_bad_code": {
        "my": "ကုဒ် မှားနေတယ် ဒါမှမဟုတ် သက်တမ်းကုန်သွားပြီ။ ပြန်ပို့ပါ (ဒါမှမဟုတ် /tglogin ပြန်စပါ)။",
        "en": "The code is wrong or expired. Send it again (or restart with /tglogin).",
    },
    "tglogin_bad_password": {
        "my": "password မှားနေတယ်။ ပြန်ပို့ပါ။",
        "en": "That password is wrong. Send it again.",
    },
    "tglogin_error_phone": {
        "my": "ဒီဖုန်းနံပါတ်နဲ့ ကုဒ်မပို့နိုင်ပါဘူး။ နိုင်ငံကုဒ်ပါ သေချာထည့်ပြီး ပြန်စမ်းပါ။",
        "en": "Could not send a code to that number. Check the country code and try again.",
    },
    "tglogin_error_code": {
        "my": "ကုဒ်ကို လက်မခံပါဘူး။ ပြန်စမ်းပါ။",
        "en": "The code was not accepted. Try again.",
    },
    "tglogin_error_password": {
        "my": "password ကို လက်မခံပါဘူး။ ပြန်စမ်းပါ။",
        "en": "The password was not accepted. Try again.",
    },
    "tglogin_error_flood": {
        "my": "Telegram က ခဏစောင့်ခိုင်းထားတယ်။ မိနစ်အနည်းငယ်နေပြီး /tglogin ပြန်စပါ။",
        "en": "Telegram asked to wait a while. Try /tglogin again in a few minutes.",
    },
    "tglogin_error_expired": {
        "my": "အချိန်ကုန်သွားပြီ။ /tglogin ပြန်စပါ။",
        "en": "That login timed out. Start again with /tglogin.",
    },
    "tglogin_error_login": {
        "my": "ဝင်လို့ မရပါဘူး။ /tglogin ပြန်စမ်းပါ။",
        "en": "Could not sign in. Try /tglogin again.",
    },
    "tglogin_done": {
        "my": (
            "✅ <b>account ချိတ်ပြီးပါပြီ</b>\n\n"
            "အခုဆို t.me/c/… လင့်တွေကို ဒီ account နဲ့ ဖတ်ပြီး ဒေါင်းလုဒ်လုပ်ပေးမယ်။\n"
            "ဖြုတ်ချင်ရင် /tglogout ပို့ပါ။"
        ),
        "en": (
            "✅ <b>Account linked</b>\n\n"
            "t.me/c/… links are now read with this account and downloaded for you.\n"
            "Send /tglogout to unlink it."
        ),
    },
    "tglogout_done": {
        "my": "✅ account ဖြုတ်ပြီးပါပြီ။ ပြန်ချိတ်ချင်ရင် /tglogin ပို့ပါ။",
        "en": "✅ Account unlinked. Send /tglogin to link one again.",
    },
    "tglogout_none": {
        "my": "ချိတ်ထားတဲ့ account မရှိပါဘူး။ /tglogin နဲ့ ချိတ်နိုင်ပါတယ်။",
        "en": "No account is linked yet. Link one with /tglogin.",
    },
    "tg_account_no_media": {
        "my": "📄 ဒီစာမှာ ဗီဒီယို/ဖိုင်/ဓာတ်ပုံ မပါပါဘူး။",
        "en": "📄 That post has no video, file or photo in it.",
    },
    "tg_account_not_found": {
        "my": "❓ ဒီစာကို ရှာမတွေ့ပါဘူး။ ဖျက်လိုက်ပြီး ဖြစ်နိုင်တယ်။",
        "en": "❓ That post could not be found. It may have been deleted.",
    },
    "tg_account_no_access": {
        "my": "🔒 ဒီချန်နယ်/ဂရုပ်ကို ဖတ်လို့ မရပါဘူး။ account က အဖွဲ့ဝင် မဟုတ်တာ ဒါမှမဟုတ် လင့် မှားနေတာ ဖြစ်နိုင်တယ်။",
        "en": "🔒 This channel or group cannot be read. The account may not be a member, or the link is wrong.",
    },
    "tg_account_login_again": {
        "my": "🔑 account session သက်တမ်းကုန်သွားပြီ။ /tglogin နဲ့ ပြန်ချိတ်ပါ။",
        "en": "🔑 The linked account session has expired. Link it again with /tglogin.",
    },
    "tg_account_flood": {
        "my": "⏳ Telegram က ခဏစောင့်ခိုင်းထားတယ်။ ခဏနေပြီး ပြန်စမ်းပါ။",
        "en": "⏳ Telegram asked to wait a little. Try again in a moment.",
    },
    "tg_account_download_failed": {
        "my": "⚠️ ဒေါင်းလုဒ် မလုပ်နိုင်ပါဘူး။ ခဏနေပြီး ပြန်စမ်းပါ။",
        "en": "⚠️ Could not download this post. Please try again in a moment.",
    },
    "tgchats_need_login": {
        "my": "🔑 /tglogin နဲ့ ကိုယ်ပိုင် account ချိတ်ထားမှ /tgchats ကို သုံးလို့ရပါမယ်။",
        "en": "🔑 Link your own account with /tglogin first, then /tgchats works.",
    },
    "tgchats_empty": {
        "my": "📭 ဒီ account ဝင်ထားတဲ့ ချန်နယ်/ဂရုပ် မတွေ့ပါဘူး။",
        "en": "📭 This account is not in any channel or group yet.",
    },
    "tgchats_failed": {
        "my": "⚠️ စာရင်း မရနိုင်ပါဘူး။ ခဏနေပြီး ပြန်စမ်းပါ။",
        "en": "⚠️ Could not load the list. Please try again in a moment.",
    },
    "tgchats_page": {
        "my": "📋 <b>ချန်နယ်/ဂရုပ် {total} ခု — စာမျက်နှာ {page}/{pages}</b>",
        "en": "📋 <b>{total} channels and groups — page {page}/{pages}</b>",
    },
    "tgchats_pick": {
        "my": "နောက်ဆုံး ဗီဒီယို/မီဒီယာ ကြည့်ချင်တာကို ရွေးပါ။",
        "en": "Pick one to see its latest videos and media.",
    },
    "tgchat_media_header": {
        "my": "🎬 <b>{title}</b>\nနောက်ဆုံး မီဒီယာ {count} ခု",
        "en": "🎬 <b>{title}</b>\nLatest {count} media posts",
    },
    "tgchat_media_empty": {
        "my": "📭 <b>{title}</b> မှာ မီဒီယာ မတွေ့ပါဘူး။",
        "en": "📭 No media found in <b>{title}</b>.",
    },
    "gallery_progress": {
        "my": "🖼 မီဒီယာ {index}/{total} ခု ပို့နေတယ်…",
        "en": "🖼 Sending media {index} of {total}…",
    },
    "gallery_done": {
        "my": "✅ <b>ပြီးပါပြီ</b> — မီဒီယာ {count} ခု ({size})",
        "en": "✅ <b>Done</b> — {count} files ({size})",
    },
    "gallery_failed": {
        "my": "⚠️ ဒီလင့်က မီဒီယာတွေကို ဆွဲလို့ မရပါဘူး။ ခဏနေပြီး ပြန်စမ်းပါ။",
        "en": "⚠️ Could not download the media from this link. Please try again in a moment.",
    },
    "gallery_caption": {
        "my": "🖼 မီဒီယာ {index}/{total}",
        "en": "🖼 Media {index}/{total}",
    },
    "split_file_caption": {
        "my": "📦 <b>{name}</b>\nအပိုင်း {index}/{total} — အားလုံးရမှ ပြန်ပေါင်းပါ",
        "en": "📦 <b>{name}</b>\nPart {index} of {total} — join every part to use the file",
    },
    "split_file_part": {
        "my": "📦 <b>{name}</b>\nအပိုင်း {index}",
        "en": "📦 <b>{name}</b>\nPart {index}",
    },
    "split_file_done": {
        "my": (
            "✅ <b>ပြီးပါပြီ</b> — {size} ကို အပိုင်း {parts} ခု ခွဲပြီး ပို့ပြီးပါပြီ\n\n"
            "<b>ပြန်ပေါင်းနည်း</b> — အပိုင်းအားလုံးကို folder တစ်ခုတည်းမှာ သိမ်းပါ "
            "({name}.part-01, {name}.part-02 …)\n"
            "• Windows: <code>copy /b {name}.part-* {name}</code>\n"
            "• macOS / Linux: <code>cat {name}.part-* &gt; {name}</code>\n"
            "• 7-Zip ရှိရင် part-01 ကို Extract လုပ်ရုံပါပဲ"
        ),
        "en": (
            "✅ <b>Done</b> — {size} sent in {parts} parts\n\n"
            "<b>How to join</b> — save every part in one folder "
            "({name}.part-01, {name}.part-02 …)\n"
            "• Windows: <code>copy /b {name}.part-* {name}</code>\n"
            "• macOS / Linux: <code>cat {name}.part-* &gt; {name}</code>\n"
            "• Or with 7-Zip: extract part-01"
        ),
    },
    "chat_note": {
        "my": (
            "📌 <b>သင့်အချက်အလက် (history / settings)</b>\n"
            "ဒီမက်ဆေ့ချ်ကို ဖျက်လိုက်ရင် အဲဒီအချက်အလက်တွေ ပြန်စပါမယ်။\n"
            "🎬 {quality} • 🎵 {bitrate} kbps • 🕘 history {history} • 🔔 follow {follows}\n\n"
            "{marker}{payload}"
        ),
        "en": (
            "📌 <b>Your data (history / settings)</b>\n"
            "Delete this message and these records start over.\n"
            "🎬 {quality} • 🎵 {bitrate} kbps • 🕘 history {history} • 🔔 follow {follows}\n\n"
            "{marker}{payload}"
        ),
    },
    "search_usage": {
        "my": (
            "🔍 /search နောက်မှာ ရှာချင်တဲ့ စကားလုံးတွေ ရေးပါ။\n"
            "ဥပမာ — <code>/search မြန်မာ သီချင်း</code>"
        ),
        "en": (
            "🔍 Write what to search after /search.\n"
            "Example — <code>/search lofi music</code>"
        ),
    },
    "search_searching": {
        "my": "🔍 <b>ရှာနေတယ်…</b>",
        "en": "🔍 <b>Searching…</b>",
    },
    "search_header": {
        "my": "🔍 <b>{query}</b> — ရလဒ်များ",
        "en": "🔍 <b>{query}</b> — results",
    },
    "search_header_page": {
        "my": "🔍 <b>{query}</b> — ရလဒ်များ ({page}/{pages})",
        "en": "🔍 <b>{query}</b> — results ({page}/{pages})",
    },
    "search_prev": {
        "my": "⬅️ ရှေ့စာ",
        "en": "⬅️ Prev",
    },
    "search_next": {
        "my": "➡️ နောက်စာ",
        "en": "➡️ Next",
    },
    "search_pick": {
        "my": "ဒေါင်းလုဒ်လုပ်ချင်တဲ့ ရလဒ်ကို ရွေးပါ။",
        "en": "Pick the result you want to download.",
    },
    "search_empty": {
        "my": "🔍 <b>ရလဒ် မတွေ့ပါဘူး</b>\n\nစကားလုံး ပြောင်းပြီး ပြန်ရှာကြည့်ပါ။",
        "en": "🔍 <b>No results found</b>\n\nTry different words.",
    },
    "search_error": {
        "my": "⚠️ ရှာလို့ မရဖြစ်နေတယ်။ ခဏနေပြီး ပြန်ကြိုးစားပါ။",
        "en": "⚠️ Could not search right now. Please try again in a moment.",
    },
    "follow_usage": {
        "my": (
            "🔔 /follow နောက်မှာ ချန်နယ် သို့ playlist လင့် ပို့ပါ။\n"
            "ဥပမာ — <code>/follow https://youtube.com/@channel</code>"
        ),
        "en": (
            "🔔 Send a channel or playlist link after /follow.\n"
            "Example — <code>/follow https://youtube.com/@channel</code>"
        ),
    },
    "follow_exists": {
        "my": "🔔 ဒီလင့်ကို စောင့်ကြည့်နေပြီးသား ဖြစ်တယ်။",
        "en": "🔔 You are already following this link.",
    },
    "follow_full": {
        "my": (
            "🔔 အများဆုံး {max} ခုအထိ စောင့်ကြည့်နိုင်တယ်။ "
            "/unfollow နဲ့ ဖျက်ပြီး အသစ်ထည့်ပါ။"
        ),
        "en": (
            "🔔 You can follow up to {max} links. "
            "Remove one with /unfollow first."
        ),
    },
    "follow_done": {
        "my": (
            "🔔 <b>{title}</b> ကို စောင့်ကြည့်မယ်\n"
            "ဗီဒီယိုအသစ်တင်ရင် ဒီ chat ထဲ အလိုအလျောက် ပို့ပေးမယ်။\n"
            "/following နဲ့ စာရင်းကြည့်နိုင်တယ်။"
        ),
        "en": (
            "🔔 Following <b>{title}</b>\n"
            "New videos will be sent to this chat automatically.\n"
            "See the list with /following."
        ),
    },
    "follow_failed": {
        "my": (
            "⚠️ ဒီလင့်ကို ဖတ်လို့မရပါဘူး။ "
            "ချန်နယ် သို့ playlist လင့် ဖြစ်ရပါမယ်။"
        ),
        "en": (
            "⚠️ Could not read this link. "
            "It must be a channel or playlist link."
        ),
    },
    "following_empty": {
        "my": "🔔 စောင့်ကြည့်နေတာ မရှိသေးပါဘူး။\n/follow &lt;လင့်&gt; နဲ့ စလို့ရတယ်။",
        "en": "🔔 You are not following anything yet.\nStart with /follow &lt;link&gt;.",
    },
    "following_header": {
        "my": "🔔 စောင့်ကြည့်နေတဲ့ စာရင်း — {count} ခု",
        "en": "🔔 Following — {count}",
    },
    "following_hint": {
        "my": "/unfollow &lt;နံပါတ်&gt; နဲ့ ဖျက်နိုင်တယ်။",
        "en": "Remove one with /unfollow &lt;number&gt;.",
    },
    "following_missing": {
        "my": "🔔 အဲဒီနံပါတ် မတွေ့ပါဘူး။ /following နဲ့ စာရင်းကြည့်ပါ။",
        "en": "🔔 That number was not found. Check the list with /following.",
    },
    "follow_removed": {
        "my": "🔔 <b>{title}</b> ကို စောင့်ကြည့်တာ ရပ်လိုက်ပြီ။",
        "en": "🔔 Stopped following <b>{title}</b>.",
    },
    "follow_new": {
        "my": "🔔 <b>{title}</b> — ဗီဒီယိုအသစ် {count} ခု",
        "en": "🔔 <b>{title}</b> — {count} new video(s)",
    },
    "usage_text": {
        "my": (
            "📊 <b>ဒီလ ဒေါင်းလုဒ် အသုံးပြုမှု</b>\n\n"
            "• ဒေါင်းလုဒ် — {count} / {max_count} ခု (ကျန် {remaining_count} ခု)\n"
            "• ဆိုဒ် — {used_mb} MB\n\n"
            "အချက်အလက်တွေက လစဉ် (UTC) ၁ ရက်နေ့မှာ ပြန်စပါတယ်။"
        ),
        "en": (
            "📊 <b>This month's download usage</b>\n\n"
            "• Downloads — {count} / {max_count} (left {remaining_count})\n"
            "• Size — {used_mb} MB\n\n"
            "Counters reset at the start of each UTC month."
        ),
    },
    "usage_limit_reached": {
        "my": "⏳ ဒီလ ကန့်သတ်ချက် ပြည့်သွားပါပြီ — နောက်လ ပြန်သုံးနိုင်ပါတယ်။",
        "en": "⏳ This month's limit is reached — you can download again next month.",
    },
    "quota_low_notice": {
        "my": "⚠️ ဒီလ ဒေါင်းလုဒ် {remaining} ခုပဲ ကျန်တော့တယ်",
        "en": "⚠️ Only {remaining} download(s) left this month.",
    },
    "usage_text_owner": {
        "my": (
            "📊 <b>ဒီလ ဒေါင်းလုဒ် အသုံးပြုမှု</b>\n\n"
            "• ဒေါင်းလုဒ် — {count} ခု\n"
            "• ဆိုဒ် — {used_mb} MB\n\n"
            "👑 Admin — ကန့်သတ်ချက် မရှိဘူး၊ ကြိုက်သလောက် ဒေါင်းလုဒ်လုပ်နိုင်ပါတယ်။"
        ),
        "en": (
            "📊 <b>This month's download usage</b>\n\n"
            "• Downloads — {count}\n"
            "• Size — {used_mb} MB\n\n"
            "👑 Admin — no monthly limit, download as much as you like."
        ),
    },
    "usage_text_unlimited": {
        "my": (
            "📊 <b>ဒီလ ဒေါင်းလုဒ် အသုံးပြုမှု</b>\n\n"
            "• ဒေါင်းလုဒ် — {count} ခု\n"
            "• ဆိုဒ် — {used_mb} MB\n\n"
            "👑 {plan} — {until} အထိ (ကန့်သတ်ချက် မရှိဘူး)"
        ),
        "en": (
            "📊 <b>This month's download usage</b>\n\n"
            "• Downloads — {count}\n"
            "• Size — {used_mb} MB\n\n"
            "👑 {plan} — until {until} (no limit)"
        ),
    },
    "usage_plan_line": {
        "my": "⭐ အစီအစဉ် — {plan} ({until} အထိ) · {limit}",
        "en": "⭐ Plan — {plan} (until {until}) · {limit}",
    },
    "premium_button": {"my": "👑 Premium", "en": "👑 Premium"},
    "premium_header": {
        "my": "👑 <b>Premium အစီအစဉ်များ</b>\n\nလစဉ် ဒေါင်းလုဒ် ကန့်သတ်ချက် ပိုမြင့်မားစွာ သုံးနိုင်ပါတယ် —",
        "en": "👑 <b>Premium plans</b>\n\nGet a higher monthly download limit —",
    },
    "premium_no_plans": {
        "my": "👑 အခု ဝယ်လို့ရတဲ့ အစီအစဉ် မရှိသေးပါ။",
        "en": "👑 No plans are on sale right now.",
    },
    "setpremium_plan_off": {
        "my": "   ⏸ (ပိတ်ထားသည်)",
        "en": "   ⏸ (turned off)",
    },
    "premium_plan_line": {
        "my": "• <b>{name}</b> — {days} ရက် · {limit} · {ks} Ks / {usdt} USDT",
        "en": "• <b>{name}</b> — {days} days · {limit} · {ks} Ks / {usdt} USDT",
    },
    "premium_per_month": {
        "my": "တစ်လ {count} ခု",
        "en": "{count} per month",
    },
    "free_plan_name": {"my": "Free", "en": "Free"},
    "setpremium_free_line": {
        "my": "• <b>Free</b> — {limit}",
        "en": "• <b>Free</b> — {limit}",
    },
    "premium_plan_platforms": {
        "my": "  ↳ 🎬 {platforms}",
        "en": "  ↳ 🎬 {platforms}",
    },
    "platforms_none": {"my": "မရှိ", "en": "none"},
    "growth_header": {
        "my": "📈 <b>နောက်ဆုံး ၇ ရက် တိုးတက်မှု</b>",
        "en": "📈 <b>Last 7 days</b>",
    },
    "growth_total_line": {
        "my": (
            "• ၇ ရက်စုစုပေါင်း — ဒေါင်းလုဒ် {downloads} ခု · "
            "သုံးစွဲသူအသစ် {users} ယောက် · ငွေဝင်မှု {money}"
        ),
        "en": (
            "• 7-day total — {downloads} downloads · "
            "{users} new users · {money}"
        ),
    },
    "growth_best_line": {
        "my": "• အကောင်းဆုံးနေ့ — {day} ({downloads} ခု)",
        "en": "• Best day — {day} ({downloads})",
    },
    "report_header": {
        "my": "📊 <b>အပတ်စဉ် အစီရင်ခံစာ</b>\n<i>ပြီးခဲ့တဲ့ ၇ ရက်</i>",
        "en": "📊 <b>Weekly report</b>\n<i>Last 7 days</i>",
    },
    "report_platform_line": {
        "my": "• အများဆုံး platform — {platform} ({count} ခု)",
        "en": "• Top platform — {platform} ({count})",
    },
    "report_platform_none": {
        "my": "• အများဆုံး platform — မရှိသေးပါ",
        "en": "• Top platform — none yet",
    },
    "growth_day_line": {
        "my": "• {day} · {bar} {downloads} ခု · 👤 {users} · {money}",
        "en": "• {day} · {bar} {downloads} · 👤 {users} · {money}",
    },
    "platformstats_header": {
        "my": "📊 <b>Platform အလိုက် ဒေါင်းလုဒ် စာရင်း</b>",
        "en": "📊 <b>Downloads by platform</b>",
    },
    "platformstats_line": {
        "my": "{index}. {name} — {count} ခု",
        "en": "{index}. {name} — {count}",
    },
    "platformstats_empty": {
        "my": "📊 ဒေါင်းလုဒ် မှတ်တမ်း မရှိသေးပါ။",
        "en": "📊 No downloads counted yet.",
    },
    "platforms_text": {
        "my": "🎬 <b>ရနိုင်တဲ့ platform များ</b>\n\n👑 {plan} — {platforms}",
        "en": "🎬 <b>Platforms you can download from</b>\n\n👑 {plan} — {platforms}",
    },
    "platform_not_in_plan": {
        "my": (
            "🔒 <b>{platform}</b> က <b>{plan}</b> အစီအစဉ်မှာ မပါပါဘူး။\n"
            "/platforms နဲ့ ရနိုင်တဲ့ platform တွေ ကြည့်ပါ — "
            "/premium နဲ့ အစီအစဉ် မြှင့်နိုင်ပါတယ်။"
        ),
        "en": (
            "🔒 <b>{platform}</b> is not included in the <b>{plan}</b> plan.\n"
            "Send /platforms to see what you can download, or /premium to upgrade."
        ),
    },
    "premium_unlimited": {
        "my": "ကန့်သတ်ချက် မရှိဘူး",
        "en": "Unlimited",
    },
    "premium_pay_header": {
        "my": "💳 <b>ငွေပေးချေနည်း</b>",
        "en": "💳 <b>Payment methods</b>",
    },
    "premium_pay_line": {
        "my": "• <b>{method}</b> — <code>{account}</code>",
        "en": "• <b>{method}</b> — <code>{account}</code>",
    },
    "premium_status_line": {
        "my": "✅ လက်ရှိ အစီအစဉ် — <b>{plan}</b> (ကုန်မည့်ရက် {until})",
        "en": "✅ Current plan — <b>{plan}</b> (until {until})",
    },
    "premium_free_line": {
        "my": "📦 လက်ရှိ — Free plan",
        "en": "📦 Current — Free plan",
    },
    "premium_buy_button": {
        "my": "⭐ {name} — {ks} Ks / {usdt} USDT ဝယ်မယ်",
        "en": "⭐ {name} — {ks} Ks / {usdt} USDT",
    },
    "premium_back": {"my": "⬅️ နောက်သို့", "en": "⬅️ Back"},
    "premium_plan_summary": {
        "my": (
            "⭐ <b>{name}</b>\n"
            "• ရက် — {days} ရက်\n"
            "• ဒေါင်းလုဒ် — {limit}\n"
            "• ဈေးနှုန်း — {ks} Ks / {usdt} USDT"
        ),
        "en": (
            "⭐ <b>{name}</b>\n"
            "• Days — {days}\n"
            "• Downloads — {limit}\n"
            "• Price — {ks} Ks / {usdt} USDT"
        ),
    },
    "premium_choose_method": {
        "my": "ငွေပေးချေနည်း ရွေးပါ —",
        "en": "Choose how you will pay —",
    },
    "premium_pay_instructions": {
        "my": (
            "💳 <b>{method}</b>\n\n"
            "<b>{plan}</b> အတွက် <b>{price}</b> ကို အောက်က အကောင့်သို့ လွှဲပြီး "
            "ပြေစာ (screenshot) ကို ဒီ chat ထဲ ပို့ပါ။\n\n"
            "<code>{account}</code>\n\n"
            "ပယ်ဖျက်ချင်ရင် /cancel ပို့ပါ။"
        ),
        "en": (
            "💳 <b>{method}</b>\n\n"
            "Send <b>{price}</b> for <b>{plan}</b> to the account below, then send "
            "the receipt (screenshot) to this chat.\n\n"
            "<code>{account}</code>\n\n"
            "Send /cancel to cancel."
        ),
    },
    "premium_receipt_sent": {
        "my": "📨 ပြေစာ ပို့ပြီးပါပြီ — ပိုင်ရှင် အတည်ပြုပေးရင် Premium စသုံးနိုင်ပါပြီ။",
        "en": "📨 Receipt sent — you can start using Premium once the owner approves it.",
    },
    "premium_request_caption": {
        "my": (
            "💳 <b>Premium ငွေပေးချေမှု</b>\n\n"
            "• User — {name} (<code>{user_id}</code>)\n"
            "• အစီအစဉ် — {plan}\n"
            "• နည်းလမ်း — {method}\n"
            "• ငွေ — {price}"
        ),
        "en": (
            "💳 <b>Premium payment</b>\n\n"
            "• User — {name} (<code>{user_id}</code>)\n"
            "• Plan — {plan}\n"
            "• Method — {method}\n"
            "• Amount — {price}"
        ),
    },
    "premium_approve": {"my": "✅ အတည်ပြု", "en": "✅ Approve"},
    "premium_reject": {"my": "❌ ပယ်", "en": "❌ Reject"},
    "premium_activated": {
        "my": "🎉 <b>{plan}</b> စတင်သုံးနိုင်ပါပြီ — {until} အထိ။",
        "en": "🎉 <b>{plan}</b> is active until {until}.",
    },
    "premium_rejected": {
        "my": "❌ ပြေစာကို အတည်မပြုနိုင်ပါဘူး — /premium နဲ့ ပြန်စမ်းနိုင်ပါတယ်။",
        "en": "❌ The payment could not be confirmed — try again with /premium.",
    },
    "premium_approved_note": {
        "my": "✅ အတည်ပြုပြီး — {until} အထိ",
        "en": "✅ Approved — until {until}",
    },
    "premium_rejected_note": {"my": "❌ ပယ်လိုက်ပြီ", "en": "❌ Rejected"},
    "admin_open_button": {
        "my": "📊 Admin Panel ဖွင့်ရန်",
        "en": "📊 Open Admin Panel",
    },
    "admin_open_browser": {
        "my": "🌐 Browser မှာ ဖွင့်ရန်",
        "en": "🌐 Open in browser",
    },
    "premium_reject_reason_ask": {
        "my": "❌ ပယ်ရတဲ့ အကြောင်းပြချက်ကို ရိုက်ထည့်ပြီး ပို့ပါ — ဝယ်သူဆီ ချက်ချင်း ပို့ပေးမယ်။",
        "en": "❌ Type the reason for rejecting, then send it — it goes straight to the buyer.",
    },
    "premium_reject_reason_done": {
        "my": "✅ ပယ်ပြီး ဝယ်သူဆီ အကြောင်းပြချက် ပို့ပြီးပါပြီ။",
        "en": "✅ Rejected and the reason was sent to the buyer.",
    },
    "premium_rejected_reason_line": {
        "my": "\n\n📝 အကြောင်းပြချက် — {reason}",
        "en": "\n\n📝 Reason — {reason}",
    },
    "premium_expired": {
        "my": "⌛ ဒီတောင်းဆိုမှုက သက်တမ်းကုန်သွားပါပြီ။",
        "en": "⌛ This request has expired.",
    },
    "premium_cancelled": {
        "my": "↩️ ငွေပေးချေမှု ပယ်ဖျက်ပြီးပါပြီ။",
        "en": "↩️ Payment cancelled.",
    },
    "premium_expiring": {
        "my": "⏳ <b>{plan}</b> သက်တမ်း {until} မှာ ကုန်မည် — ဆက်သုံးချင်ရင် /premium နဲ့ ဝယ်နိုင်ပါတယ်။",
        "en": "⏳ Your <b>{plan}</b> ends on {until} — send /premium to renew it.",
    },
    "premium_expired_notice": {
        "my": "⌛ <b>{plan}</b> သက်တမ်း ကုန်သွားပါပြီ — Free plan ပြန်ဖြစ်သွားပြီ။ ဆက်သုံးချင်ရင် /premium ပို့ပါ။",
        "en": "⌛ Your <b>{plan}</b> has ended — you are back on the Free plan. Send /premium to continue.",
    },
    "grant_sub_usage": {
        "my": (
            "📊 အသုံးပြုနည်း — /grantsub &lt;user_id&gt; &lt;days&gt; [premium|vip]\n"
            "ဖျက်ချင်ရင် /remsub &lt;user_id&gt; · စာရင်းကြည့်ရန် /subs"
        ),
        "en": (
            "📊 Usage — /grantsub &lt;user_id&gt; &lt;days&gt; [premium|vip]\n"
            "To remove — /remsub &lt;user_id&gt; · To list — /subs"
        ),
    },
    "grant_sub_bad_days": {
        "my": "❌ ရက်က 1 မှ 3650 အတွင်း ဖြစ်ရမယ်။",
        "en": "❌ Days must be between 1 and 3650.",
    },
    "grant_sub_done": {
        "my": "✅ <code>{user_id}</code> — <b>{plan}</b> {days} ရက် ({until} အထိ) ပေးပြီးပါပြီ။",
        "en": "✅ <code>{user_id}</code> — <b>{plan}</b> for {days} days (until {until}).",
    },
    "grant_sub_unknown_plan": {
        "my": "❌ အစီအစဉ် မရှိပါ — စာရင်းထဲက အစီအစဉ်တစ်ခုကို ရွေးပါ။",
        "en": "❌ Unknown plan — pick a plan from the list.",
    },
    "subscription_extended": {
        "my": "✅ <b>{plan}</b> သက်တမ်းကို {days} ရက် တိုးပြီးပါပြီ — {until} အထိ။",
        "en": "✅ Your <b>{plan}</b> subscription was extended by {days} days — until {until}.",
    },
    "error_alert_title": {
        "my": "🚨 <b>Bot Error အသိပေးချက်</b>",
        "en": "🚨 <b>Bot Error Alert</b>",
    },
    "error_alert_line": {
        "my": "⏰ {time}\n🧩 {logger}\n📝 {message}",
        "en": "⏰ {time}\n🧩 {logger}\n📝 {message}",
    },
    "error_alert_more": {
        "my": "🔁 ဒီအချိန်အတွင်း အမှား {count} ခု ဖြစ်ခဲ့သည်။",
        "en": "🔁 {count} errors occurred in this window.",
    },
    "remsub_usage": {
        "my": "📊 အသုံးပြုနည်း — /remsub &lt;user_id&gt;",
        "en": "📊 Usage — /remsub &lt;user_id&gt;",
    },
    "remsub_done": {
        "my": "✅ <code>{user_id}</code> ရဲ့ subscription ဖျက်ပြီးပါပြီ။",
        "en": "✅ Removed the subscription of <code>{user_id}</code>.",
    },
    "remsub_missing": {
        "my": "📊 <code>{user_id}</code> မှာ subscription မရှိပါ။",
        "en": "📊 <code>{user_id}</code> has no subscription.",
    },
    "subs_empty": {
        "my": "📊 လက်ရှိ subscriber မရှိပါ။",
        "en": "📊 No active subscribers.",
    },
    "subs_header": {
        "my": "👑 <b>လက်ရှိ subscribers</b>",
        "en": "👑 <b>Active subscribers</b>",
    },
    "subs_line": {
        "my": "{index}. <code>{user_id}</code> — {plan} — {until} အထိ",
        "en": "{index}. <code>{user_id}</code> — {plan} — until {until}",
    },
    "setpremium_usage": {
        "my": (
            "⚙️ အသုံးပြုနည်း —\n"
            "• /setpremium free limit [တစ်လ အရေအတွက်] (0 = ကန့်သတ်ချက် မရှိ)\n"
            "• /setpremium [premium|vip] price [Ks]\n"
            "• /setpremium [premium|vip] usdt [USDT]\n"
            "• /setpremium [premium|vip] days [ရက်]\n"
            "• /setpremium [premium|vip] limit [တစ်လ အရေအတွက်] (0 = ကန့်သတ်ချက် မရှိ)\n"
            "• /setpremium [free|premium|vip] platforms [youtube,tiktok,direct|all|none]\n"
            "• /setpremium pay kbzpay|wavepay|binance [အကောင့်/နံပါတ်]\n"
            "• QR ဓာတ်ပုံ — caption မှာ /setpremium qr kbzpay|wavepay|binance (ဖျက်ရန် /setpremium qr &lt;method&gt; del)\n"
            "လက်ရှိ ကြည့်ရန် — /setpremium"
        ),
        "en": (
            "⚙️ Usage —\n"
            "• /setpremium free limit [count per month] (0 = unlimited)\n"
            "• /setpremium [premium|vip] price [Ks]\n"
            "• /setpremium [premium|vip] usdt [USDT]\n"
            "• /setpremium [premium|vip] days [days]\n"
            "• /setpremium [premium|vip] limit [count per month] (0 = unlimited)\n"
            "• /setpremium [free|premium|vip] platforms [youtube,tiktok,direct|all|none]\n"
            "• /setpremium pay kbzpay|wavepay|binance [account]\n"
            "• QR photo — caption /setpremium qr kbzpay|wavepay|binance (remove with /setpremium qr &lt;method&gt; del)\n"
            "To see the current settings — /setpremium"
        ),
    },
    "setpremium_header": {
        "my": "⚙️ <b>လက်ရှိ Premium ဆက်တင်</b>",
        "en": "⚙️ <b>Current Premium settings</b>",
    },
    "setpremium_done": {
        "my": (
            "✅ <b>{name}</b> — {field} ကို {value} ပြောင်းပြီးပါပြီ။\n"
            "/premium စာမျက်နှာမှာ ချက်ချင်း ပေါ်ပါပြီ။"
        ),
        "en": (
            "✅ <b>{name}</b> — {field} is now {value}.\n"
            "It shows on /premium right away."
        ),
    },
    "setpremium_pay_done": {
        "my": "✅ <b>{method}</b> အကောင့်ကို <code>{account}</code> ပြောင်းပြီးပါပြီ။",
        "en": "✅ <b>{method}</b> account set to <code>{account}</code>.",
    },
    "setpremium_qr_usage": {
        "my": (
            "📷 QR ကုဒ် ဓာတ်ပုံကို caption မှာ /setpremium qr kbzpay|wavepay|binance "
            "ရေးပြီး ပို့ပါ။\nဖျက်ရန် — /setpremium qr &lt;method&gt; del"
        ),
        "en": (
            "📷 Send the QR code photo with the caption "
            "/setpremium qr kbzpay|wavepay|binance\nTo remove — /setpremium qr &lt;method&gt; del"
        ),
    },
    "setpremium_qr_done": {
        "my": "✅ <b>{method}</b> QR ကုဒ် ဓာတ်ပုံ သိမ်းပြီးပါပြီ — ချက်ချင်း အသက်ဝင်ပါပြီ။",
        "en": "✅ <b>{method}</b> QR code image saved — it is live right away.",
    },
    "setpremium_qr_deleted": {
        "my": "✅ <b>{method}</b> QR ကုဒ် ဓာတ်ပုံ ဖျက်ပြီးပါပြီ။",
        "en": "✅ <b>{method}</b> QR code image removed.",
    },
    "setpremium_qr_missing": {
        "my": "📊 <b>{method}</b> မှာ QR ကုဒ် ဓာတ်ပုံ မရှိပါ။",
        "en": "📊 <b>{method}</b> has no QR code image.",
    },
    "setpremium_bad": {
        "my": "❌ တန်ဖိုး မမှန်ပါ — /setpremium နဲ့ အသုံးပြုနည်း ကြည့်ပါ။",
        "en": "❌ Invalid value — send /setpremium to see how to use it.",
    },
    "subhistory_header": {
        "my": "🧾 <b>နောက်ဆုံး ငွေပေးချေမှု မှတ်တမ်း</b> (၅၀ ခုအထိ)",
        "en": "🧾 <b>Recent payments</b> (last 50)",
    },
    "subhistory_empty": {
        "my": "🧾 အတည်ပြုထားတဲ့ ငွေပေးချေမှု မရှိသေးပါ။",
        "en": "🧾 No approved payments yet.",
    },
    "payment_line": {
        "my": "{index}. <code>{user_id}</code> — {plan} · {days} ရက် · {method} · {at}",
        "en": "{index}. <code>{user_id}</code> — {plan} · {days} days · {method} · {at}",
    },
    "payment_rejected_line": {
        "my": (
            "{index}. <code>{user_id}</code> — ❌ {plan} · {days} ရက် · {method} · {at}\n"
            "   📝 {reason}"
        ),
        "en": (
            "{index}. <code>{user_id}</code> — ❌ {plan} · {days} days · {method} · {at}\n"
            "   📝 {reason}"
        ),
    },
    "payment_slip_button": {
        "my": "🧾 ပြေစာ",
        "en": "🧾 Receipt",
    },
    "payment_slip_missing": {
        "my": "🧾 ဒီပြေစာကို မတွေ့တော့ပါ — /subhistory ကို ပြန်ခေါ်ပါ။",
        "en": "🧾 That receipt is no longer available — send /subhistory again.",
    },
    "payment_slip_failed": {
        "my": "❌ ပြေစာကို ပြန်ပို့လို့ မရပါ။",
        "en": "❌ Could not resend the receipt.",
    },
    "mypayments_header": {
        "my": "🧾 <b>သင့် ငွေပေးချေမှု မှတ်တမ်း</b>",
        "en": "🧾 <b>Your payments</b>",
    },
    "mypayments_empty": {
        "my": "🧾 ဝယ်ထားတဲ့ မှတ်တမ်း မရှိသေးပါ။",
        "en": "🧾 You have no payments yet.",
    },
    "mypayments_line": {
        "my": "{index}. {plan} · {days} ရက် · {method} · {at}",
        "en": "{index}. {plan} · {days} days · {method} · {at}",
    },
    "mypayments_rejected_line": {
        "my": "{index}. ❌ {plan} · {days} ရက် · {method} · {at}\n   📝 {reason}",
        "en": "{index}. ❌ {plan} · {days} days · {method} · {at}\n   📝 {reason}",
    },
    "substats_header": {
        "my": "📊 <b>ငွေဝင်မှု စုစုပေါင်း</b>",
        "en": "📊 <b>Revenue summary</b>",
    },
    "substats_empty": {
        "my": "📊 အတည်ပြုထားတဲ့ ငွေပေးချေမှု မရှိသေးပါ။",
        "en": "📊 No approved payments yet.",
    },
    "substats_total_line": {
        "my": "• စုစုပေါင်း — {count} ခု · {money}",
        "en": "• Total — {count} · {money}",
    },
    "substats_today_line": {
        "my": "• ဒီနေ့ — {count} ခု · {money}",
        "en": "• Today — {count} · {money}",
    },
    "substats_month_line": {
        "my": "• ဒီလ — {count} ခု · {money}",
        "en": "• This month — {count} · {money}",
    },
    "substats_plan_header": {
        "my": "⭐ <b>အစီအစဉ်အလိုက်</b>",
        "en": "⭐ <b>By plan</b>",
    },
    "substats_method_header": {
        "my": "💳 <b>ငွေပေးချေနည်းအလိုက်</b>",
        "en": "💳 <b>By payment method</b>",
    },
    "substats_line": {
        "my": "• {name} — {count} ခု · {money}",
        "en": "• {name} — {count} · {money}",
    },
    "subhistory_usage": {
        "my": (
            "🧾 /subhistory — နောက်ဆုံး ၅၀ ခု\n"
            "/subhistory &lt;user_id&gt; — တစ်ဦးချင်း စစ်ထုတ်ရန်\n"
            "/subhistory export — CSV ဖိုင်အနေနဲ့ ရယူရန်"
        ),
        "en": (
            "🧾 /subhistory — last 50 payments\n"
            "/subhistory &lt;user_id&gt; — filter one user\n"
            "/subhistory export — get a CSV file"
        ),
    },
    "subhistory_user_header": {
        "my": "🧾 <code>{user_id}</code> ရဲ့ ငွေပေးချေမှု မှတ်တမ်း",
        "en": "🧾 Payments of <code>{user_id}</code>",
    },
    "subhistory_user_empty": {
        "my": "📊 <code>{user_id}</code> မှာ ငွေပေးချေမှု မှတ်တမ်း မရှိပါ။",
        "en": "📊 <code>{user_id}</code> has no payments.",
    },
    "subhistory_export_caption": {
        "my": "🧾 ငွေပေးချေမှု မှတ်တမ်း — {count} ခု",
        "en": "🧾 Payment history — {count} records",
    },
    "promocode_usage": {
        "my": (
            "🎟 အသုံးပြုနည်း —\n"
            "/promocode add &lt;code&gt; &lt;percent&gt; [အကြိမ်] [ရက်] — ကုဒ်အသစ်\n"
            "/promocode list — စာရင်းကြည့်ရန်\n"
            "/promocode stats — အသုံးပြုမှု စာရင်း\n"
            "/promocode del &lt;code&gt; — ဖျက်ရန် (percent = 1 မှ 99 · အကြိမ်/ရက် = 1 မှ အထက်)"
        ),
        "en": (
            "🎟 Usage —\n"
            "/promocode add &lt;code&gt; &lt;percent&gt; [uses] [days] — new code\n"
            "/promocode list — show codes\n"
            "/promocode stats — usage report\n"
            "/promocode del &lt;code&gt; — remove a code (percent = 1 to 99 · uses/days = 1 or more)"
        ),
    },
    "promostats_header": {
        "my": "📊 <b>ပရိုမိုကုဒ် အသုံးပြုမှု</b>",
        "en": "📊 <b>Promo code usage</b>",
    },
    "promostats_empty": {
        "my": "📊 ပရိုမိုကုဒ် သုံးထားတာ မရှိသေးပါ။",
        "en": "📊 No promo code has been used yet.",
    },
    "promostats_line": {
        "my": "• <code>{code}</code> — {count} ခု · လျှော့ပေးထား {money}",
        "en": "• <code>{code}</code> — {count} use(s) · discount {money}",
    },
    "top_header": {
        "my": "🏆 <b>ထိပ်တန်း စာရင်း</b>",
        "en": "🏆 <b>Top lists</b>",
    },
    "top_inviters_header": {
        "my": "🤝 <b>မိတ်ဆက်သူ အများဆုံး</b>",
        "en": "🤝 <b>Most invites</b>",
    },
    "top_spenders_header": {
        "my": "💰 <b>ငွေအများဆုံးသုံးသူ</b>",
        "en": "💰 <b>Top spenders</b>",
    },
    "top_inviter_line": {
        "my": "{index}. user {user_id} — ဖိတ်ခဲ့ {count} ဦး",
        "en": "{index}. user {user_id} — {count} invited",
    },
    "top_spender_line": {
        "my": "{index}. user {user_id} — {money}",
        "en": "{index}. user {user_id} — {money}",
    },
    "top_empty": {
        "my": "မရှိသေးပါ။",
        "en": "None yet.",
    },
    "promocode_bad_percent": {
        "my": "❌ ရာခိုင်နှုန်းက 1 မှ 99 အတွင်း ဖြစ်ရမယ်။",
        "en": "❌ The percent must be between 1 and 99.",
    },
    "promocode_bad_limit": {
        "my": "❌ အကြိမ်နဲ့ ရက်ကို 1 မှ 3650 အတွင်း ကိန်းဂဏန်းနဲ့ ထည့်ပါ။",
        "en": "❌ Uses must be 1 or more and days must be between 1 and 3650.",
    },
    "promocode_uses_part": {
        "my": " · {remaining}/{max_uses} ကြိမ်",
        "en": " · {remaining}/{max_uses} uses",
    },
    "promocode_expires_part": {
        "my": " · {date} အထိ",
        "en": " · until {date}",
    },
    "promocode_over_part": {
        "my": " · ကုန်သွားပြီ",
        "en": " · used up",
    },
    "promocode_added": {
        "my": "✅ ပရိုမိုကုဒ် <code>{code}</code> — {percent}% လျှော့စျေး သိမ်းပြီးပါပြီ။",
        "en": "✅ Promo code <code>{code}</code> — {percent}% off saved.",
    },
    "promocode_deleted": {
        "my": "✅ ပရိုမိုကုဒ် <code>{code}</code> ဖျက်ပြီးပါပြီ။",
        "en": "✅ Promo code <code>{code}</code> removed.",
    },
    "promocode_missing": {
        "my": "📊 ပရိုမိုကုဒ် <code>{code}</code> မရှိပါ။",
        "en": "📊 Promo code <code>{code}</code> does not exist.",
    },
    "promocode_empty": {
        "my": "🎟 ပရိုမိုကုဒ် မရှိသေးပါ။",
        "en": "🎟 No promo codes yet.",
    },
    "promocode_header": {
        "my": "🎟 <b>ပရိုမိုကုဒ်များ</b>",
        "en": "🎟 <b>Promo codes</b>",
    },
    "promocode_line": {
        "my": "• <code>{code}</code> — {percent}% လျှော့",
        "en": "• <code>{code}</code> — {percent}% off",
    },
    "promocode_invalid": {
        "my": "❌ ပရိုမိုကုဒ် မမှန်ပါ။",
        "en": "❌ Invalid promo code.",
    },
    "premium_promo_button": {
        "my": "🎟 ပရိုမိုကုဒ်",
        "en": "🎟 Promo code",
    },
    "premium_trial_button": {
        "my": "🎁 {days} ရက် အခမဲ့ စမ်းမယ်",
        "en": "🎁 Try {days} days free",
    },
    "premium_trial_started": {
        "my": "🎁 <b>{plan}</b> အစမ်း စတင်ပါပြီ — {until} အထိ။",
        "en": "🎁 Your <b>{plan}</b> trial has started — until {until}.",
    },
    "premium_trial_used": {
        "my": "🎁 အစမ်းကို တစ်ခါ ယူပြီးပါပြီ — ထပ်ယူလို့မရပါဘူး။",
        "en": "🎁 You have already used your free trial.",
    },
    "premium_trial_has_plan": {
        "my": "⭐ လက်ရှိ အစီအစဉ် ရှိနေသေးတာမို့ အစမ်းကို သက်တမ်းကုန်မှ စနိုင်ပါတယ်။",
        "en": "⭐ You already have an active plan — you can start the trial after it ends.",
    },
    "premium_promo_prompt": {
        "my": "🎟 ပရိုမိုကုဒ် ရိုက်ထည့်ပြီး ပို့ပါ။",
        "en": "🎟 Send your promo code.",
    },
    "premium_promo_applied": {
        "my": "🎟 ပရိုမိုကုဒ် <code>{code}</code> — {percent}% လျှော့စျေး ရပါပြီ။",
        "en": "🎟 Promo code <code>{code}</code> — {percent}% off applied.",
    },
    "premium_promo_active": {
        "my": "🎟 ပရိုမိုကုဒ် <code>{code}</code> — {percent}% လျှော့စျေး",
        "en": "🎟 Promo code <code>{code}</code> — {percent}% off",
    },
    "premium_request_promo_line": {
        "my": "• ပရိုမိုကုဒ် — <code>{code}</code> ({percent}% လျှော့)",
        "en": "• Promo code — <code>{code}</code> ({percent}% off)",
    },
    "redeem_usage": {
        "my": "🎁 /redeem &lt;ကုဒ်&gt; ပို့ပြီး လက်ဆောင် Premium/VIP ကုဒ်ကို ရယူပါ။",
        "en": "🎁 Send /redeem &lt;code&gt; to claim a gift Premium/VIP code.",
    },
    "redeem_invalid": {
        "my": "❌ ဒီကုဒ်ကို မတွေ့ပါဘူး။ ကုဒ်မှန်အောင် ပြန်စစ်ပါ။",
        "en": "❌ Code not found. Please check the code and try again.",
    },
    "redeem_used_up": {
        "my": "⌛ ဒီကုဒ်ကို အသုံးပြုနိုင်စွမ်း ကုန်သွားပါပြီ။",
        "en": "⌛ This code has reached its use limit.",
    },
    "redeem_expired": {
        "my": "📅 ဒီကုဒ်ရဲ့ သက်တမ်း ကုန်သွားပါပြီ။",
        "en": "📅 This code has expired.",
    },
    "redeem_bad_plan": {
        "my": "⚠️ ဒီကုဒ်ရဲ့ အစီအစဉ်ကို မရနိုင်တော့ပါဘူး။",
        "en": "⚠️ The plan for this code is no longer available.",
    },
    "redeem_success": {
        "my": "🎁 <b>လက်ဆောင်ကုဒ် ရပါပြီ!</b>\n\n{plan} {days} ရက် — {until} အထိ ရသွားပါပြီ။",
        "en": "🎁 <b>Gift code redeemed!</b>\n\n{plan} for {days} days — valid until {until}.",
    },
    "clear_usage": {
        "my": (
            "🧹 /clear history • /clear follows • /clear all "
            "ထဲက တစ်ခုကို ပို့ပါ။"
        ),
        "en": (
            "🧹 Send one of /clear history, /clear follows "
            "or /clear all."
        ),
    },
    "clear_nothing": {
        "my": "🧹 ဖျက်စရာ မရှိပါဘူး။",
        "en": "🧹 There was nothing to clear.",
    },
    "clear_history": {
        "my": "🧹 မှတ်တမ်း {count} ခုကို ဖျက်လိုက်ပါပြီ။",
        "en": "🧹 Cleared {count} history item(s).",
    },
    "clear_follows": {
        "my": "🧹 🔔 follow {count} ခုကို ဖျက်လိုက်ပါပြီ။",
        "en": "🧹 Cleared {count} followed link(s).",
    },
    "clear_all": {
        "my": (
            "🧹 အားလုံး ဖျက်လိုက်ပါပြီ — မှတ်တမ်း {history} ခု • "
            "🔔 follow {follows} ခု"
        ),
        "en": (
            "🧹 Cleared everything — {history} history item(s) • "
            "{follows} followed link(s)"
        ),
    },
    "feedback_usage": {
        "my": "📝 /feedback &lt;စာ&gt; ပုံစံနဲ့ ပိုင်ရှင်ဆီ ပို့ပါ။",
        "en": "📝 Send /feedback &lt;message&gt; to reach the owner.",
    },
    "feedback_sent": {
        "my": "✅ ပိုင်ရှင်ဆီ ပို့ပြီးပါပြီ။",
        "en": "✅ Sent to the owner.",
    },
    "feedback_failed": {
        "my": "⚠️ ပို့လို့ မရပါဘူး — ခဏနေပြီး ထပ်စမ်းပါ။",
        "en": "⚠️ Could not send — please try again shortly.",
    },
    "feedback_to_owner": {
        "my": (
            "📝 <b>အသုံးပြုသူဆီက စာ</b>\n\n"
            "👤 {name} (ID <code>{user_id}</code>)\n\n"
            "{text}\n\n"
            "↩️ ပြန်ဖို့: /reply {user_id} &lt;စာ&gt;"
        ),
        "en": (
            "📝 <b>Message from a user</b>\n\n"
            "👤 {name} (ID <code>{user_id}</code>)\n\n"
            "{text}\n\n"
            "↩️ To answer: /reply {user_id} &lt;message&gt;"
        ),
    },
    "reply_usage": {
        "my": "↩️ /reply &lt;user_id&gt; &lt;စာ&gt; ပုံစံနဲ့ ပို့ပါ။",
        "en": "↩️ Send /reply &lt;user_id&gt; &lt;message&gt;.",
    },
    "reply_sent": {
        "my": "✅ {user_id} ဆီ ပို့ပြီးပါပြီ။",
        "en": "✅ Delivered to {user_id}.",
    },
    "reply_failed": {
        "my": "⚠️ {user_id} ဆီ ပို့လို့ မရပါဘူး — အသုံးပြုသူက bot ကို ပိတ်ထားနိုင်ပါတယ်။",
        "en": "⚠️ Could not deliver to {user_id} — the user may have blocked the bot.",
    },
    "reply_to_user": {
        "my": "📬 <b>ပိုင်ရှင်ဆီက ပြန်စာ</b>\n\n{text}",
        "en": "📬 <b>Reply from the owner</b>\n\n{text}",
    },
    "queue_empty": {
        "my": "📋 တန်းစီနေတာ မရှိပါဘူး။",
        "en": "📋 Nothing is downloading or queued right now.",
    },
    "queue_title": {
        "my": "📋 <b>ဒေါင်းလုဒ် တန်းစီနေမှု</b>",
        "en": "📋 <b>Download queue</b>",
    },
    "batch_header": {
        "my": "📋 <b>လင့်စာရင်း {done}/{total}</b>",
        "en": "📋 <b>Link list {done}/{total}</b>",
    },
    "batch_more": {
        "my": "… {count} ခု",
        "en": "… {count} more",
    },
    "summary_more": {
        "my": "… နောက်ထပ် {count} ခု",
        "en": "… {count} more",
    },
    "batch_skipped": {
        "my": "ကျော်",
        "en": "skipped",
    },
    "queue_skipped_header": {
        "my": "⏭ <b>ကျော်သွားတဲ့ လင့် — {count} ခု</b>",
        "en": "⏭ <b>Skipped links — {count}</b>",
    },
    "queue_running_header": {
        "my": "▶️ <b>လက်ရှိ ဒေါင်းလုဒ်လုပ်နေတာ — {count} ခု</b>",
        "en": "▶️ <b>Downloading now — {count}</b>",
    },
    "queue_waiting_header": {
        "my": "⏳ <b>တန်းစီနေတာ — {count} ခု</b>",
        "en": "⏳ <b>Waiting — {count}</b>",
    },
    "queue_running_line": {
        "my": "▶️ {title}\n   {detail}",
        "en": "▶️ {title}\n   {detail}",
    },
    "queue_waiting_line": {
        "my": "{position}. {title}",
        "en": "{position}. {title}",
    },
    "queue_owner": {
        "my": " (ID {user_id})",
        "en": " (ID {user_id})",
    },
    "queue_stage_downloading": {
        "my": "⬇️ ဒေါင်းလုဒ်လုပ်နေတယ်",
        "en": "⬇️ downloading",
    },
    "queue_stage_converting": {
        "my": "🔄 ဖိုင်ကို ပြင်ဆင်နေတယ်",
        "en": "🔄 preparing the file",
    },
    "queue_stage_uploading": {
        "my": "📤 ပို့နေတယ်",
        "en": "📤 uploading",
    },
    "queue_stage_starting": {
        "my": "🔎 စစ်ဆေးနေတယ်",
        "en": "🔎 checking the link",
    },
    "queue_stop_button": {
        "my": "🛑 {title}",
        "en": "🛑 {title}",
    },
    "queue_stop_gone": {
        "my": "🛑 ဒီဒေါင်းလုဒ် ပြီးသွားပါပြီ။",
        "en": "🛑 That download has already finished.",
    },
    "link_file_reading": {
        "my": "📄 ဖိုင်ထဲက လင့်တွေကို ဖတ်နေတယ်…",
        "en": "📄 Reading links from the file…",
    },
    "link_file_error": {
        "my": "⚠️ ဖိုင်ကို ဖတ်လို့ မရပါဘူး။",
        "en": "⚠️ Could not read the file.",
    },
    "link_file_empty": {
        "my": "📄 ဖိုင်ထဲမှာ လင့် မတွေ့ပါဘူး။",
        "en": "📄 No links found in the file.",
    },
    "menu_settings": {
        "my": "သတ်မှတ်ချက်",
        "en": "Settings",
    },
    "menu_usage": {
        "my": "အသုံးပြုမှု",
        "en": "Usage",
    },
    "menu_history": {
        "my": "မှတ်တမ်း",
        "en": "History",
    },
    "menu_queue": {
        "my": "တန်းစီ",
        "en": "Queue",
    },
    "menu_language": {
        "my": "ဘာသာစကား",
        "en": "Language",
    },
    "again_button": {
        "my": "🔁 ရွေးချယ်စရာ",
        "en": "🔁 More options",
    },
    "retry_button": {
        "my": "🔄 ထပ်စမ်း",
        "en": "🔄 Try again",
    },
    "retry_expired": {
        "my": "⏱ ဒီခလုတ် သက်တမ်းကုန်သွားပါပြီ။ /retry နဲ့ ပြန်စမ်းကြည့်ပါ။",
        "en": "⏱ This button has expired. Send /retry to try again.",
    },
    "profile_short": {
        "my": "လင့်ပို့ရုံနဲ့ ဗီဒီယို/အသံ/ဖိုင် ဒေါင်းလုဒ်ဘော့ — YouTube, TikTok, Facebook, Instagram, X, Pinterest, Drive",
        "en": "Send a link to download video, audio or files — YouTube, TikTok, Facebook, Instagram, X, Pinterest, Drive",
    },
    "profile_description": {
        "my": (
            "📥 လင့်ပို့ရုံနဲ့ ဒေါင်းလုဒ်ရမယ်။\n\n"
            "• ဗီဒီယို — YouTube, TikTok, Facebook, Instagram, X, Vimeo\n"
            "• ပိုစ့်/ဓာတ်ပုံ — Pinterest, Threads, Bluesky, Reddit, Tumblr, Pixiv\n"
            "• ဖိုင် — mp4, mp3, pdf, zip, apk · Google Drive / Dropbox\n"
            "• Playlist · စာတန်းထိုး · MP3 / M4A · အပိုင်းဖြတ်\n"
            "• Telegram က ဗီဒီယို/ဖိုင် — ပို့ရုံနဲ့ ပြန်ပို့မယ်\n\n"
            "စတင်ရန် /start ပို့ပါ။"
        ),
        "en": (
            "📥 Send a link to download.\n\n"
            "• Video — YouTube, TikTok, Facebook, Instagram, X, Vimeo\n"
            "• Posts/photos — Pinterest, Threads, Bluesky, Reddit, Tumblr, Pixiv\n"
            "• Files — mp4, mp3, pdf, zip, apk · Google Drive / Dropbox\n"
            "• Playlist · subtitles · MP3 / M4A · cut a part\n"
            "• Telegram videos/files — forward here\n\n"
            "Send /start to begin."
        ),
    },
    "cmd_start": {"my": "အစပြုရန်", "en": "Start"},
    "cmd_help": {"my": "အသုံးပြုနည်း", "en": "Help"},
    "cmd_search": {
        "my": "စကားလုံးနဲ့ ရှာပြီး ဒေါင်းလုဒ်",
        "en": "Search and download",
    },
    "cmd_settings": {
        "my": "မူလ အရည်အသွေး သတ်မှတ်ချက်",
        "en": "Default quality & bitrate",
    },
    "cmd_queue": {
        "my": "တန်းစီနေတဲ့ ဒေါင်းလုဒ်တွေ",
        "en": "Download queue",
    },
    "cmd_usage": {"my": "ဒီလ အသုံးပြုမှု", "en": "This month's usage"},
    "cmd_platforms": {
        "my": "ရနိုင်တဲ့ platform များ",
        "en": "Platforms you can download",
    },
    "cmd_premium": {"my": "👑 Premium ဝယ်ရန်", "en": "👑 Get Premium"},
    "cmd_redeem": {"my": "🎁 လက်ဆောင်ကုဒ် ရယူရန်", "en": "🎁 Redeem a gift code"},
    "cmd_history": {"my": "မကြာသေးခင် လင့်တွေ", "en": "Recent links"},
    "cmd_invite": {
        "my": "မိတ်ဆက်လင့်နဲ့ အပိုဒေါင်းလုဒ်",
        "en": "Invite friends, earn downloads",
    },
    "cmd_follow": {
        "my": "ချန်နယ်အသစ် စောင့်ကြည့်ရန်",
        "en": "Follow a channel",
    },
    "cmd_tglogin": {
        "my": "ကိုယ်ပိုင် Telegram account ချိတ်ရန်",
        "en": "Link your Telegram account",
    },
    "cmd_tgchats": {
        "my": "ချန်နယ်/ဂရုပ် စာရင်းနဲ့ ဗီဒီယိုတွေ",
        "en": "Your chats and videos",
    },
    "cmd_language": {"my": "ဘာသာစကား ပြောင်းရန်", "en": "Change language"},
    "cmd_mypayments": {
        "my": "ငွေပေးချေမှု မှတ်တမ်း ကြည့်ရန်",
        "en": "Your payment history",
    },
    "cmd_feedback": {"my": "ပိုင်ရှင်ဆီ စာပို့ရန်", "en": "Message the owner"},
    "cmd_clear": {
        "my": "သိမ်းထားတဲ့ မှတ်တမ်း ဖျက်ရန်",
        "en": "Clear saved data",
    },
    "cmd_retry": {
        "my": "မအောင်မြင်ခဲ့တဲ့ လင့်တွေ ပြန်စမ်းရန်",
        "en": "Retry failed links",
    },
    "cmd_export": {
        "my": "မှတ်တမ်းကို CSV ရယူရန်",
        "en": "Export history as CSV",
    },
    "cmd_following": {
        "my": "စောင့်ကြည့်နေတဲ့ ချန်နယ်စာရင်း",
        "en": "Channels I follow",
    },
    "feature_off": {
        "my": "🔒 ဒီ feature ကို ခဏပိတ်ထားပါတယ်။",
        "en": "🔒 This feature is turned off right now.",
    },
}


_OVERRIDES: dict[str, dict[str, str]] = {}


def keys() -> tuple[str, ...]:
    """Every text key the bot can show, in their built-in order."""
    return tuple(_STRINGS.keys())


def default_text(lang: str, key: str) -> str:
    """The built-in text for key in lang."""
    table = _STRINGS[key]
    return table.get(lang) or table[DEFAULT]


def set_overrides(overrides: dict[str, dict[str, str]]) -> None:
    """Replace the admin panel's edited texts; empty means the built-in ones."""
    _OVERRIDES.clear()
    _OVERRIDES.update(overrides)


def current_text(lang: str, key: str) -> str:
    """The text in use: the panel's edit if any, else the built-in one."""
    overrides = _OVERRIDES.get(key)
    if isinstance(overrides, dict):
        edited = overrides.get(lang)
        if isinstance(edited, str) and edited:
            return edited
    return default_text(lang, key)


def is_edited(lang: str, key: str) -> bool:
    overrides = _OVERRIDES.get(key)
    if not isinstance(overrides, dict):
        return False
    edited = overrides.get(lang)
    return isinstance(edited, str) and bool(edited)


def t(lang: str, key: str, /, **fields: object) -> str:
    """The string for key in lang, with fields filled in."""
    template = current_text(lang, key)
    if not fields:
        return template
    try:
        return template.format(**fields)
    except (KeyError, IndexError, ValueError):
        return template
