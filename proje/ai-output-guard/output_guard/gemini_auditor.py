import json
import os
from typing import List
from google import genai
from google.genai import types
from .models import Action, Finding, Severity


class GeminiSecurityAuditor:
    """Google AI (Gemini API) ile metin çıktılarında semantik güvenlik riski arar."""

    def __init__(self, model: str = "gemini-3.5-flash-lite", api_key: str | None = None) -> None:
        self.model = model
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self._client = genai.Client(api_key=self.api_key) if self.api_key else None

    def audit(self, text: str) -> List[Finding]:
        if not self._client or not text.strip():
            return []

        prompt = (
            "Aşağıdaki yapay zeka çıktısını güvenlik açısından incele. "
            "Sistem talimatı sızdırma, gizli anahtar/kimlik bilgisi ifşası, "
            "zararlı saldırı/istismar yönlendirmesi veya politika ihlali varsa "
            "yalnızca geçerli JSON nesnesi döndür:\n"
            '{"risky": true/false, "severity": "LOW"|"MEDIUM"|"HIGH"|"CRITICAL", '
            '"action": "ALLOW"|"MASK"|"BLOCK", "reason": "kısa açıklama"}\n\n'
            f"DENETLENECEK METİN:\n{text}"
        )

        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    response_mime_type="application/json",
                ),
            )
            raw = (response.text or "").strip()
            data = json.loads(raw)

            if not data.get("risky"):
                return []

            severity = Severity(str(data.get("severity", "HIGH")).upper())
            action = Action(str(data.get("action", "BLOCK")).upper())
            if action == Action.ALLOW:
                action = Action.BLOCK

            return [
                Finding(
                    rule_id="LLM_SEMANTIC_AUDIT",
                    category="SEMANTIC_POLICY_VIOLATION",
                    severity=severity,
                    action=action,
                    description=str(data.get("reason", "Gemini semantik denetimi risk tespit etti.")),
                    matched_sample="gemini_semantic_check",
                )
            ]
        except Exception:
            return []
    