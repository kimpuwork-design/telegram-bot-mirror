FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    XDG_CACHE_HOME=/tmp/.cache

# ffmpeg: yt-dlp က ဗီဒီယို+အသံ ပေါင်းဖို့နဲ့ MP3 ပြောင်းဖို့ လိုတယ်
# fonts-noto-core: စာတန်းထိုးကို ဗီဒီယိုထဲ ထည့်တဲ့အခါ မြန်မာစာလုံးတွေ ပေါ်ဖို့
# deno: yt-dlp ရဲ့ YouTube JavaScript challenge ကို ဖြေရှင်းဖို့ (မရှိရင်
#       YouTube က "Sign in to confirm you're not a bot" ဆိုပြီး ပိတ်လေ့ရှိတယ်)
# aria2: direct file လင့်တွေကို connection များများနဲ့ ပိုမြန်အောင် ဆွဲဖို့
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg aria2 ca-certificates fonts-noto-core curl unzip \
 && rm -rf /var/lib/apt/lists/*

RUN ARCH="$(dpkg --print-architecture)" \
 && case "$ARCH" in \
      amd64) DENO_ARCH=x86_64 ;; \
      arm64) DENO_ARCH=aarch64 ;; \
      *) echo "unsupported architecture: $ARCH" >&2; exit 1 ;; \
    esac \
 && curl -fsSL -o /tmp/deno.zip \
      "https://github.com/denoland/deno/releases/latest/download/deno-${DENO_ARCH}-unknown-linux-gnu.zip" \
 && unzip /tmp/deno.zip -d /usr/local/bin \
 && chmod +x /usr/local/bin/deno \
 && rm /tmp/deno.zip \
 && deno --version

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "bot.py"]
