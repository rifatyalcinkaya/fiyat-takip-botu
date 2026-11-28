# tests/test_bot_ayarlari.py
# Kontrol aralığı ayarının (.env'deki dakika/saat değerleri) doğru okunduğunu test eder.
# Gerçek .env'e dokunmaz: ortam değişkenlerini test sırasında geçici olarak değiştirir.

import os
import unittest
from unittest import mock

import bot

ANAHTARLAR = ("KONTROL_ARALIGI_DAKIKA", "KONTROL_ARALIGI_SAAT")


class KontrolAraligiTestleri(unittest.TestCase):
    def oku(self, **degerler):
        """Sadece verilen ayarlar tanımlıymış gibi kontrol_araligini_oku() çalıştırır."""
        with mock.patch.dict(os.environ, degerler):
            for anahtar in ANAHTARLAR:
                if anahtar not in degerler:
                    os.environ.pop(anahtar, None)
            return bot.kontrol_araligini_oku()

    def test_hic_ayar_yoksa_6_saat(self):
        self.assertEqual(self.oku(), 360)

    def test_dakika_okunur(self):
        self.assertEqual(self.oku(KONTROL_ARALIGI_DAKIKA="30"), 30)

    def test_eski_saat_ayari_dakikaya_cevrilir(self):
        self.assertEqual(self.oku(KONTROL_ARALIGI_SAAT="2"), 120)

    def test_ikisi_de_varsa_dakika_kazanir(self):
        self.assertEqual(self.oku(KONTROL_ARALIGI_DAKIKA="45", KONTROL_ARALIGI_SAAT="6"), 45)

    def test_30_dakikadan_az_olamaz(self):
        self.assertEqual(self.oku(KONTROL_ARALIGI_DAKIKA="5"), 30)

    def test_yarim_saat_kabul_edilir(self):
        self.assertEqual(self.oku(KONTROL_ARALIGI_SAAT="0.5"), 30)

    def test_sayi_degilse_varsayilan(self):
        self.assertEqual(self.oku(KONTROL_ARALIGI_DAKIKA="otuz"), 360)


if __name__ == "__main__":
    unittest.main()
