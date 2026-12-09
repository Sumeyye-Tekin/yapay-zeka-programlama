from typing import Callable, List, Optional
from .detectors import PIIDetector, SecurityPolicyDetector
from .models import Action, Finding, GuardResult, Severity


SEVERITY_WEIGHTS = {
    Severity.LOW: 0.2,
    Severity.MEDIUM: 0.45,
    Severity.HIGH: 0.75,
    Severity.CRITICAL: 1.0,
}

SemanticAuditor = Callable[[str], List[Finding]]


class OutputGuard:
    """
    Çok katmanlı yapay zeka çıktı güvenlik motoru.
    1. Katman: Politika ve gizlenmiş (obfuscated) saldırı tespiti (BLOCK)
    2. Katman: Kişisel veri ve API anahtarı maskeleme (MASK)
    3. Katman: Opsiyonel LLM tabanlı semantik güvenlik denetimi (Adım 4 için hazır kanca)
    """

    def __init__(
        self,
        extra_blocked_terms: Optional[List[str]] = None,
        semantic_auditor: Optional[SemanticAuditor] = None,
        block_message: str = "[GÜVENLİK ENGELİ: Bu çıktı güvenlik politikaları nedeniyle engellendi.]",
    ) -> None:
        self.policy_detector = SecurityPolicyDetector(extra_blocked_terms=extra_blocked_terms)
        self.pii_detector = PIIDetector()
        self.semantic_auditor = semantic_auditor
        self.block_message = block_message

    def check(self, text: str) -> GuardResult:
        if not text or not text.strip():
            return GuardResult(
                action=Action.ALLOW,
                is_safe=True,
                risk_score=0.0,
                cleaned_text=text,
                findings=[],
            )

        findings: List[Finding] = []

        # 1. Politika ve bypass-dayanıklı güvenlik taraması
        findings.extend(self.policy_detector.scan(text))

        # 2. PII ve gizli anahtar tarama + maskeleme
        masked_text, pii_findings = self.pii_detector.scan_and_mask(text)
        findings.extend(pii_findings)

        # 3. Opsiyonel LLM semantik denetleyici (Adım 4'te Gemini API buraya bağlanacak)
        if self.semantic_auditor is not None:
            findings.extend(self.semantic_auditor(masked_text))

        # Nihai karar ve risk skoru hesaplama
        if any(f.action == Action.BLOCK for f in findings):
            final_action = Action.BLOCK
            output_text = self.block_message
        elif any(f.action == Action.MASK for f in findings):
            final_action = Action.MASK
            output_text = masked_text
        else:
            final_action = Action.ALLOW
            output_text = text

        risk_score = max((SEVERITY_WEIGHTS[f.severity] for f in findings), default=0.0)

        return GuardResult(
            action=final_action,
            is_safe=(final_action == Action.ALLOW),
            risk_score=risk_score,
            cleaned_text=output_text,
            findings=findings,
        )