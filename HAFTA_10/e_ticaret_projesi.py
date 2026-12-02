import json
import os
import re
import sys
from google import genai
from google.genai import types

# Tüm dosyaların kaydedileceği ortak proje klasörü
PROJE_KLASORU = "eticaret_projesi"
MODEL_ADI = "gemini-3.5-flash-lite"
API_KEY = "AQ.Ab8RN6JTXvCtqfAz3kuTxZMY8ObWJEXDHq3yeb4aFXLK--p0YA"

ONCEKI_SAYFALAR = ["index.html", "product.html", "contact.html"]


def kod_blogu_temizle(metin: str) -> str:
    """Olası markdown ```json / ```html / ```js sarmalayıcılarını temizler."""
    temiz = re.sub(r"```(?:json|html|javascript|js)?\s*", "", metin, flags=re.IGNORECASE)
    return temiz.replace("```", "").strip()


def dosyalari_kaydet(klasor: str, dosyalar: dict[str, str]) -> None:
    """Sözlükteki dosyaları hedef klasöre yazar."""
    os.makedirs(klasor, exist_ok=True)
    for dosya_adi, icerik in dosyalar.items():
        hedef_yol = os.path.join(klasor, dosya_adi)
        with open(hedef_yol, "w", encoding="utf-8") as f:
            f.write(icerik)
        print(f"[OK] Kaydedildi: {hedef_yol}")


# ==============================================================================
# 1. ADIM: VİTRİN & ÜRÜN VERİTABANI ÜRETİMİ
# ==============================================================================


def adim1_sistem_talimati() -> str:
    return """Sen kıdemli bir Full-Stack ve UI/UX geliştiricisin.
Görevin: Kullanıcının verdiği mağaza konseptine uygun olarak tek bir yanıtta
`products.json`, `index.html`, `product.html` ve `contact.html` dosyalarını üretmektir.

ÇIKTI FORMATI KURALLARI (ZORUNLU):
Yanıtında açıklama veya ekstra metin BULUNMASIN.
Tam olarak şu dört ayıracı kullan ve her birinin içine eksiksiz kodu yaz:
===PRODUCTS.JSON===
(buraya geçerli JSON dizisi yaz)
===INDEX.HTML===
(buraya index.html kodu yaz)
===PRODUCT.HTML===
(buraya product.html kodu yaz)
===CONTACT.HTML===
(buraya contact.html kodu yaz)

TEKNİK GEREKSİNİMLER:

1. `products.json`:
- Geçerli bir JSON dizisi olsun ve en az 8 farklı ürün içersin.
- Her ürün nesnesi şu alanlara sahip olsun:
  `id`, `ad`, `kategori`, `fiyat`, `eski_fiyat`, `stok`, `puan`, `gorsel`, `kisa_aciklama`, `ozellikler` (dizi).
- Görseller için kırık link yerine `[https://placehold.co/600x400/](https://placehold.co/600x400/)...` formatında anlamlı yer tutucu URL'ler kullan.

2. `index.html` (Ana Sayfa & Ürün Vitrini):
- Ortak Navbar: Marka logosu, sayfa linkleri (Ana Sayfa `index.html`, İletişim `contact.html`, Sepetim `cart.html`) ve canlı sayaç rozeti (`id="sepet-sayac"`).
- Hero Banner: Kampanya duyurusu, mağaza sloganı ve ürünlere kaydırma butonu.
- Arama & Filtreleme: Ürün adına göre anlık arama (`input` eventi) ve `products.json` içindeki kategorilere göre dinamik filtreleme butonları (`Tümü` ve kategoriler).
- Dinamik Kart Gridi: `fetch('products.json')` ile veriyi çeksin; indirim oranı rozeti, stok uyarısı (`stok < 5` ise `"Son X ürün!"`), `'Detaylar'` (`product.html?id=...`) ve `'Sepete Ekle'` butonu (tıklandığında `window.sepeteEkle && window.sepeteEkle(urun, 1)` çağırabilsin) içersin.

3. `product.html` (Ürün Detay Sayfası):
- Aynı navbar ve footer tasarımını korusun.
- `new URLSearchParams(window.location.search).get('id')` ile `products.json` içinden ürünü bulsun; geçersiz/eksik ID'de `"Ürün bulunamadı"` uyarısı versin.
- Büyük görsel, kategori etiketi, yıldız puanı, eski/yeni fiyat, teknik özellikler listesi (`<ul>`), stok bilgisi, stok sınırını aşmayan `- / +` adet seçici ve `'Sepete Ekle'` butonu (`window.sepeteEkle && window.sepeteEkle(urun, secilenAdet)`) içersin.

4. `contact.html` (Mağaza & İletişim):
- Aynı navbar ve footer tasarımını korusun.
- Kargo süresi, garanti koşulları ve müşteri memnuniyeti bilgi kartları içersin.
- En az 4 sorudan oluşan, tıklandığında açılıp kapanan SSS (Akordeon) bölümü içersin.
- Ad Soyad, E-posta, Konu ve Mesaj alanlarına sahip; boş alan ve e-posta format kontrolü yapan JS doğrulamalı iletişim formu içersin.
"""


