import re

from app.schemas.orchestrator import Complexity, IntentAnalysis

_CATEGORY_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("learning", (r"\blearn(?:ing)?\b", r"\bstudy\b", r"\bteach\b", r"\bexplain\b", r"\bunderstand\b")),
    ("coding", (r"\bcode\b", r"\bcoding\b", r"\bimplement\b", r"\bdebug\b", r"\bfix\b", r"\brefactor\b", r"\bsoftware\b", r"\bprogram(?:ming)?\b")),
    ("research", (r"\bresearch\b", r"\binvestigat(?:e|ion)\b", r"\bsource(?:s)?\b", r"\bcompare\b", r"\bfind out\b", r"\blook up\b")),
    ("writing", (r"\bwrite\b", r"\bwriting\b", r"\bdraft\b", r"\bcompose\b", r"\bsummar(?:y|ize|ise)\b", r"\breport\b", r"\bdocumentation\b")),
    ("creative", (r"\bcreat(?:e|ive|ivity)\b", r"\bdesign\b", r"\bbrainstorm\b", r"\bidea(?:s)?\b", r"\bstory\b", r"\bvisual\b")),
    ("communication", (r"\bemail\b", r"\bcommunicat(?:e|ion)\b", r"\bannouncement\b", r"\bmessage\b", r"\bpresentation\b")),
    ("analytics", (r"\banaly[sz](?:e|ing|is)\b", r"\bdata\b", r"\bmetric(?:s)?\b", r"\bcalculate\b", r"\binsight(?:s)?\b")),
    ("security", (r"\bsecur(?:ity|e)\b", r"\bvulnerabilit(?:y|ies)\b", r"\baudit\b", r"\bthreat\b", r"\bquality\b", r"\breliability\b")),
)

_CATEGORY_CAPABILITIES = {
    "learning": ("learning",),
    "coding": ("coding",),
    "research": ("research",),
    "writing": ("writing",),
    "creative": ("creative",),
    "communication": ("communication",),
    "analytics": ("analytics",),
    "security": ("security",),
    "general": ("clarification",),
}


class IntentClassifier:
    def classify(self, goal: str) -> IntentAnalysis:
        normalized_goal = goal.casefold()
        detected = [
            category
            for category, patterns in _CATEGORY_PATTERNS
            if any(re.search(pattern, normalized_goal) for pattern in patterns)
        ]
        if not detected:
            detected = ["general"]

        category = detected[0] if len(detected) == 1 else "multi_step"
        required_capabilities = list(
            dict.fromkeys(
                capability
                for detected_category in detected
                for capability in _CATEGORY_CAPABILITIES[detected_category]
            )
        )
        requirements = [
            f"{detected_category.capitalize()} support requested"
            for detected_category in detected
        ]
        complexity = self._complexity(goal, detected)
        return IntentAnalysis(
            category=category,
            detected_categories=detected,
            extracted_requirements=requirements,
            complexity=complexity,
            required_capabilities=required_capabilities,
        )

    @staticmethod
    def _complexity(goal: str, categories: list[str]) -> Complexity:
        if len(categories) >= 3 or len(goal) > 700:
            return "high"
        if len(categories) == 2 or len(goal) > 220:
            return "medium"
        return "low"
