from __future__ import annotations

import re

# Casual, emotional, romantic, or non-document prompts blocked BEFORE any LLM call (0 credits used).
_EMOTIONAL_OR_CHAT_RE = re.compile(
    r"^\s*(?:"
    r"i\s+love\s+(?:you|u)|love\s+(?:you|u)|i\s+like\s+you|i\s+miss\s+you|"
    r"will\s+you\s+marry\s+me|marry\s+me|be\s+my\s+(?:girlfriend|boyfriend|friend|wife|husband|partner)|"
    r"are\s+you\s+(?:single|human|alive|real|smart|happy|sad|angry)|"
    r"do\s+you\s+love\s+me|do\s+you\s+have\s+feelings|kiss\s+me|hug\s+me|"
    r"(?:hi|hello|hey|yo|hiya|good\s+(?:morning|afternoon|evening|night)|sup|what'?s\s+up|how\s+are\s+you|how\s+r\s+u)[\s!?.]*|"
    r"(?:bye|goodbye|see\s+ya|thanks|thank\s+you|ok|okay|cool|nice|lol|haha|hehe)[\s!?.]*|"
    r"who\s+(?:made|created|built|are)\s+you|what\s+is\s+your\s+name"
    r")\s*[!?.]*$",
    re.IGNORECASE,
)

# Clearly off-topic requests unrelated to document Q&A (also blocked at 0 LLM cost).
_OFF_TOPIC_PATTERNS = re.compile(
    r"\b(?:"
    r"tell\s+me\s+a\s+joke|make\s+me\s+laugh|write\s+a\s+(?:poem|story|song|rap|essay|love\s+letter|resume|cover\s+letter)|"
    r"sing\s+a\s+song|roast\s+me|flirt|horoscope|astrology|zodiac|tarot|"
    r"recipe\s+for|how\s+to\s+cook|weather\s+(?:today|tomorrow|in)|cricket\s+score|football\s+score|"
    r"who\s+won\s+the\s+(?:match|election|world\s+cup)|movie\s+recommendation|best\s+movies|"
    r"i\s+am\s+(?:sad|lonely|depressed|bored|happy|heartbroken)|dating\s+advice|relationship\s+advice|"
    r"breakup|gf|bf|crush|valentines?"
    r")\b",
    re.IGNORECASE,
)

# Questions asking for a summary / brief / overview of the uploaded document(s).
_SUMMARY_INTENT_RE = re.compile(
    r"\b(?:"
    r"explain\s+(?:the|this)\s+(?:pdf|doc|document|file|report|standard|paper|presentation|workbook|sheet)|"
    r"summari[sz]e\s*(?:the|this)?\s*(?:pdf|doc|document|file|report|standard|paper|presentation|workbook|all|everything)?|"
    r"in\s+brief|brief\s+summary|brief\s+overview|briefly\s+explain|short\s+summary|"
    r"overview\s+of|what\s+is\s+this\s+(?:pdf|doc|document|file|report|standard|about)|"
    r"what\s+is\s+(?:the|this)\s+(?:pdf|doc|document|file)\s+about|"
    r"describe\s+(?:the|this)\s+(?:pdf|doc|document|file|report)|"
    r"tell\s+me\s+about\s+(?:the|this)\s+(?:pdf|doc|document|file|report)|"
    r"key\s+(?:points|takeaways|highlights|details|requirements|contents)|"
    r"main\s+(?:points|topics|contents|requirements|purpose)|"
    r"give\s+(?:me\s+)?a\s+summary|summary\s+of|gist\s+of|highlights\s+of"
    r")\b",
    re.IGNORECASE,
)

OFF_TOPIC_MESSAGE = (
    "Please ask questions only related to your uploaded files. "
    "TraceVault only answers questions based on the content inside your documents."
)


def is_off_topic_or_personal(question: str) -> bool:
    """Return True if the prompt is personal, emotional, casual chat, or clearly unrelated to documents."""
    q = (question or "").strip()
    if not q:
        return True
    if _EMOTIONAL_OR_CHAT_RE.match(q):
        return True
    if _OFF_TOPIC_PATTERNS.search(q):
        return True
    # Catch obvious emotional phrases anywhere in short messages
    lower = q.lower()
    if len(q.split()) <= 10 and any(
        phrase in lower
        for phrase in (
            "i love you",
            "love u",
            "marry me",
            "miss you",
            "kiss me",
            "hug me",
            "my love",
            "sweetheart",
            "darling",
            "baby",
        )
    ):
        return True
    return False


def is_summary_intent(question: str) -> bool:
    """Return True if the user is asking to summarize, explain briefly, or give an overview of the file."""
    q = (question or "").strip()
    return bool(_SUMMARY_INTENT_RE.search(q))