def adim1_bloklari_ayristir(yanit_metni: str) -> dict[str, str]:
    desen = re.compile(
        r"===\s*PRODUCTS\.JSON\s*===\s*(.*?)\s*"
        r"===\s*INDEX\.HTML\s*===\s*(.*?)\s*"
        r"===\s*PRODUCT\.HTML\s*===\s*(.*?)\s*"
        r"===\s*CONTACT\.HTML\s*===\s*(.*)",
        flags=re.DOTALL | re.IGNORECASE,
    )
    eslesme = desen.search(yanit_metni)
    if not eslesme:
        raise ValueError(
            "1. Adım yanıtında beklenen ===PRODUCTS.JSON===, ===INDEX.HTML===, "
            "===PRODUCT.HTML=== ve ===CONTACT.HTML=== ayıraçları bulunamadı."
        )

    return {
        "products.json": kod_blogu_temizle(eslesme.group(1)),
        "index.html": kod_blogu_temizle(eslesme.group(2)) + "\n",
        "product.html": kod_blogu_temizle(eslesme.group(3)) + "\n",
        "contact.html": kod_blogu_temizle(eslesme.group(4)) + "\n",
    }


def adim1_calistir(client: genai.Client, klasor: str) -> None:
    print("\n=== 1. ADIM BAŞLIYOR: Vitrin ve Ürün Veritabanı ===")
    magaza_talebi = input(
        "E-ticaret mağaza konseptinizi tanımlayın (boş bırakırsanız CyberGear kullanılır): "
    ).strip()
    if not magaza_talebi:
        magaza_talebi = (
            "Modern, fütüristik bir oyuncu ekipmanları ve teknoloji mağazası (CyberGear) oluştur. "
            "Koyu tema (Dark Mode) üzerine neon turkuaz ve mor vurgular kullan."
        )

    print(f"Gemini API ({MODEL_ADI}) ile 1. adım dosyaları üretiliyor...")
    response = client.models.generate_content(
        model=MODEL_ADI,
        contents=adim1_sistem_talimati() + "\n\nKullanıcı Mağaza Talebi:\n" + magaza_talebi,
        config=types.GenerateContentConfig(
            temperature=0.4,
            max_output_tokens=16000,
        ),
    )

    if not response.text:
        raise RuntimeError("1. Adımda modelden boş yanıt döndü.")

    dosyalar = adim1_bloklari_ayristir(response.text)

    # products.json geçerlilik doğrulaması
    urun_listesi = json.loads(dosyalar["products.json"])
    if not isinstance(urun_listesi, list) or len(urun_listesi) < 8:
        raise ValueError("products.json en az 8 ürün içeren geçerli bir JSON dizisi olmalıdır.")
    dosyalar["products.json"] = json.dumps(urun_listesi, ensure_ascii=False, indent=2) + "\n"

    dosyalari_kaydet(klasor, dosyalar)
    print("1. adım dosyaları başarıyla oluşturuldu!")


