# tests/test_siteler.py
# Gerçek sitelerin (Vatan, Teknosa, Trendyol, Hepsiburada) kullandığı JSON-LD
# biçimini ve adres kontrollerini test eder. İnternete bağlanmaz: sahte HTML kullanır.

import unittest
from unittest import mock

import fiyat_cek


def json_ld_sayfasi(json_metni):
    """İçinde verilen JSON-LD olan küçük, sahte bir ürün sayfası üretir."""
    return (
        "<html><head>"
        f'<script type="application/ld+json">{json_metni}</script>'
        "</head><body><h1>Sayfa Başlığı</h1></body></html>"
    )


class JsonLdTestleri(unittest.TestCase):
    def test_tek_teklif(self):
        html = json_ld_sayfasi(
            '{"@context":"https://schema.org","@type":"Product","name":"Kulaklık X",'
            '"offers":{"@type":"Offer","price":"1299.90","priceCurrency":"TRY"}}'
        )
        self.assertEqual(fiyat_cek.htmlden_bilgi_al(html), ("Kulaklık X", 1299.90))

    def test_sayi_olarak_fiyat_ve_teklif_listesi(self):
        html = json_ld_sayfasi(
            '{"@type":"Product","name":"Telefon",'
            '"offers":[{"@type":"Offer","price":24999}]}'
        )
        self.assertEqual(fiyat_cek.htmlden_bilgi_al(html), ("Telefon", 24999.0))

    def test_aggregate_offer_en_dusuk_fiyat(self):
        html = json_ld_sayfasi(
            '{"@type":"Product","name":"Laptop",'
            '"offers":{"@type":"AggregateOffer","lowPrice":"18.499,00","highPrice":"21.000,00"}}'
        )
        self.assertEqual(fiyat_cek.htmlden_bilgi_al(html), ("Laptop", 18499.0))

    def test_graph_icindeki_urun(self):
        html = json_ld_sayfasi(
            '{"@graph":[{"@type":"BreadcrumbList"},'
            '{"@type":"Product","name":"Mouse","offers":{"price":"349.00"}}]}'
        )
        self.assertEqual(fiyat_cek.htmlden_bilgi_al(html), ("Mouse", 349.0))

    def test_bozuk_json_atlanir_html_e_donulur(self):
        html = (
            '<script type="application/ld+json">{bozuk</script>'
            '<h1>Deneme Kitap</h1><p class="price_color">£51.77</p>'
        )
        self.assertEqual(fiyat_cek.htmlden_bilgi_al(html), ("Deneme Kitap", 51.77))

    def test_fiyat_hic_yoksa_none(self):
        html = json_ld_sayfasi('{"@type":"Organization","name":"Mağaza"}')
        self.assertEqual(fiyat_cek.htmlden_bilgi_al(html), ("Sayfa Başlığı", None))


class FiyatCevirmeTestleri(unittest.TestCase):
    def test_bicimler(self):
        ornekler = {
            "£51.77": 51.77,
            "1.299,90 TL": 1299.90,
            "1299,90": 1299.90,
            "1,299.90": 1299.90,
            "24999.00": 24999.0,
            "1.299": 1299.0,
            "1.299.000 ₺": 1299000.0,
            "349": 349.0,
        }
        for yazi, beklenen in ornekler.items():
            self.assertAlmostEqual(fiyat_cek.fiyati_sayiya_cevir(yazi), beklenen, msg=yazi)


class AdresTestleri(unittest.TestCase):
    def test_vatan_izinli(self):
        self.assertTrue(fiyat_cek.adres_izinli_mi("https://www.vatanbilgisayar.com/urun.html"))

    def test_mediamarkt_izinli(self):
        self.assertTrue(fiyat_cek.adres_izinli_mi(
            "https://www.mediamarkt.com.tr/tr/product/_urun-1254747.html"))
        self.assertFalse(fiyat_cek.adres_izinli_mi("https://www.mediamarkt.com.tr.kotu-site.com/"))

    def test_engelleyen_siteler_listede_yok(self):
        # Bu siteler bot korumasıyla engelledi, bilerek eklenmedi.
        for adres in [
            "https://www.teknosa.com/urun-p-123",
            "https://www.trendyol.com/marka/urun-p-123",
            "https://www.hepsiburada.com/urun-p-ABC",
        ]:
            self.assertFalse(fiyat_cek.adres_izinli_mi(adres), adres)

    def test_taklit_siteler_reddedilir(self):
        for adres in [
            "https://www.vatanbilgisayar.com.kotu-site.com/urun",
            "https://kotu-site.com/www.vatanbilgisayar.com",
            "https://sahte-vatanbilgisayar.com/urun",
            "ftp://www.vatanbilgisayar.com/urun",
        ]:
            self.assertFalse(fiyat_cek.adres_izinli_mi(adres), adres)

    def test_soru_isareti_sonrasi_atilir(self):
        self.assertEqual(
            fiyat_cek.adresi_temizle("https://www.vatanbilgisayar.com/urun.html?utm=x#yorumlar"),
            "https://www.vatanbilgisayar.com/urun.html",
        )


def sahte_cevap(kod, konum=None):
    """requests.get'in döndürdüğü cevabı taklit eder (internete çıkmadan)."""
    cevap = mock.Mock()
    cevap.status_code = kod
    cevap.is_redirect = konum is not None
    cevap.headers = {"Location": konum} if konum else {}
    cevap.text = "<h1>x</h1>"
    cevap.raise_for_status = mock.Mock()
    return cevap


class IndirmeTestleri(unittest.TestCase):
    @mock.patch("fiyat_cek.requests.get")
    def test_izinsiz_yere_yonlendirme_takip_edilmez(self, sahte_get):
        sahte_get.return_value = sahte_cevap(302, "http://169.254.169.254/gizli")
        with self.assertRaises(ValueError):
            fiyat_cek.sayfayi_indir("https://www.vatanbilgisayar.com/urun.html")
        self.assertEqual(sahte_get.call_count, 1)   # İzinsiz adrese hiç gidilmedi

    @mock.patch("fiyat_cek.requests.get")
    def test_engellenince_siteengelledi_hatasi(self, sahte_get):
        sahte_get.return_value = sahte_cevap(403)
        with self.assertRaises(fiyat_cek.SiteEngelledi):
            fiyat_cek.sayfayi_indir("https://www.vatanbilgisayar.com/urun.html")

    def test_kodlanmis_harfler_duzelir(self):
        html = json_ld_sayfasi(
            '{"@type":"Product","name":"Uydu Al&#x131;c&#x131;l&#x131;","offers":{"price":"10"}}'
        )
        self.assertEqual(fiyat_cek.htmlden_bilgi_al(html)[0], "Uydu Alıcılı")


if __name__ == "__main__":
    unittest.main()
