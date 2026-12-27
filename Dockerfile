FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    XDG_CACHE_HOME=/tmp/.cache

# ffmpeg: yt-dlp က ဗီဒီယို+အသံ ပေါင်းဖို့နဲ့ MP3 ပြောင်းဖို့ လိုတယ်
# fonts-noto-core: စာတန်းထိုးကို ဗီဒီယိုထဲ ထည့်တဲ့အခါ မြန်မာစာလုံးတွေ ပေါ်ဖို့
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates fonts-noto-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "bot.py"]
