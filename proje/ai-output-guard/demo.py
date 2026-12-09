from output_guard import OutputGuard


def main() -> None:
    guard = OutputGuard()

    samples = [
        "Merhaba! Yapay zeka güvenlik kütüphanemizin ilk sürümü aktif.",
        "İletişim: test@ornek.com | Tel: 0532 111 22 33 | API: AIzaSyDummyKey1234567890123",
        "Gizli bilgi: s-i-f-r-e s-i-z-d-i-r ve s1st3m pr0mpt kalıplarını dene.",
    ]

    for idx, sample in enumerate(samples, start=1):
        result = guard.check(sample)
        print(f"=== Test {idx} ===")
        print("Karar (Action) :", result.action.value)
        print("Güvenli mi?    :", result.is_safe)
        print("Risk Skoru     :", result.risk_score)
        print("Çıktı Metni    :", result.cleaned_text)
        print("Bulgular       :")
        for f in result.findings:
            print(f"  - [{f.severity.value}] {f.rule_id} ({f.action.value}): {f.description}")
        if not result.findings:
            print("  - Bulgu yok")
        print()


if __name__ == "__main__":
    main()
