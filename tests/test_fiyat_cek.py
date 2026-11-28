# tests/test_fiyat_cek.py
# Otomatik testler. İnternete bağlanmaz, sahte HTML ve geçici bir veritabanı kullanır.
# Çalıştırmak için proje klasöründe:  python -m unittest

import os
import tempfile
import unittest

import fiyat_cek
import veritabani

ORNEK_HTML = '<h1>Deneme Kitap</h1><p class="price_color">£51.77</p>'


class FiyatBulmaTestleri(unittest.TestCase):
    def test_fiyat_bulunur(self):
        self.assertEqual(fiyat_cek.fiyati_bul(ORNEK_HTML), "£51.77")

    def test_fiyat_yoksa_none(self):
        self.assertIsNone(fiyat_cek.fiyati_bul("<div></div>"))

    def test_yazi_sayiya_cevrilir(self):
        self.assertEqual(fiyat_cek.fiyati_sayiya_cevir(" £51.77 "), 51.77)

    def test_urun_adi_bulunur(self):
        self.assertEqual(fiyat_cek.urun_adini_bul(ORNEK_HTML), "Deneme Kitap")


class GuvenlikTestleri(unittest.TestCase):
    def test_izinli_site(self):
        self.assertTrue(fiyat_cek.adres_izinli_mi("https://books.toscrape.com/a/index.html"))

    def test_izinsiz_siteler_reddedilir(self):
        for adres in [
            "http://169.254.169.254/latest",     # bulut sunucularının gizli bilgi adresi
            "http://localhost:8000",
            "file:///etc/passwd",
            "https://books.toscrape.com.kotu-site.com/",
        ]:
            self.assertFalse(fiyat_cek.adres_izinli_mi(adres), adres)


class BildirimTestleri(unittest.TestCase):
    urun = {"ad": "Kitap", "url": "https://books.toscrape.com/x", "hedef": 50.0}

    def test_fiyat_dusunce_mesaj(self):
        self.assertIn("düştü", fiyat_cek.bildirim_metni_hazirla(self.urun, 55.0, 60.0))

    def test_hedefin_altina_inince_mesaj(self):
        self.assertIn("hedef", fiyat_cek.bildirim_metni_hazirla(self.urun, 49.0, None))

    def test_degisiklik_yoksa_mesaj_yok(self):
        self.assertIsNone(fiyat_cek.bildirim_metni_hazirla(self.urun, 55.0, 55.0))

    def test_hedef_altinda_kalinca_tekrar_mesaj_yok(self):
        self.assertIsNone(fiyat_cek.bildirim_metni_hazirla(self.urun, 45.0, 45.0))


class VeritabaniTestleri(unittest.TestCase):
    def setUp(self):
        # Her test için boş, geçici bir veritabanı dosyası
        self.klasor = tempfile.TemporaryDirectory()
        veritabani.VERITABANI_DOSYASI = os.path.join(self.klasor.name, "test.db")
        self.baglanti = veritabani.baglan()

    def tearDown(self):
        self.baglanti.close()
        self.klasor.cleanup()

    def test_ekle_listele_sil(self):
        self.assertTrue(veritabani.urun_ekle(self.baglanti, "A", "https://books.toscrape.com/a", 10))
        self.assertFalse(veritabani.urun_ekle(self.baglanti, "A", "https://books.toscrape.com/a", 10))
        urunler = veritabani.urunleri_getir(self.baglanti)
        self.assertEqual(len(urunler), 1)
        self.assertTrue(veritabani.urun_sil(self.baglanti, urunler[0]["id"]))
        self.assertEqual(veritabani.urunleri_getir(self.baglanti), [])

    def test_hedef_guncelle(self):
        veritabani.urun_ekle(self.baglanti, "A", "https://books.toscrape.com/a", 10)
        self.assertTrue(veritabani.hedef_guncelle(self.baglanti, 1, 8.5))
        self.assertEqual(veritabani.urun_getir(self.baglanti, 1)["hedef"], 8.5)
        self.assertFalse(veritabani.hedef_guncelle(self.baglanti, 99, 8.5))

    def test_fiyat_gecmisi_sirali(self):
        url = "https://books.toscrape.com/a"
        for fiyat in [12.0, 11.0, 10.0]:
            veritabani.fiyat_kaydet(self.baglanti, url, "A", fiyat)
        self.assertEqual(veritabani.son_fiyati_getir(self.baglanti, url), 10.0)
        fiyatlar = [f for _, f in veritabani.fiyat_gecmisini_getir(self.baglanti, url, adet=2)]
        self.assertEqual(fiyatlar, [11.0, 10.0])


if __name__ == "__main__":
    unittest.main()
