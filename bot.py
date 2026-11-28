# bot.py
# Sürekli çalışan Telegram botu.
#   /ekle <adres> <hedef_fiyat>  -> ürünü takibe al
#   /sil <numara>                -> ürünü takipten çıkar
#   /liste                       -> takip edilen ürünleri göster
#   /kontrol                     -> fiyatları hemen kontrol et
#   /hedef <numara> <yeni_fiyat> -> hedef fiyatı değiştir
#   /gecmis <numara>             -> son fiyatları göster
# Ayrıca her KONTROL_ARALIGI dakikada bir fiyatları kendiliğinden kontrol eder.
#
# Çalıştırmak için:  python bot.py   (Durdurmak için: Ctrl+C)

import asyncio
import logging
import os

import requests
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, filters

import fiyat_cek
import veritabani

load_dotenv()   # .env dosyasındaki gizli bilgileri yükle
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")



VARSAYILAN_DAKIKA = 360   # 6 saat
EN_AZ_DAKIKA = 30         # Siteyi yormamak (ve engellenmemek) için bundan sık kontrol etmiyoruz.


def kontrol_araligini_oku():
    """Kontrol aralığını DAKİKA olarak döndürür.

    Önce .env'deki KONTROL_ARALIGI_DAKIKA'ya bakar. O yoksa eski ayar olan
    KONTROL_ARALIGI_SAAT'i okuyup dakikaya çevirir. İkisi de yoksa 360 dakika (6 saat).
    """
    dakika_yazisi = os.getenv("KONTROL_ARALIGI_DAKIKA")
    saat_yazisi = os.getenv("KONTROL_ARALIGI_SAAT")

    try:
        if dakika_yazisi is not None:
            dakika = float(dakika_yazisi)
        elif saat_yazisi is not None:
            dakika = float(saat_yazisi) * 60   # 1 saat = 60 dakika
        else:
            dakika = VARSAYILAN_DAKIKA
    except ValueError:
        print(f"Kontrol aralığı sayı olmalı, {VARSAYILAN_DAKIKA} dakika kullanılıyor.")
        return VARSAYILAN_DAKIKA

    if dakika < EN_AZ_DAKIKA:
        print(f"Kontrol aralığı en az {EN_AZ_DAKIKA} dakika olabilir, {EN_AZ_DAKIKA} kullanılıyor.")
        return EN_AZ_DAKIKA
    return dakika


KONTROL_ARALIGI = kontrol_araligini_oku()   # dakika

# Ekrana bilgi mesajları yazdırmak için.
logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
# GÜVENLİK: Kütüphanenin istek kayıtları adreste token'ı da yazar.
# Bunları gizliyoruz ki token ekranda veya bir log dosyasında görünmesin.
logging.getLogger("httpx").setLevel(logging.WARNING)


# ---------- Komutlar ----------
# "async def": bu fonksiyonlar beklerken (internet cevabı gibi) botun
# başka işleri yapabilmesini sağlar. Telegram kütüphanesi bu şekilde çalışıyor.

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Merhaba! Komutlar:\n"
        "/ekle <adres> <hedef_fiyat>\n"
        "/sil <numara>\n"
        "/liste\n"
        "/kontrol\n"
        "/hedef <numara> <yeni_fiyat>\n"
        "/gecmis <numara>"
    )


async def ekle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # context.args: komuttan sonra yazılan kelimeler. "/ekle URL 40" -> ["URL", "40"]
    if len(context.args) != 2:
        await update.message.reply_text("Kullanım: /ekle <adres> <hedef_fiyat>")
        return

    # Adresin sonundaki "?..." kısmını atıyoruz (aynı ürün iki kez eklenmesin diye).
    url = fiyat_cek.adresi_temizle(context.args[0])
    try:
        hedef = float(context.args[1].replace(",", "."))   # "40,5" de kabul edilsin
    except ValueError:
        await update.message.reply_text("Hedef fiyat bir sayı olmalı, örn. 40 veya 40.5")
        return

    if not fiyat_cek.adres_izinli_mi(url):
        izinliler = ", ".join(fiyat_cek.IZINLI_SITELER)
        await update.message.reply_text("Şimdilik sadece şu sitelere izin var: " + izinliler)
        return

    # Sayfayı açıp adı ve fiyatı bulabiliyor muyuz, önce bir deneyelim.
    # requests beklerken botu kilitlemesin diye ayrı bir iş parçacığında çalıştırıyoruz.
    try:
        ad, fiyat = await asyncio.to_thread(fiyat_cek.urun_bilgisi_al, url)
    except fiyat_cek.SiteEngelledi:
        await update.message.reply_text(
            "Site bu isteği engelledi (bot koruması). Bu siteyi şimdilik takip edemiyorum."
        )
        return
    except (requests.RequestException, ValueError):
        await update.message.reply_text("Sayfa açılamadı. Adresi kontrol et.")
        return
    if fiyat is None:
        await update.message.reply_text("Bu sayfada fiyat bulamadım.")
        return

    baglanti = veritabani.baglan()
    eklendi = veritabani.urun_ekle(baglanti, ad, url, hedef)
    if eklendi:
        veritabani.fiyat_kaydet(baglanti, url, ad, fiyat)   # İlk fiyatı da kaydet
    baglanti.close()

    if eklendi:
        cevap = f"Eklendi: {ad}\nŞu anki fiyat: {fiyat}, hedef: {hedef}"
        if fiyat <= hedef:
            cevap += "\n🎯 Fiyat zaten hedefin altında!"
        await update.message.reply_text(cevap)
    else:
        await update.message.reply_text("Bu ürün zaten listede.")


