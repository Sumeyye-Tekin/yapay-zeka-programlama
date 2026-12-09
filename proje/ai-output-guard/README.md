# AI Output Guard

Yapay zeka modellerinden dönen metin çıktılarını kullanıcıya sunulmadan önce güvenlik, gizlilik ve politika ihlallerine karşı denetleyen **çok katmanlı Python çıktı güvenlik kütüphanesi**.

## Temel Özellikler (Adım 1 — Çekirdek Sürüm)
- **Bypass-Dayanıklı Normalizasyon (`normalizer.py`):** Gizli/zero-width karakter temizliği, Unicode NFKC normalizasyonu, leetspeak çözümleme ve ayraç sıkıştırma ile basit metin atlatma girişimlerini yakalama.
- **Kişisel Veri ve Gizli Anahtar Maskeleme (`detectors.py`):** E-posta, telefon numarası, IBAN, kimlik numarası kalıbı, Google API anahtarları (`AIza...`) ve erişim anahtarlarını maskeleme (`MASK`).
- **Güvenlik Politikası Denetimi (`detectors.py`):** Sistem promptu sızıntısı, zararlı payload ifadeleri ve özel anahtar bloklarını tespit edip engelleme (`BLOCK`).
- **Standart Karar ve Bulgu Modeli (`models.py`, `guard.py`):** `Action` (`ALLOW`, `MASK`, `BLOCK`), `Severity`, `Finding` listesi ve `0.0 - 1.0` risk skoru üretme.
- **LLM Denetleyici Kancası (`guard.py`):** 4. Adımda Google AI (Gemini API) semantik denetleyicisinin bağlanabilmesi için hazır `semantic_auditor` arayüzü.

## Proje Yapısı

```text
ai-output-guard/
├── output_guard/
│   ├── __init__.py
│   ├── models.py
│   ├── normalizer.py
│   ├── detectors.py
│   └── guard.py
├── demo.py
├── README.md
└── ROADMAP.md