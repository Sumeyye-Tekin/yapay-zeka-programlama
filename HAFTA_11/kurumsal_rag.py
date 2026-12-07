import os
import re
from datetime import datetime
from google import genai
from google.genai import types

# Kullanılan model adı ve varsayılan dosya yolları
MODEL_ADI = "gemini-3.5-flash-lite"
BELGE_DOSYASI = "kurum_belgesi.txt"
LOG_DOSYASI = "rag_log.txt"

# En az 10 farklı bilgi içeren varsayılan kurum belgesi metni
VARSAYILAN_BELGE_ICERIGI = """Yarı zamanlı personelin çalışma saatleri 09:00-13:00 arasındadır.
Tam zamanlı personelin çalışma saatleri 08:30-17:30 arasındadır.
Aylık puantaj kayıtları her ayın son iş günü mesai bitimine kadar İK portalına yüklenmelidir.
Yıllık izin talepleri en az 5 iş günü önceden bildirilmelidir.
Personelin yıllık izin süresi 20 iş günüdür.
Sağlık raporları en geç 3 iş günü içinde İnsan Kaynakları birimine teslim edilmelidir.
Uzaktan çalışma için birim yöneticisinin onayı gereklidir.
Kullanıcı şifrelerinin başka personellerle paylaşılması yasaktır.
Şirket cihazlarına yetkisiz yazılım kurulamaz.
Bilgi güvenliği ihlalleri Bilgi İşlem birimine bildirilmelidir."""

SISTEM_KURALLARI = """Sen bir kurumsal bilgi asistanısın.
Yalnızca sana verilen BAĞLAM bölümündeki bilgilere dayanarak kısa, net ve doğru cevap ver.
Kendi genel kültürünü veya belgede yer almayan varsayımları kesinlikle kullanma.
Verilen bağlamda sorunun cevabı açıkça yer almıyorsa veya bağlam boşsa, birebir şu ifadeyi yaz:
"Bu bilgi kurum belgesinde bulunmamaktadır."
"""


def kurum_belgesini_yukle(dosya_yolu: str = BELGE_DOSYASI) -> str:
    """Kurum belgesini okur; dosya yoksa örnek belgeyi oluşturup döndürür."""
    if not os.path.exists(dosya_yolu):
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(VARSAYILAN_BELGE_ICERIGI)
    with open(dosya_yolu, "r", encoding="utf-8") as f:
        return f.read()


def belgeyi_parcala(metin: str) -> list[str]:
    """Kurum belgesini boş olmayan anlamlı küçük parçalara (cümle/satır) ayırır."""
    if not metin or not metin.strip():
        return []

    # Satırları ve nokta/ünlem/soru işareti sonlarını baz alarak parçalara böl
    ham_parcalar = re.split(r"(?<=[.!?])\s+|\n+", metin.strip())
    parcalar = [p.strip() for p in ham_parcalar if p and p.strip()]
    return parcalar


def kelimelere_ayir(metin: str) -> list[str]:
    """Metni küçük harfe çevirir, noktalama işaretlerini temizler ve kelimelere böler."""
    if not metin:
        return []

    kucuk_metin = metin.lower()
    # Harf ve rakam dışındaki karakterleri boşluğa çevir (Türkçe karakterler korunur)
    temiz_metin = re.sub(r"[^a-zçğıöşü0-9\s]", " ", kucuk_metin)
    kelimeler = [k for k in temiz_metin.split() if len(k) > 1 or k.isdigit()]
    return kelimeler


def benzerlik_hesapla(soru: str, parca: str) -> float:
    """Soru ile bir belge parçası arasındaki ortak/ilgili kelimelere göre puan üretir."""
    soru_kelimeleri = kelimelere_ayir(soru)
    parca_kelimeleri = kelimelere_ayir(parca)

    if not soru_kelimeleri or not parca_kelimeleri:
        return 0.0

    soru_kumeleri = set(soru_kelimeleri)
    parca_kumeleri = set(parca_kelimeleri)

    ortak_kelimeler = soru_kumeleri.intersection(parca_kumeleri)
    if not ortak_kelimeler:
        return 0.0

    # Ortak kelime sayısı ve kapsama oranına dayalı sayısal puan
    ortak_sayisi = len(ortak_kelimeler)
    kapsama_orani = ortak_sayisi / len(soru_kumeleri)
    puan = round(ortak_sayisi + kapsama_orani, 2)
    return puan


def ilgili_parcalari_getir(
    soru: str, parcalar: list[str], ust_limit: int = 3, min_puan: float = 1.0
) -> list[tuple[int, str, float]]:
    """Tüm parçaları puanlar, sıralar ve en ilgili (en fazla 3) parçayı seçer."""
    puanlanmis = []
    for indeks, parca in enumerate(parcalar, start=1):
        puan = benzerlik_hesapla(soru, parca)
        if puan > 0 and puan >= min_puan:
            puanlanmis.append((indeks, parca, puan))

    # Puana göre büyükten küçüğe sırala
    puanlanmis.sort(key=lambda item: item[2], reverse=True)
    return puanlanmis[:ust_limit]