async def sil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("Kullanım: /sil <numara>  (numaralar /liste'de yazar)")
        return

    baglanti = veritabani.baglan()
    silindi = veritabani.urun_sil(baglanti, int(context.args[0]))
    baglanti.close()
    await update.message.reply_text("Silindi." if silindi else "Bu numarada bir ürün yok.")


async def liste(update: Update, context: ContextTypes.DEFAULT_TYPE):
    baglanti = veritabani.baglan()
    urunler = veritabani.urunleri_getir(baglanti)
    satirlar = []
    for urun in urunler:
        son = veritabani.son_fiyati_getir(baglanti, urun["url"])
        satirlar.append(f"{urun['id']}. {urun['ad']} | son fiyat: {son} | hedef: {urun['hedef']}")
    baglanti.close()

    if not satirlar:
        await update.message.reply_text("Liste boş. /ekle ile ürün ekleyebilirsin.")
    else:
        await update.message.reply_text("\n".join(satirlar))


async def kontrol(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Kontrol ediliyor...")
    mesajlar = await asyncio.to_thread(fiyat_cek.tum_urunleri_kontrol_et)
    for mesaj in mesajlar:
        await update.message.reply_text(mesaj)
    if not mesajlar:
        await update.message.reply_text("Kontrol bitti, yeni bir fiyat düşüşü yok.")


async def hedef(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 2 or not context.args[0].isdigit():
        await update.message.reply_text("Kullanım: /hedef <numara> <yeni_fiyat>")
        return
    try:
        yeni_hedef = float(context.args[1].replace(",", "."))
    except ValueError:
        await update.message.reply_text("Hedef fiyat bir sayı olmalı, örn. 40 veya 40.5")
        return

    baglanti = veritabani.baglan()
    guncellendi = veritabani.hedef_guncelle(baglanti, int(context.args[0]), yeni_hedef)
    baglanti.close()
    if guncellendi:
        await update.message.reply_text(f"Yeni hedef: {yeni_hedef}")
    else:
        await update.message.reply_text("Bu numarada bir ürün yok.")


async def gecmis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("Kullanım: /gecmis <numara>")
        return

    baglanti = veritabani.baglan()
    urun = veritabani.urun_getir(baglanti, int(context.args[0]))
    if urun is None:
        baglanti.close()
        await update.message.reply_text("Bu numarada bir ürün yok.")
        return
    kayitlar = veritabani.fiyat_gecmisini_getir(baglanti, urun["url"], adet=10)
    baglanti.close()

    satirlar = [f"{urun['ad']} (son {len(kayitlar)} kayıt):"]
    for tarih, fiyat in kayitlar:
        satirlar.append(f"{tarih}  {fiyat}")
    if kayitlar:
        fiyatlar = [fiyat for _, fiyat in kayitlar]
        satirlar.append(f"En düşük: {min(fiyatlar)} | En yüksek: {max(fiyatlar)}")
    await update.message.reply_text("\n".join(satirlar))


# ---------- Otomatik kontrol ----------

async def otomatik_kontrol(context: ContextTypes.DEFAULT_TYPE):
    mesajlar = await asyncio.to_thread(fiyat_cek.tum_urunleri_kontrol_et)
    for mesaj in mesajlar:
        await context.bot.send_message(chat_id=CHAT_ID, text=mesaj)


def main():
    if not TOKEN or not CHAT_ID:
        print("TELEGRAM_TOKEN ve TELEGRAM_CHAT_ID .env dosyasında olmalı. README'ye bak.")
        return

    app = Application.builder().token(TOKEN).build()

    # GÜVENLİK: Bot herkese açıktır, adını bulan herkes ona yazabilir.
    # Bu filtre sayesinde bot sadece SENİN sohbetinden gelen komutlara cevap verir,
    # başkalarının mesajlarını görmezden gelir.
    sadece_ben = filters.Chat(chat_id=int(CHAT_ID))

    app.add_handler(CommandHandler("start", start, filters=sadece_ben))
    app.add_handler(CommandHandler("ekle", ekle, filters=sadece_ben))
    app.add_handler(CommandHandler("sil", sil, filters=sadece_ben))
    app.add_handler(CommandHandler("liste", liste, filters=sadece_ben))
    app.add_handler(CommandHandler("kontrol", kontrol, filters=sadece_ben))
    app.add_handler(CommandHandler("hedef", hedef, filters=sadece_ben))
    app.add_handler(CommandHandler("gecmis", gecmis, filters=sadece_ben))

    # Her KONTROL_ARALIGI dakikada bir otomatik_kontrol çalışsın (interval saniye ister: x 60).
    # first=10: bot açıldıktan 10 saniye sonra ilk kontrolü yap.
    app.job_queue.run_repeating(otomatik_kontrol, interval=KONTROL_ARALIGI * 60, first=10)

    print(f"Bot çalışıyor. Her {KONTROL_ARALIGI:g} dakikada bir kontrol edilecek. Durdurmak için Ctrl+C.")
    # Python 3.14'ten itibaren "olay döngüsü" (event loop) kendiliğinden oluşmuyor.
    # Telegram kütüphanesi hazır bir döngü beklediği için onu biz oluşturuyoruz.
    asyncio.set_event_loop(asyncio.new_event_loop())
    app.run_polling()


if __name__ == "__main__":
    main()