# ==============================================================================
# 2. ADIM: SEPET MOTORU, KUPON SİSTEMİ VE ÖDEME AKIŞI
# ==============================================================================


def mevcut_tasarim_baglamini_oku(klasor: str) -> str:
    """1. adımdaki sayfalardan renk paleti, font ailesi ve navbar yapısını toplar."""
    parcalar = []
    for dosya in ONCEKI_SAYFALAR:
        yol = os.path.join(klasor, dosya)
        if os.path.exists(yol):
            with open(yol, "r", encoding="utf-8") as f:
                icerik = f.read()

            style_bloklari = re.findall(
                r"<style[^>]*>.*?</style>", icerik, flags=re.DOTALL | re.IGNORECASE
            )
            nav_bloklari = re.findall(
                r"<(?:nav|header)[^>]*>.*?</(?:nav|header)>",
                icerik,
                flags=re.DOTALL | re.IGNORECASE,
            )

            ozet = [f"--- {dosya} ---"]
            if style_bloklari:
                ozet.append("CSS / Stil:\n" + "\n".join(style_bloklari[:2]))
            if nav_bloklari:
                ozet.append("Üst Menü (Navbar):\n" + "\n".join(nav_bloklari[:2]))
            if len(ozet) == 1:
                ozet.append(icerik[:2500])

            parcalar.append("\n".join(ozet))

    if not parcalar:
        return "Mevcut HTML dosyası bulunamadı; modern, temiz ve responsive bir e-ticaret tasarımı kullan."
    return "\n\n".join(parcalar)


