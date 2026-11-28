# fiyat_cek.py
# Ürün sayfalarından fiyat çeker, veritabanına kaydeder ve
# fiyat düştüyse hangi mesajın gönderileceğini hazırlar.
#
# Bu dosyayı tek başına da çalıştırabilirsin:  python fiyat_cek.py
# (Bir kez kontrol eder ve çıkar.) Sürekli çalışan bot için: python bot.py

import html as html_araclari    # "&#x131;" gibi kodlanmış harfleri "ı" yapmak için
import json                     # Sayfadaki JSON-LD verisini okumak için
import re                       # Fiyat yazısını temizlemek için (düzenli ifadeler)
import time                     # İstekler arasında beklemek için
from urllib.parse import urljoin, urlparse, urlunparse

import requests                 # İnternetten sayfa indirmek için
from bs4 import BeautifulSoup   # İndirilen HTML'in içinde arama yapmak için

import veritabani               # Bizim yazdığımız dosya: ürün ve fiyat kaydı

# GÜVENLİK: Bot sadece bu sitelerdeki sayfaları açar.
# Böylece biri bota garip bir adres verip senin bilgisayarından
# istediği yere istek attıramaz. Site adı TAM olarak eşleşmeli
# ("www.trendyol.com.kotu-site.com" gibi taklitler reddedilir).
# books.toscrape.com, scraping alıştırması için yapılmış bir deneme sitesidir.
#
# Not: Teknosa, Trendyol ve Hepsiburada denendi (26.11.2026) ama bot korumaları
# isteği engelledi (403). Korumayı aşmaya çalışmak sitelerin kurallarına aykırı
# olacağı için onları eklemedik.
IZINLI_SITELER = {
    "books.toscrape.com",
    "www.vatanbilgisayar.com",
    "www.mediamarkt.com.tr",     # 27.11.2026'da denendi, çalışıyor
}

# Her istekten sonra kaç saniye bekleyeceğiz.
# Siteyi art arda isteklerle yormamak için (kibar scraping).
BEKLEME_SURESI = 2

# En fazla kaç kez yönlendirmeyi (redirect) takip edeceğiz.
EN_FAZLA_YONLENDIRME = 5

# Bazı siteler, isteği gerçek bir tarayıcı gönderiyormuş gibi görmek ister.
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept-Language": "tr-TR,tr;q=0.9"}


class SiteEngelledi(Exception):
    """Site bizi bot olarak görüp engellediğinde (403, captcha vb.) kullanılır."""


def adres_izinli_mi(url):
    """Adres http/https mi ve izin verilen bir sitede mi?"""
    parcalar = urlparse(url)    # "https://site.com/yol" -> şema, site, yol...
    return parcalar.scheme in ("http", "https") and parcalar.hostname in IZINLI_SITELER


def adresi_temizle(url):
    """Adresin sonundaki '?...' ve '#...' kısımlarını atar.

    Örn. 'https://www.teknosa.com/urun-p-123?shopId=5' -> 'https://www.teknosa.com/urun-p-123'
    Bu hem aynı ürünün iki kez eklenmesini önler, hem de bazı sitelerin
    robots.txt'de yasakladığı adresleri (Teknosa'da ?shopId=) kullanmamızı engeller.
    """
    parcalar = urlparse(url.strip())
    return urlunparse((parcalar.scheme, parcalar.netloc, parcalar.path, "", "", ""))


def sayfayi_indir(url):
    """Verilen adresteki sayfanın HTML metnini döndürür."""
    # GÜVENLİK: Yönlendirmeleri (redirect) kendimiz takip ediyoruz. Böylece izinli bir
    # site bizi izinsiz bir adrese yönlendirirse oraya HİÇ istek atmadan dururuz.
    for _ in range(EN_FAZLA_YONLENDIRME + 1):
        if not adres_izinli_mi(url):
            raise ValueError("Bu siteye izin verilmiyor: " + url)
        cevap = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=False)
        if cevap.is_redirect:
            url = urljoin(url, cevap.headers["Location"])   # Yeni adrese geç
            continue
        break
    else:
        raise ValueError("Çok fazla yönlendirme var.")

    # 403/429 genelde "seni bot olarak gördüm, engelledim" demektir.
    # Engeli aşmaya ÇALIŞMIYORUZ, sadece kullanıcıya haber veriyoruz.
    if cevap.status_code in (403, 429, 503):
        raise SiteEngelledi(f"Site isteği engelledi (kod {cevap.status_code}).")
    cevap.raise_for_status()      # 404, 500 gibi başka bir hata varsa durdurur
    cevap.encoding = "utf-8"      # Türkçe karakterlerin ve £ gibi işaretlerin doğru görünmesi için
    return cevap.text


