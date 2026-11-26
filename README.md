# Fiyat Takip Botu

Online mağazalardaki ürün fiyatlarını takip eden ve fiyat düştüğünde Telegram üzerinden bildirim gönderen bir Python botu.

> 🚧 Proje geliştirme aşamasında. Adım adım öğrenerek ilerliyorum.

## Ne yapacak?

- Takip listesine eklenen ürünlerin sayfalarından güncel fiyatı çeker (web scraping)
- Fiyatları kaydeder ve önceki fiyatlarla karşılaştırır
- Fiyat düştüğünde veya belirlenen hedef fiyatın altına indiğinde Telegram'dan mesaj gönderir
- Telegram üzerinden komutlarla ürün ekleme, silme ve listeleme

## Kullanılacak teknolojiler

- **Python 3**
- **requests** ve **BeautifulSoup**: sayfa içeriğini çekmek ve fiyatı bulmak için
- **python-telegram-bot**: Telegram botu için
- **SQLite**: ürünleri ve fiyat geçmişini saklamak için

## Yol haritası

- [ ] Tek bir ürün sayfasından fiyat çekme
- [ ] Birden fazla ürünü takip etme
- [ ] Fiyat geçmişini kaydetme
- [ ] Telegram bildirimi gönderme
- [ ] Telegram komutları (/ekle, /sil, /liste)
- [ ] Belirli aralıklarla otomatik kontrol

## Kurulum

Kurulum adımları kod yazıldıkça buraya eklenecek.
