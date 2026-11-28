# telegram_bildirim.py
# Telegram üzerinden mesaj göndermek için.
#
# GÜVENLİK: Bot token'ı bir şifre gibidir. Koda YAZMIYORUZ.
# Token, proje klasöründeki .env dosyasında durur ve .gitignore sayesinde
# bu dosya GitHub'a hiçbir zaman gönderilmez.

import os
import requests
from dotenv import load_dotenv

load_dotenv()   # .env dosyasındaki değerleri ortam değişkenlerine yükle

TOKEN = os.getenv("TELEGRAM_TOKEN")      # .env içindeki TELEGRAM_TOKEN
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")  # Mesajın gideceği sohbetin numarası


def mesaj_gonder(metin):
    """Telegram'a mesaj gönderir. Ayarlar eksikse sadece ekrana yazar."""
    if not TOKEN or not CHAT_ID:
        print("[Telegram ayarlı değil, mesaj sadece ekrana yazıldı]", metin)
        return

    adres = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        cevap = requests.post(adres, data={"chat_id": CHAT_ID, "text": metin}, timeout=10)
        cevap.raise_for_status()
    except requests.RequestException:
        # Hata mesajında adres (yani token) görünebileceği için onu yazdırmıyoruz.
        print("Telegram mesajı gönderilemedi. Token ve chat id'yi kontrol et.")
