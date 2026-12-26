"""Explicit user-controlled speaking-language preferences for Live."""

from __future__ import annotations

import re
from dataclasses import dataclass

from config.settings import get_speaking_language_setting, set_speaking_language_setting


LANGUAGES = {
    "english": "English",
    "hindi": "Hindi",
    "kannada": "Kannada",
    "tamil": "Tamil",
    "telugu": "Telugu",
    "malayalam": "Malayalam",
    "spanish": "Spanish",
    "french": "French",
    "german": "German",
}


@dataclass(frozen=True)
class LanguageChange:
    changed: bool
    language: str
    mode: str


class SpeakingLanguageController:
    def __init__(self) -> None:
        language, mode = get_speaking_language_setting()
        if str(language).strip().casefold() == "en":
            language = "English"
        self.language = str(language).strip() or "English"
        self.mode = str(mode).strip().upper() if str(mode).strip().upper() in {"AUTO", "LOCKED"} else "LOCKED"

    def snapshot(self) -> dict[str, str]:
        return {"language": self.language, "mode": self.mode}

    def apply_explicit_request(self, text: str) -> LanguageChange:
        value = str(text or "").strip()
        lower = value.casefold()
        if not value:
            return LanguageChange(False, self.language, self.mode)
        if re.search(r"\b(follow whichever|use whichever|auto(?:matic)?(?:ally)?)\b.*\blanguage", lower):
            changed = self.mode != "AUTO"
            self.mode = "AUTO"
            if changed:
                set_speaking_language_setting(self.language, self.mode)
            return LanguageChange(changed, self.language, self.mode)

        explicit = re.search(
            r"\b(?:speak|talk|respond|reply)\s+(?:in|using)\s+([a-zA-Z]+)\b|"
            r"\b(?:lock|switch)\s+(?:your\s+)?language\s+to\s+([a-zA-Z]+)\b|"
            r"\bfrom\s+now\s+on,?\s+speak\s+in\s+([a-zA-Z]+)\b",
            lower,
        )
        if not explicit:
            return LanguageChange(False, self.language, self.mode)
        requested = next((group for group in explicit.groups() if group), "")
        language = LANGUAGES.get(requested.casefold())
        if language is None:
            return LanguageChange(False, self.language, self.mode)
        changed = language != self.language or self.mode != "LOCKED"
        self.language = language
        self.mode = "LOCKED"
        if changed:
            set_speaking_language_setting(self.language, self.mode)
        return LanguageChange(changed, self.language, self.mode)
