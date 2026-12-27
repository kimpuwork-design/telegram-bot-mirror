# yt-dlp plugins

ဒီ folder ထဲမှာ yt-dlp plugin တွေ ထည့်နိုင်ပါတယ် — bot စတင်တဲ့အခါ အလိုအလျောက်
load လုပ်ပေးပါတယ်။

Plugin တစ်ခုချင်းစီကို ဒီပုံစံအတိုင်း ထည့်ပါ:

```
yt-dlp-plugins/
  <plugin-name>/
    yt_dlp_plugins/
      extractor/
        myplugin.py
      postprocessor/
        myplugin.py
```

- `extractor/` — site အသစ် ဒါမှမဟုတ် site တစ်ခုအတွက် extractor အစားထိုး
- `postprocessor/` — download ပြီးနောက် ပြုပြင်တဲ့ postprocessor

Plugin code ကို ယုံကြည်ရတာပဲ ထည့်ပါ — load လုပ်တဲ့အခါ code အားလုံး run ပါတယ်။