# ---------- Fiyatı sayıya çevirme ----------

def fiyati_sayiya_cevir(yazi):
    """'£51.77', '1.299,90 TL', '24999.00' gibi yazıları sayıya çevirir.

    Türk sitelerinde nokta binlik, virgül kuruş ayıracıdır (1.299,90).
    JSON-LD'de ise genelde İngilizce yazım vardır (1299.90). İkisini de anlamaya çalışıyoruz.
    """
    if isinstance(yazi, (int, float)):
        return float(yazi)
    temiz = re.sub(r"[^\d.,]", "", str(yazi))   # Rakam, nokta, virgül dışındakileri at

    if "," in temiz and "." in temiz:
        # İkisi de varsa en sağdaki kuruş ayıracıdır.
        if temiz.rfind(",") > temiz.rfind("."):
            temiz = temiz.replace(".", "").replace(",", ".")   # 1.299,90 -> 1299.90
        else:
            temiz = temiz.replace(",", "")                     # 1,299.90 -> 1299.90
    elif "," in temiz:
        temiz = temiz.replace(",", ".")                        # 1299,90 -> 1299.90
    elif temiz.count(".") > 1 or re.fullmatch(r"\d{1,3}\.\d{3}", temiz):
        temiz = temiz.replace(".", "")                         # 1.299 veya 1.299.000 -> binlik

    return float(temiz)


# ---------- 1. yol: JSON-LD (çoğu büyük alışveriş sitesi) ----------
# Siteler, Google'ın ürünü anlaması için sayfaya görünmeyen bir bilgi kutusu koyar:
#   <script type="application/ld+json"> {"@type": "Product", "name": "...",
#       "offers": {"@type": "Offer", "price": "1299.90"}} </script>
# Bu standart (schema.org) olduğu için tek bir kod birçok sitede çalışır.

def _urunleri_ara(veri):
    """JSON verisinin içinde gezip "@type": "Product" olan her şeyi bulur."""
    if isinstance(veri, list):
        for parca in veri:
            yield from _urunleri_ara(parca)
    elif isinstance(veri, dict):
        tip = veri.get("@type")
        if tip == "Product" or (isinstance(tip, list) and "Product" in tip):
            yield veri
        for deger in veri.values():          # İç içe olabilir (ör. "@graph" listesi)
            if isinstance(deger, (dict, list)):
                yield from _urunleri_ara(deger)


def _tekliften_fiyat(teklif):
    """'offers' kısmından fiyatı çıkarır. Teklif tek, liste veya AggregateOffer olabilir."""
    if isinstance(teklif, list):
        for t in teklif:
            fiyat = _tekliften_fiyat(t)
            if fiyat is not None:
                return fiyat
        return None
    if not isinstance(teklif, dict):
        return None
    for anahtar in ("price", "lowPrice"):    # AggregateOffer'da en düşük fiyat lowPrice'tadır
        if teklif.get(anahtar) not in (None, ""):
            return fiyati_sayiya_cevir(teklif[anahtar])
    return None


def json_ld_den_bul(corba):
    """Sayfadaki JSON-LD'den (ad, fiyat) döndürür. Bulamazsa (None, None)."""
    for etiket in corba.find_all("script", type="application/ld+json"):
        try:
            veri = json.loads(etiket.string or "")
        except json.JSONDecodeError:
            continue                          # Bozuk veri varsa sıradakine bak
        for urun in _urunleri_ara(veri):
            try:
                fiyat = _tekliften_fiyat(urun.get("offers"))
            except ValueError:
                fiyat = None
            if fiyat is not None:
                ad = urun.get("name")
                if isinstance(ad, str):
                    ad = html_araclari.unescape(ad).strip()   # "Al&#x131;c&#x131;" -> "Alıcı"
                else:
                    ad = None
                return ad, fiyat
    return None, None