def adim2_sistem_talimati(tasarim_baglami: str) -> str:
    return f"""Sen kıdemli bir Frontend ve E-Ticaret mimarısın.
Görevin: 1. adımda üretilen e-ticaret vitriniyle görsel ve yapısal olarak tam uyumlu olacak şekilde
`app.js`, `cart.html` ve `checkout.html` dosyalarını TEK BİR YANITTA üretmektir.

TASARIM TUTARLILIĞI BAĞLAMI (1. ADIMDAN):
Aşağıdaki renk paletini, font ailesini ve üst menü (navbar) yapısını birebir koru:
{tasarim_baglami}

ÇIKTI FORMATI KURALLARI (ZORUNLU):
Yanıtında açıklama, markdown kod bloğu (```) veya ekstra metin BULUNMASIN.
Tam olarak şu üç ayıracı kullan ve her birinin içine eksiksiz kodu yaz:
===APP.JS===
(buraya app.js kodu)
===CART.HTML===
(buraya cart.html kodu)
===CHECKOUT.HTML===
(buraya checkout.html kodu)

TEKNİK GEREKSİNİMLER VE İŞ KURALLARI:

1. `app.js` (Ortak Sepet & Durum Motoru):
- `localStorage` anahtarı: `'eticaret_sepet'`, JSON dizisi formatı: `[{{id, ad, fiyat, gorsel, adet, stok}}]`.
- `sepeteEkle(urun, adet = 1)`: `urun` nesnesi (`id, ad, fiyat, gorsel, stok`) veya ürün `id`'si verildiğinde (gerekirse `products.json` üzerinden çekerek) sepete ekler; ürün sepette varsa adedini artırır ama `stok` sınırını asla aşmaz. `window.sepeteEkle` olarak dışa aktar.
- `adetDegistir(id, delta)`: Sepetteki ürünün adedini `delta` kadar değiştirir (`+1` veya `-1`). Adet 0 veya altına düşerse ürünü sepetten kaldırır; artışta `stok` sınırını aşmaz.
- `urunuSil(id)`: İlgili ürünü sepetten siler.
- `sepetiTemizle()`: `'eticaret_sepet'` verisini temizler ve rozeti günceller.
- Global Rozet & Bildirim: Tüm sayfalarda `#sepet-sayac` elementinin metnini toplam ürün adediyle anlık günceller. Ürün eklendiğinde ekranın sağ üstünde 3 saniye görünüp kaybolan Toast bildirimi ("Ürün sepete eklendi!") gösterir.
- Sayfa yüklendiğinde (`DOMContentLoaded`) rozeti günceller; üst menüdeki sepet ikonunun/bağlantısının `cart.html`'e yönlenmesini sağlar.

2. `cart.html` (Sepetim & Kupon Sistemi):
- 1. adımın tasarımına, fontuna ve navbar'ına sadık kal; `<script src="app.js"></script>` ekle.
- Dinamik Sepet Tablosu: Ürün görseli, adı, birim fiyatı, `-` / `+` adet kontrol butonları, satır toplamı ve silme butonu. Sepet boşsa "Sepetiniz şu an boş" mesajı ve `index.html`'e yönlenen "Alışverişe Dön" butonu göster.
- İndirim Kuponu Motoru:
  - `'OGRENCI20'` -> ara toplam üzerinden %20 indirim
  - `'HOSGELDIN100'` -> 100 TL sabit indirim (ara toplamdan fazla olamaz)
  - Geçersiz kupon girildiğinde kırmızı uyarı mesajı göster.
- Sipariş Özeti Kartı: Ara Toplam, İndirim Tutarı, Kargo Ücreti (1500 TL ve üzeri ücretsiz / 0 TL, 1500 TL altında 75 TL), KDV (%20) ve Genel Toplam dinamik hesaplansın. Uygulanan kupon ve hesaplanan tutarlar `localStorage`'da (`'eticaret_siparis_ozeti'`) saklansın.
- "Ödemeye Geç" butonu `checkout.html`'e yönlendirsin.

3. `checkout.html` (Ödeme & Sipariş Onayı):
- 1. adımın tasarımına, fontuna ve navbar'ına sadık kal; `<script src="app.js"></script>` ekle.
- Teslimat Adresi Formu: Ad Soyad, Telefon (`05XX` format kontrolü, örn. `/^05\d{9}$/` boşluklar temizlendikten sonra), İl/İlçe ve Açık Adres alanları (doğrulama hataları anlaşılır şekilde gösterilsin).
- İnteraktif Sanal Kredi Kartı:
  - Kart Numarası (4'lü gruplar halinde boşluklu format ve görsel kartta anlık güncelleme)
  - Kart Sahibi (büyük harf / anlık güncelleme)
  - Son Kullanma Tarihi (`AA/YY` formatında anlık güncelleme)
  - CVV alanına odaklanıldığında/tıklandığında kartın 180 derece dönmesi (CSS 3D flip: `perspective`, `transform-style: preserve-3d`, `backface-visibility: hidden`, `rotateY(180deg)`).
- Sipariş Onayı & Takip Kodu: Form doğrulamaları geçildikten sonra "Siparişi Onayla" tıklandığında sepet temizlensin (`sepetiTemizle()`), `#SP-2026-XXXX` formatında rastgele Sipariş Numarası (ör. `#SP-2026-4819`) üretilsin ve teslimat + ürün + tutar özet fişi ekranda gösterilsin.
"""


def adim2_bloklari_ayristir(yanit_metni: str) -> dict[str, str]:
    temiz_metin = kod_blogu_temizle(yanit_metni)
    desen = re.compile(
        r"===\s*APP\.JS\s*===\s*(.*?)\s*"
        r"===\s*CART\.HTML\s*===\s*(.*?)\s*"
        r"===\s*CHECKOUT\.HTML\s*===\s*(.*)",
        flags=re.DOTALL | re.IGNORECASE,
    )
    eslesme = desen.search(temiz_metin)
    if not eslesme:
        raise ValueError(
            "2. Adım yanıtında beklenen ===APP.JS===, ===CART.HTML=== ve ===CHECKOUT.HTML=== "
            "ayıraçları bulunamadı."
        )

    return {
        "app.js": eslesme.group(1).strip() + "\n",
        "cart.html": eslesme.group(2).strip() + "\n",
        "checkout.html": eslesme.group(3).strip() + "\n",
    }


