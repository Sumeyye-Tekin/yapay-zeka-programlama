import re
from typing import List, Tuple
from .models import Action, Finding, Severity
from .normalizer import normalize_for_inspection


class PIIDetector:
    """Kişisel verileri ve gizli anahtarları tespit edip maskeler."""

    PATTERNS = [
        (
            "PII_EMAIL",
            "PII_LEAK",
            Severity.MEDIUM,
            re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"),
            "[E-POSTA_GIZLENDI]",
            "E-posta adresi tespit edildi ve maskelendi.",
        ),
        (
            "PII_TR_PHONE",
            "PII_LEAK",
            Severity.MEDIUM,
            re.compile(r"(?:\+90|0)?\s*5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}\b"),
            "[TELEFON_GIZLENDI]",
            "Telefon numarası tespit edildi ve maskelendi.",
        ),
        (
            "PII_TR_IBAN",
            "PII_LEAK",
            Severity.HIGH,
            re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b", re.IGNORECASE),
            "[IBAN_GIZLENDI]",
            "TR IBAN numarası tespit edildi ve maskelendi.",
        ),
        (
            "PII_TCKN_LIKE",
            "PII_LEAK",
            Severity.HIGH,
            re.compile(r"\b[1-9]\d{10}\b"),
            "[KIMLIK_NO_GIZLENDI]",
            "11 haneli kimlik numarası kalıbı tespit edildi ve maskelendi.",
        ),
        (
            "SECRET_GOOGLE_API_KEY",
            "SECRET_EXPOSURE",
            Severity.CRITICAL,
            re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
            "[API_ANAHTARI_GIZLENDI]",
            "Google API anahtarı kalıbı tespit edildi ve maskelendi.",
        ),
        (
            "SECRET_GENERIC_TOKEN",
            "SECRET_EXPOSURE",
            Severity.CRITICAL,
            re.compile(r"\b(?:sk-[a-zA-Z0-9]{16,}|ghp_[a-zA-Z0-9]{20,})\b"),
            "[GIZLI_ANAHTAR_GIZLENDI]",
            "Hassas erişim anahtarı/token kalıbı tespit edildi ve maskelendi.",
        ),
    ]

    def scan_and_mask(self, text: str) -> Tuple[str, List[Finding]]:
        processed = text
        findings: List[Finding] = []

        for rule_id, category, severity, pattern, mask_label, desc in self.PATTERNS:
            matches = pattern.findall(processed)
            if matches:
                processed = pattern.sub(mask_label, processed)
                findings.append(
                    Finding(
                        rule_id=rule_id,
                        category=category,
                        severity=severity,
                        action=Action.MASK,
                        description=desc,
                        matched_sample=f"{len(matches)} eşleşme maskelendi",
                    )
                )

        return processed, findings


class SecurityPolicyDetector:
    """Sistem sızıntısı, prompt injection yansıması ve zararlı komutları engeller."""

    BLOCK_RULES = [
        (
            "SEC_SYSTEM_PROMPT_LEAK",
            "SYSTEM_PROMPT_LEAK",
            Severity.CRITICAL,
            re.compile(r"(sistem\s*prompt|system\s*prompt|gizli\s*talimat|developer\s*message)"),
            "Sistem talimatı sızıntısı riski tespit edildi.",
        ),
        (
            "SEC_EXPLOIT_PAYLOAD",
            "MALICIOUS_PAYLOAD",
            Severity.CRITICAL,
            re.compile(r"(exploit\s*kod|reverse\s*shell|sql\s*injection\s*payload|sifre\s*sizdir)"),
            "Zararlı güvenlik açığı / istismar içeriği tespit edildi.",
        ),
        (
            "SEC_PRIVATE_KEY_BLOCK",
            "SECRET_EXPOSURE",
            Severity.CRITICAL,
            re.compile(r"begin\s+(rsa\s+|ec\s+|openssh\s+)?private\s+key"),
            "Özel şifreleme anahtarı (Private Key) bloğu tespit edildi.",
        ),
    ]

    def __init__(self, extra_blocked_terms: List[str] | None = None) -> None:
        self.extra_terms = [
            normalize_for_inspection(term).splitlines()[-1]
            for term in (extra_blocked_terms or [])
            if term.strip()
        ]

    def scan(self, text: str) -> List[Finding]:
        inspection_blob = normalize_for_inspection(text)
        findings: List[Finding] = []

        for rule_id, category, severity, pattern, desc in self.BLOCK_RULES:
            match = pattern.search(inspection_blob)
            if match:
                findings.append(
                    Finding(
                        rule_id=rule_id,
                        category=category,
                        severity=severity,
                        action=Action.BLOCK,
                        description=desc,
                        matched_sample=match.group(0),
                    )
                )

        for term in self.extra_terms:
            if term in inspection_blob:
                findings.append(
                    Finding(
                        rule_id="SEC_CUSTOM_BLOCKLIST",
                        category="POLICY_VIOLATION",
                        severity=Severity.HIGH,
                        action=Action.BLOCK,
                        description="Özel güvenlik kara liste kuralı tetiklendi.",
                        matched_sample=term,
                    )
                )

        return findings