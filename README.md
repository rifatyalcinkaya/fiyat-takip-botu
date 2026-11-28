# Fiyat Takip Botu

Online mağazalardaki ürün fiyatlarını takip eden ve fiyat düştüğünde Telegram üzerinden bildirim gönderen bir Python botu.

> 🚧 Proje geliştirme aşamasında. Adım adım öğrenerek ilerliyorum.

## Ne yapar?

- Takip listesine eklenen ürünlerin sayfalarından güncel fiyatı çeker (web scraping)
- Fiyatları kaydeder ve önceki fiyatlarla karşılaştırır
- Fiyat düştüğünde veya belirlenen hedef fiyatın altına indiğinde Telegram'dan mesaj gönderir
- Telegram üzerinden komutlarla ürün ekleme, silme ve listeleme

## Kullanılan teknolojiler

- **Python 3**
- **requests** ve **BeautifulSoup**: sayfa içeriğini çekmek ve fiyatı bulmak için
- **python-telegram-bot**: Telegram botu için
- **SQLite**: ürünleri ve fiyat geçmişini saklamak için

## Yol haritası

- [x] Tek bir ürün sayfasından fiyat çekme
- [x] Birden fazla ürünü takip etme
- [x] Fiyat geçmişini kaydetme
- [x] Telegram bildirimi gönderme
- [x] Telegram komutları (/ekle, /sil, /liste)
- [x] Belirli aralıklarla otomatik kontrol

## Kurulum

1. Gerekli kütüphaneleri kur:
   ```
   pip install -r requirements.txt
   ```
2. `.env.example` dosyasını kopyalayıp adını `.env` yap, içine Telegram bot token'ını ve chat id'ni yaz.
   `.env` dosyası `.gitignore` içinde olduğu için GitHub'a gönderilmez.
3. Botu çalıştır:
   ```
   python bot.py
   ```
   Bot açık kaldığı sürece fiyatları düzenli olarak kontrol eder (varsayılan: 6 saatte bir).
   Bu süreyi `.env` içindeki `KONTROL_ARALIGI_DAKIKA` ile dakika olarak değiştirebilirsin
   (en az 30 dakika). Eski `KONTROL_ARALIGI_SAAT` ayarı da hâlâ çalışır.
   Telegram'dan şu komutları kullanabilirsin:
   - `/ekle <adres> <hedef_fiyat>`: ürünü takibe al
   - `/sil <numara>`: ürünü takipten çıkar
   - `/liste`: takip edilen ürünleri göster
   - `/kontrol`: fiyatları hemen kontrol et
   - `/hedef <numara> <yeni_fiyat>`: hedef fiyatı değiştir
   - `/gecmis <numara>`: son 10 fiyatı, en düşük ve en yüksek fiyatı göster

   Tek seferlik kontrol için `python fiyat_cek.py` de çalışır.

## Testler

İnternete bağlanmadan çalışan otomatik testler:
```
python -m unittest -v
```

## Güvenlik

- Telegram token'ı kodda değil, `.env` dosyasında durur. `.env` GitHub'a gönderilmez.
- Bot sadece `.env` içindeki `TELEGRAM_CHAT_ID` sohbetinden gelen komutlara cevap verir.
- Bot sadece izin verilen sitelerdeki (`IZINLI_SITELER`) sayfaları açar. Şu an:
  `books.toscrape.com` (deneme sitesi), `www.vatanbilgisayar.com` ve `www.mediamarkt.com.tr`.
  Teknosa, Trendyol ve Hepsiburada bot korumasıyla engellediği (403) için eklenmedi.
- Fiyat önce sayfadaki standart JSON-LD (schema.org Product) bilgisinden okunur,
  bulunamazsa sitenin kendi HTML'ine bakılır.
- Bir site izinsiz bir adrese yönlendirirse bot oraya istek atmadan durur.
- Kütüphanenin istek kayıtları (adreste token geçtiği için) ekrana yazdırılmaz.
