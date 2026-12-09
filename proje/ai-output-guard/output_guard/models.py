from dataclasses import dataclass, field
from enum import Enum
from typing import List


class Action(str, Enum):
    ALLOW = "ALLOW"
    MASK = "MASK"
    BLOCK = "BLOCK"


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class Finding:
    rule_id: str
    category: str
    severity: Severity
    action: Action
    description: str
    matched_sample: str = ""


@dataclass
class GuardResult:
    action: Action
    is_safe: bool
    risk_score: float
    cleaned_text: str
    findings: List[Finding] = field(default_factory=list)