def onceki_sayfalara_script_bagla(klasor: str) -> None:
    """1. adımdaki HTML sayfalarına app.js script etiketini otomatik ekler."""
    for sayfa in ONCEKI_SAYFALAR:
        yol = os.path.join(klasor, sayfa)
        if not os.path.exists(yol):
            print(f"[UYARI] Sayfa bulunamadı, atlandı: {yol}")
            continue

        with open(yol, "r", encoding="utf-8") as f:
            icerik = f.read()

        if 'src="app.js"' in icerik or "src='app.js'" in icerik:
            print(f"[ATLANDI] app.js zaten bağlı: {yol}")
            continue

        if "</body>" in icerik.lower():
            yeni_icerik = re.sub(
                r"</body>",
                '<script src="app.js"></script>\n</body>',
                icerik,
                count=1,
                flags=re.IGNORECASE,
            )
        else:
            yeni_icerik = icerik + '\n<script src="app.js"></script>\n'

        with open(yol, "w", encoding="utf-8") as f:
            f.write(yeni_icerik)
        print(f"[OK] app.js bağlandı: {yol}")


def adim2_calistir(client: genai.Client, klasor: str) -> None:
    print("\n=== 2. ADIM BAŞLIYOR: Sepet, Kupon ve Ödeme Entegrasyonu ===")
    tasarim_baglami = mevcut_tasarim_baglamini_oku(klasor)
    sistem_talimati = adim2_sistem_talimati(tasarim_baglami)

    kullanici_istegi = (
        "1. adım vitrininle uyumlu app.js, cart.html ve checkout.html dosyalarını "
        "tüm kurallara göre tek seferde üret."
    )

    print(f"Gemini API ({MODEL_ADI}) ile 2. adım dosyaları üretiliyor...")
    response = client.models.generate_content(
        model=MODEL_ADI,
        contents=kullanici_istegi,
        config=types.GenerateContentConfig(
            system_instruction=sistem_talimati,
            temperature=0.2,
            max_output_tokens=16000,
        ),
    )

    if not response.text:
        raise RuntimeError("2. Adımda modelden boş yanıt döndü.")

    dosyalar = adim2_bloklari_ayristir(response.text)
    dosyalari_kaydet(klasor, dosyalar)
    onceki_sayfalara_script_bagla(klasor)
    print("2. adım dosyaları oluşturuldu ve tüm sayfalara bağlandı!")


# ==============================================================================
# ANA ÇALIŞTIRICI
# ==============================================================================


def main() -> None:
    if not API_KEY:
        print("HATA: API_KEY tanımlı değil.", file=sys.stderr)
        sys.exit(1)

    client = genai.Client(api_key=API_KEY)

    try:
        adim1_calistir(client, PROJE_KLASORU)
        adim2_calistir(client, PROJE_KLASORU)
    except Exception as err:
        print(f"\nHATA OLUŞTU: {err}", file=sys.stderr)
        sys.exit(1)

    print(f"\nTÜM PROJE HAZIR! '{PROJE_KLASORU}' klasöründe oluşturulan dosyalar:")
    for dosya in sorted(os.listdir(PROJE_KLASORU)):
        print(f"  - {dosya}")

    print("\nTest etmek için terminalde şu komutları çalıştır:")
    print(f"  cd {PROJE_KLASORU}")
    print("  python -m http.server 8000")
    print("  Tarayıcıda aç: http://localhost:8000")


if __name__ == "__main__":
    main()