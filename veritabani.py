# veritabani.py
# Takip edilen ürünleri ve fiyat geçmişini SQLite veritabanında saklar.
# SQLite, Python ile birlikte gelir; ayrıca kurulum gerekmez.
# Bütün veriler tek bir dosyada (fiyatlar.db) durur.

import sqlite3
from datetime import datetime

VERITABANI_DOSYASI = "fiyatlar.db"


def baglan():
    """Veritabanı dosyasını açar (yoksa oluşturur) ve tabloları hazırlar."""
    baglanti = sqlite3.connect(VERITABANI_DOSYASI)

    # Takip listesi: her satır bir ürün. url UNIQUE: aynı ürün iki kez eklenemez.
    baglanti.execute("""
        CREATE TABLE IF NOT EXISTS urunler (
            id     INTEGER PRIMARY KEY AUTOINCREMENT,
            ad     TEXT NOT NULL,
            url    TEXT NOT NULL UNIQUE,
            hedef  REAL NOT NULL
        )
    """)

    # Fiyat geçmişi: her kontrolde bir satır eklenir.
    baglanti.execute("""
        CREATE TABLE IF NOT EXISTS fiyat_gecmisi (
            id     INTEGER PRIMARY KEY AUTOINCREMENT,
            url    TEXT NOT NULL,
            ad     TEXT NOT NULL,
            fiyat  REAL NOT NULL,
            tarih  TEXT NOT NULL
        )
    """)
    baglanti.commit()
    return baglanti


# ---------- Takip listesi ----------

def urun_ekle(baglanti, ad, url, hedef):
    """Ürünü takip listesine ekler. Zaten varsa False döndürür."""
    try:
        baglanti.execute(
            "INSERT INTO urunler (ad, url, hedef) VALUES (?, ?, ?)",
            (ad, url, hedef),   # '?' yerine değerler güvenli şekilde konur
        )
        baglanti.commit()
        return True
    except sqlite3.IntegrityError:
        # UNIQUE kuralı bozuldu: bu url zaten listede.
        return False


def urun_sil(baglanti, urun_id):
    """Verilen numaralı ürünü siler. Silindiyse True döndürür."""
    imlec = baglanti.execute("DELETE FROM urunler WHERE id = ?", (urun_id,))
    baglanti.commit()
    return imlec.rowcount > 0   # Kaç satır silindi? 0 ise öyle bir ürün yokmuş.


def urunleri_getir(baglanti):
    """Takip listesindeki bütün ürünleri sözlük listesi olarak döndürür."""
    imlec = baglanti.execute("SELECT id, ad, url, hedef FROM urunler ORDER BY id")
    urunler = []
    for urun_id, ad, url, hedef in imlec.fetchall():
        urunler.append({"id": urun_id, "ad": ad, "url": url, "hedef": hedef})
    return urunler


def urun_getir(baglanti, urun_id):
    """Tek bir ürünü numarasıyla getirir. Yoksa None."""
    satir = baglanti.execute(
        "SELECT id, ad, url, hedef FROM urunler WHERE id = ?", (urun_id,)
    ).fetchone()
    if satir is None:
        return None
    return {"id": satir[0], "ad": satir[1], "url": satir[2], "hedef": satir[3]}


def hedef_guncelle(baglanti, urun_id, yeni_hedef):
    """Ürünün hedef fiyatını değiştirir. Böyle bir ürün varsa True döndürür."""
    imlec = baglanti.execute(
        "UPDATE urunler SET hedef = ? WHERE id = ?", (yeni_hedef, urun_id)
    )
    baglanti.commit()
    return imlec.rowcount > 0


# ---------- Fiyat geçmişi ----------

def son_fiyati_getir(baglanti, url):
    """Bu ürün için en son kaydedilen fiyatı döndürür. Hiç kayıt yoksa None."""
    imlec = baglanti.execute(
        "SELECT fiyat FROM fiyat_gecmisi WHERE url = ? ORDER BY id DESC LIMIT 1",
        (url,),
    )
    satir = imlec.fetchone()   # İlk (ve tek) satırı al
    if satir is None:
        return None
    return satir[0]            # Satırın ilk sütunu: fiyat


def fiyat_kaydet(baglanti, url, ad, fiyat):
    """Yeni bir fiyat kaydı ekler."""
    simdi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    baglanti.execute(
        "INSERT INTO fiyat_gecmisi (url, ad, fiyat, tarih) VALUES (?, ?, ?, ?)",
        (url, ad, fiyat, simdi),
    )
    baglanti.commit()          # Değişikliği dosyaya yaz


def fiyat_gecmisini_getir(baglanti, url, adet=10):
    """Bu ürünün en son 'adet' kadar (tarih, fiyat) kaydını, eskiden yeniye döndürür."""
    satirlar = baglanti.execute(
        "SELECT tarih, fiyat FROM fiyat_gecmisi WHERE url = ? ORDER BY id DESC LIMIT ?",
        (url, adet),
    ).fetchall()
    satirlar.reverse()   # Veritabanından yeniden eskiye geldi, ters çevir
    return satirlar