# ---------- 2. yol: Sitenin kendi HTML'i (books.toscrape.com) ----------

def fiyati_bul(html):
    """books.toscrape.com HTML'i içinden fiyat yazısını bulur, örn. '£51.77'."""
    corba = BeautifulSoup(html, "html.parser")
    fiyat_etiketi = corba.find("p", class_="price_color")
    if fiyat_etiketi is None:
        return None
    return fiyat_etiketi.text.strip()


def urun_adini_bul(html):
    """Sayfadaki ürün adını (<h1> etiketi) döndürür."""
    corba = BeautifulSoup(html, "html.parser")
    baslik = corba.find("h1")
    if baslik is None:
        return "İsimsiz ürün"
    return baslik.text.strip()


def htmlden_bilgi_al(html):
    """HTML'den (ad, fiyat) çıkarır: önce JSON-LD, olmazsa sitenin kendi HTML'i."""
    corba = BeautifulSoup(html, "html.parser")
    ad, fiyat = json_ld_den_bul(corba)
    if fiyat is None:
        fiyat_yazisi = fiyati_bul(html)
        if fiyat_yazisi is not None:
            fiyat = fiyati_sayiya_cevir(fiyat_yazisi)
    if not ad:
        ad = urun_adini_bul(html)
    return ad, fiyat


def urun_bilgisi_al(url):
    """Sayfadan (ad, fiyat) ikilisini döndürür. Fiyat bulunamazsa fiyat None olur."""
    return htmlden_bilgi_al(sayfayi_indir(url))


# ---------- Bildirim ----------

def bildirim_metni_hazirla(urun, fiyat, eski_fiyat):
    """Haber verilmesi gerekiyorsa mesaj metnini, gerekmiyorsa None döndürür."""
    hedef = urun["hedef"]

    # 1) Fiyat bir önceki kontrole göre düştü mü?
    if eski_fiyat is not None and fiyat < eski_fiyat:
        return f"📉 {urun['ad']} fiyatı düştü: {eski_fiyat} -> {fiyat}\n{urun['url']}"

    # 2) Fiyat hedefin altına yeni mi indi? (Aynı mesajı her seferinde atmamak için
    #    sadece "önceden hedefin üstündeydi, şimdi altında" durumunda haber veriyoruz.)
    if fiyat <= hedef and (eski_fiyat is None or eski_fiyat > hedef):
        return f"🎯 {urun['ad']} hedef fiyatın altında: {fiyat} (hedef {hedef})\n{urun['url']}"

    return None


def tum_urunleri_kontrol_et():
    """Listedeki bütün ürünleri kontrol eder, gönderilecek mesajları liste olarak döndürür."""
    mesajlar = []
    baglanti = veritabani.baglan()
    for urun in veritabani.urunleri_getir(baglanti):
        try:
            _, fiyat = urun_bilgisi_al(urun["url"])
        except (requests.RequestException, ValueError, SiteEngelledi) as hata:
            # Bir ürün hata verirse program durmasın, sıradakine geçsin.
            print(urun["ad"], "-> sayfa indirilemedi:", hata)
            continue

        if fiyat is None:
            print(urun["ad"], "-> fiyat bulunamadı.")
        else:
            eski_fiyat = veritabani.son_fiyati_getir(baglanti, urun["url"])
            veritabani.fiyat_kaydet(baglanti, urun["url"], urun["ad"], fiyat)
            print(urun["ad"], "->", fiyat, "| önceki:", eski_fiyat)
            mesaj = bildirim_metni_hazirla(urun, fiyat, eski_fiyat)
            if mesaj is not None:
                mesajlar.append(mesaj)

        time.sleep(BEKLEME_SURESI)    # Bir sonraki istekten önce bekle
    baglanti.close()
    return mesajlar


def main():
    import telegram_bildirim      # Sadece tek seferlik çalıştırmada lazım
    for mesaj in tum_urunleri_kontrol_et():
        telegram_bildirim.mesaj_gonder(mesaj)


if __name__ == "__main__":
    main()