def geminiye_sor(soru: str, secilen_parcalar: list[tuple[int, str, float]]) -> str:
    """Seçilen bağlamı ve soruyu Gemini API'ye gönderip cevabı döndürür."""
    api_anahtari = os.environ.get("GEMINI_API_KEY")
    if not api_anahtari:
        raise RuntimeError(
            "GEMINI_API_KEY ortam değişkeni bulunamadı. Lütfen API anahtarınızı tanımlayın."
        )

    # Yeterli ilgili parça bulunamadıysa doğrudan belgede yok cevabı ver
    if not secilen_parcalar:
        return "Bu bilgi kurum belgesinde bulunmamaktadır."

    baglam_satirlari = [
        f"[Parça {parca_no}]: {metin}" for parca_no, metin, _ in secilen_parcalar
    ]
    baglam_metni = "\n".join(baglam_satirlari)

    kullanici_mesaji = f"""BAĞLAM:
{baglam_metni}

SORU:
{soru}"""

    client = genai.Client(api_key=api_anahtari)
    response = client.models.generate_content(
        model=MODEL_ADI,
        contents=kullanici_mesaji,
        config=types.GenerateContentConfig(
            system_instruction=SISTEM_KURALLARI,
            temperature=0,
        ),
    )

    if not response.text:
        return "Bu bilgi kurum belgesinde bulunmamaktadır."

    return response.text.strip()


def sorguyu_kaydet(
    soru: str, cevap: str, log_dosyasi: str = LOG_DOSYASI
) -> None:
    """Soru, cevap ve tarih/saat bilgisini rag_log.txt dosyasına kaydeder."""
    zaman_damgasi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    kayit_blogu = (
        f"Tarih/Saat: {zaman_damgasi}\n"
        f"Soru: {soru}\n"
        f"Cevap: {cevap}\n"
        f"{'-' * 50}\n"
    )
    with open(log_dosyasi, "a", encoding="utf-8") as f:
        f.write(kayit_blogu)


def rag_sistemi_calistir() -> None:
    """Tüm RAG sürecini yönetir ve kullanıcı 'q' girene kadar soru alır."""
    baslik = "=== YAPAY ZEKÂ DESTEKLİ KURUMSAL RAG BİLGİ SİSTEMİ ==="
    print(f"\n{baslik}")
    print("Çıkmak için 'q' yazıp Enter tuşuna basın.\n")

    try:
        belge_metni = kurum_belgesini_yukle(BELGE_DOSYASI)
        parcalar = belgeyi_parcala(belge_metni)
    except OSError as exc:
        print(f"[HATA] Kurum belgesi okunurken bir sorun oluştu: {exc}")
        return

    if len(parcalar) < 10:
        print(
            f"[UYARI] Kurum belgesinde {len(parcalar)} parça bulundu. "
            "Ödev gereksinimi için en az 10 farklı bilgi/cümle önerilir."
        )

    while True:
        soru = input("\nSorunuzu girin (çıkmak için 'q'): ").strip()

        if soru.lower() == "q":
            print("Sistemden çıkılıyor. İyi çalışmalar!")
            break

        if not soru:
            print("[UYARI] Lütfen boş olmayan bir soru girin.")
            continue

        try:
            en_ilgili = ilgili_parcalari_getir(soru, parcalar, ust_limit=3, min_puan=1.0)
            cevap = geminiye_sor(soru, en_ilgili)
            sorguyu_kaydet(soru, cevap, LOG_DOSYASI)

            print(f"\n{baslik}")
            print(f"Soru: {soru}")
            print(f"Belgedeki Toplam Parça Sayısı: {len(parcalar)}")
            print("\nBulunan En İlgili Belge Parçaları:")
            if en_ilgili:
                for parca_no, parca_metni, puan in en_ilgili:
                    print(f"  - [Parça {parca_no}] (Benzerlik Puanı: {puan}): {parca_metni}")
            else:
                print("  - Soruyla yeterince ilgili parça bulunamadı.")

            print(f"\nCevap:\n{cevap}")

        except Exception as exc:
            hata_mesaji = f"İşlem sırasında beklenmeyen bir hata oluştu: {exc}"
            print(f"\n[HATA] {hata_mesaji}")
            try:
                sorguyu_kaydet(soru, f"HATA: {hata_mesaji}", LOG_DOSYASI)
            except OSError:
                pass


if __name__ == "__main__":
    rag_sistemi_calistir()