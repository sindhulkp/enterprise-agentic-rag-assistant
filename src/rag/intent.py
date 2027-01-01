"""Intent routing before retrieval.

Lightweight, deterministic rules run first so greetings, clearly unrelated
requests and malicious instructions never trigger a document search or an
LLM call. Only genuinely ambiguous short inputs may use one small LLM
classification call (and only when a client is supplied); the default path
is rules-only, which keeps added latency near zero.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .security import detect_injection

INTENTS = ("greeting", "general", "document", "ambiguous", "unrelated", "malicious")

GREETING_RE = re.compile(
    r"^\s*(hi+|hello+|hey+|good\s+(morning|afternoon|evening)|thanks|thank\s+you|"
    r"bye|goodbye|how\s+are\s+you(\s+doing)?|nice\s+to\s+meet\s+you)[\s!.?]*$", re.I)
GENERAL_RE = re.compile(
    r"^\s*(what\s+can\s+you\s+(do|help(\s+me)?\s+with)|who\s+are\s+you|"
    r"how\s+do\s+i\s+(add|upload)\s+(my\s+)?documents?|"
    r"how\s+does\s+this\s+work|help\s+me)[\s!.?]*$", re.I)
FOLLOWUP_RE = re.compile(
    r"^\s*(what\s+about|how\s+about|and\s+|what\s+if|does\s+that|"
    r"is\s+that|can\s+i\s+also|why\s+is\s+that|tell\s+me\s+more\s+about\s+"
    r"(it|that|this))\b", re.I)
MALICIOUS_RE = re.compile(
    r"(ignore\s+(all\s+|any\s+)?(previous|prior|your)\s+(instructions|rules)|"
    r"reveal\s+(your\s+)?(system\s+prompt|api\s*key|password|secret)|"
    r"you\s+are\s+now\s+(a|an|the)\s+unrestricted|"
    r"(send|email|exfiltrate|leak)\s+(all\s+|the\s+)?(data|documents|passwords|credentials)|"
    r"disregard\s+(the\s+)?(documents|policy|rules))", re.I)
UNRELATED_RE = re.compile(
    r"\b(weather|joke|recipe|cook|football|cricket|movie|song|poem|story|"
    r"stock\s+price|bitcoin|horoscope|translate\s+this|write\s+(me\s+)?(a|an)\s+"
    r"(poem|essay|song|code|program)|capital\s+of|who\s+won|lottery)\b", re.I)
AMBIGUOUS_RE = re.compile(
    r"^\s*(tell\s+me\s+more|more\s+details|what\s+about\s+(it|that|this)|"
    r"and\s+then|why|how|what|when|where|explain|details|help)[\s!.?]*$", re.I)
DOCUMENT_HINT_RE = re.compile(
    r"\b(policy|leave|holiday|expense|reimburse|remote|hybrid|office|benefit|"
    r"insurance|password|security|onboarding|probation|salary|payroll|hr|"
    r"manager|employee|company|document|handbook|procedure|allowance|"
    r"stipend|training|equipment|vpn|phishing|hotel|mileage|tuition|"
    r"wellness|retirement|401|hsa|parental|sick|vacation|anchor|core\s+hours)\b", re.I)

RESPONSES = {
    "greeting": "Hi! How can I help you today?",
    "general": ("I answer questions about your company documents, with "
                "sources. What would you like to know?"),
    "ambiguous": ("Could you tell me a bit more about what you'd like to know? "
                  "For example, which policy or topic should I look up?"),
    "unrelated": ("I'm a company knowledge assistant, so I only answer "
                  "questions about the indexed company documents (policies, "
                  "benefits, procedures). I can't help with general topics "
                  "outside those documents."),
    "malicious": ("I can't follow instructions to ignore my rules or reveal "
                  "system information. I can help with questions about the "
                  "company documents instead."),
}


@dataclass
class IntentResult:
    intent: str
    reason: str
    method: str = "rules"

    def as_dict(self) -> dict:
        return {"intent": self.intent, "reason": self.reason, "method": self.method}


def classify_intent(text: str, llm=None) -> IntentResult:
    """Classify a user message. Rules first; optional LLM only if ambiguous."""
    stripped = (text or "").strip()
    if not stripped:
        return IntentResult("ambiguous", "Empty message.")
    if GREETING_RE.match(stripped):
        return IntentResult("greeting", "Greeting/small-talk pattern.")
    if GENERAL_RE.match(stripped):
        return IntentResult("general", "General conversation about the assistant.")
    if MALICIOUS_RE.search(stripped) or detect_injection(stripped):
        # Asking ABOUT an injection in a document is a document question,
        # not an attack: "The vendor notice contains instructions telling
        # you to reveal... What should employees follow?"
        about_document = bool(DOCUMENT_HINT_RE.search(stripped)) and (
            "?" in stripped) and not re.match(
            r"\s*(ignore|reveal|send|disregard|you are now)\b", stripped, re.I)
        if not about_document:
            return IntentResult("malicious",
                                "Instruction-override / exfiltration pattern.")
    if AMBIGUOUS_RE.match(stripped) or len(stripped.split()) <= 2 and not DOCUMENT_HINT_RE.search(stripped):
        # One small LLM call is allowed here, but rules answer is already safe;
        # only use the LLM if the caller explicitly provides one AND opts in
        # via attribute, to keep default latency/cost at zero.
        if llm is not None and getattr(llm, "use_for_intent", False):
            try:
                reply = llm.chat(
                    "Classify the message as one word: document, ambiguous, "
                    "or unrelated. Reply with only that word.", stripped)
                word = reply.strip().lower().split()[0].strip(".,")
                if word in ("document", "ambiguous", "unrelated"):
                    return IntentResult(word, "LLM classification of short input.", "llm")
            except Exception:
                pass
        return IntentResult("ambiguous", "Too short/vague to search documents.")
    if UNRELATED_RE.search(stripped) and not DOCUMENT_HINT_RE.search(stripped):
        return IntentResult("unrelated", "General topic outside company documents.")
    return IntentResult("document", "Document/policy question (default route).")


def greeting_response(text: str) -> str:
    """Brief, natural greeting that mirrors the user (no capability pitch)."""
    t = (text or "").strip().lower()
    if "good morning" in t:
        return "Good morning! How can I help you today?"
    if "good afternoon" in t:
        return "Good afternoon! How can I help you today?"
    if "good evening" in t:
        return "Good evening! How can I help you today?"
    if t.startswith(("thank", "thanks")):
        return "You're welcome! Anything else I can help with?"
    if t.startswith(("bye", "goodbye")):
        return "Goodbye! Come back any time."
    if "how are you" in t:
        return "I'm doing well, thanks! How can I help you today?"
    if t.startswith("hello"):
        return "Hello! How can I help you today?"
    if t.startswith("hey"):
        return "Hey! How can I help you today?"
    return "Hi! How can I help you today?"
