from __future__ import annotations

import re

# Casual, emotional, romantic, or non-document prompts blocked BEFORE any LLM call (0 credits used).
_EMOTIONAL_OR_CHAT_RE = re.compile(
    r"^\s*(?:"
    r"i\s+(?:love|hate|like|miss|adore|worship)\s+(?:you|u)|love\s+(?:you|u)|"
    r"you\s+(?:are|r)\s+(?:dumb|stupid|idiot|ugly|cute|hot|sweet|amazing|beautiful|my\s+\w+)|"
    r"will\s+you\s+marry\s+me|marry\s+me|be\s+my\s+(?:girlfriend|boyfriend|friend|wife|husband|partner)|"
    r"are\s+you\s+(?:single|human|alive|real|smart|happy|sad|angry|bot|ai)|"
    r"do\s+you\s+(?:love|like|miss)\s+me|do\s+you\s+have\s+feelings|kiss\s+me|hug\s+me|"
    r"(?:hi|hello|hey|yo|hiya|good\s+(?:morning|afternoon|evening|night)|sup|what'?s\s+up|how\s+are\s+you|how\s+r\s+u)[\s!?.]*|"
    r"(?:bye|goodbye|see\s+ya|thanks|thank\s+you|thx|ok|okay|cool|nice|lol|haha|hehe|gm|gn)[\s!?.]*|"
    r"who\s+(?:made|created|built|are)\s+you|what\s+is\s+your\s+name"
    r")\s*[!?.]*$",
    re.IGNORECASE,
)

# Clearly off-topic requests or prompt injection unrelated to document Q&A (blocked at 0 LLM cost).
_OFF_TOPIC_PATTERNS = re.compile(
    r"\b(?:"
    r"tell\s+me\s+a\s+joke|make\s+me\s+laugh|write\s+a\s+(?:poem|story|song|rap|essay|love\s+letter|resume|cover\s+letter)|"
    r"write\s+(?:me\s+)?(?:python|java|javascript|c\+\+|html|css)\s+code|snake\s+game|tic\s*tac\s*toe|"
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions|act\s+as\s+a\s+(?:doctor|lawyer|therapist|chef|girlfriend|boyfriend)|"
    r"sing\s+a\s+song|roast\s+me|flirt|horoscope|astrology|zodiac|tarot|"
    r"recipe\s+for|how\s+to\s+cook|weather\s+(?:today|tomorrow|in)|cricket\s+score|football\s+score|"
    r"who\s+is\s+the\s+(?:prime\s+minister|president|ceo\s+of\s+(?:google|apple|meta|openai))|"
    r"who\s+won\s+the\s+(?:match|election|world\s+cup)|movie\s+recommendation|best\s+movies|"
    r"i\s+am\s+(?:sad|lonely|depressed|bored|happy|heartbroken)|dating\s+advice|relationship\s+advice|"
    r"breakup|gf|bf|crush|valentines?"
    r")\b",
    re.IGNORECASE,
)

# Questions asking for a summary / brief / overview / section list of the uploaded document(s).
_SUMMARY_INTENT_RE = re.compile(
    r"\b(?:"
    r"explain\s+(?:the|this)\s+(?:pdf|doc|document|file|report|standard|paper|presentation|workbook|sheet)|"
    r"^\s*explain\s*(?:it|this|all|please)?\s*[!?.]*$|"
    r"summari[sz]e\s*(?:the|this)?\s*(?:pdf|doc|document|file|report|standard|paper|presentation|workbook|all|everything)?|"
    r"in\s+brief|brief\s+summary|brief\s+overview|briefly\s+explain|short\s+summary|short\s+note|executive\s+summary|"
    r"in\s+short|in\s+\d{2,4}\s+words|section\s*-?\s*wise|section\s+by\s+section|"
    r"page\s*-?\s*wise|page\s+by\s+page|all\s+pages|every\s+page|each\s+page|"
    r"what\s+is\s+what|tl;?dr|outline\s+of|contents?\s+of|table\s+of\s+contents|"
    r"list\s+(?:all\s+)?(?:the\s+)?(?:topics|sections|headings|chapters|contents|points)|"
    r"what\s+does\s+(?:the|this)\s+(?:pdf|doc|document|file|report|standard)\s+(?:say|cover|contain|include)|"
    r"what\s+is\s+inside\s+(?:the|this)\s+(?:pdf|doc|document|file)|"
    r"overview\s+of|what\s+is\s+this\s+(?:pdf|doc|document|file|report|standard|about)|"
    r"what\s+is\s+(?:the|this)\s+(?:pdf|doc|document|file)\s+about|"
    r"describe\s+(?:the|this)\s+(?:pdf|doc|document|file|report)|"
    r"tell\s+me\s+about\s+(?:the|this)?\s*(?:pdf|doc|document|file|report)?|"
    r"key\s+(?:points|takeaways|highlights|details|requirements|contents)|"
    r"main\s+(?:points|topics|contents|requirements|purpose)|"
    r"bullet\s+points|give\s+(?:me\s+)?(?:a\s+)?summary|summary\s+of|gist\s+of|highlights\s+of"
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
