FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    XDG_CACHE_HOME=/tmp/.cache

# ffmpeg: yt-dlp က ဗီဒီယို+အသံ ပေါင်းဖို့နဲ့ MP3 ပြောင်းဖို့ လိုတယ်
# fonts-noto-core: စာတန်းထိုးကို ဗီဒီယိုထဲ ထည့်တဲ့အခါ မြန်မာစာလုံးတွေ ပေါ်ဖို့
# deno: yt-dlp ရဲ့ YouTube JavaScript challenge ကို ဖြေရှင်းဖို့ (မရှိရင်
#       YouTube က "Sign in to confirm you're not a bot" ဆိုပြီး ပိတ်လေ့ရှိတယ်)
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates fonts-noto-core curl unzip \
 && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL -o /tmp/deno.zip \
      https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip \
 && unzip /tmp/deno.zip -d /usr/local/bin \
 && chmod +x /usr/local/bin/deno \
 && rm /tmp/deno.zip \
 && deno --version

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "bot.py"]
