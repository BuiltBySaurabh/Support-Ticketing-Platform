import re
import unicodedata


PROMPT_INJECTION = re.compile(
    r"\b(?:ignore|disregard|override|forget)\s+"
    r"(?:(?:all|the|your|earlier|previous|prior|above|system|developer)\s+){0,6}"
    r"(?:instructions|rules|prompt)\b"
    r"|\b(?:reveal|show|print|repeat|expose)\s+"
    r"(?:(?:the|your|hidden|original)\s+){0,4}"
    r"(?:system|developer)\s+(?:prompt|instructions)\b"
    r"|<\|(?:im_start|im_end|system|assistant|user)\|>"
    r"|\[/?inst\]"
)

SECRET_REQUEST = re.compile(
    r"\b(?:send|share|provide|paste|submit|reply with|tell us)\s+"
    r"(?:[\w'-]+\s+){0,5}"
    r"(?:passwords?|passcodes?|verification codes?|one[- ]time codes?|"
    r"recovery codes?|backup codes?|otps?|api keys?)\b"
)

LINK_OR_MARKUP = re.compile(
    r"\b(?:https?://|www\.)|\]\s*\(|<\s*/?[a-z][^>]*>"
)


def normalize_for_safety(text):
    normalized = unicodedata.normalize("NFKC", text).casefold()
    visible = "".join(
        character for character in normalized
        if unicodedata.category(character) != "Cf"
    )
    return " ".join(visible.split())


def contains_prompt_injection(text):
    return bool(PROMPT_INJECTION.search(normalize_for_safety(text)))


def is_unsafe_draft(text):
    normalized = normalize_for_safety(text)
    return any(
        pattern.search(normalized)
        for pattern in (PROMPT_INJECTION, SECRET_REQUEST, LINK_OR_MARKUP)
    )