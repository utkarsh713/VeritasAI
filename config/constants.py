"""Static constants: design tokens, limits, UI copy and feed lists."""

# ── Original VeritasAI design tokens ────────────────────────────────────
COLORS = {
    "bg": "#030508",
    "bg2": "#080d14",
    "bg3": "#0d1520",
    "red": "#ff1a1a",
    "blue": "#00d4ff",
    "yellow": "#ffd700",
    "green": "#00ff88",
    "text": "#e8edf5",
    "muted": "#6b7a8d",
    "orange": "#ff6600",
    "purple": "#8800ff",
}

# ── Input limits (same as the original UI: maxlength=5000, min 20) ───────
MAX_CHARS = 5000
MIN_CHARS = 20
SHORT_TEXT_WORDS = 30   # below this the analysis is flagged as low-reliability

VERDICTS = ("FAKE", "SUSPICIOUS", "REAL")

# ── Navigation (same five sections as the original top bar) ──────────────
NAV_ITEMS = [
    ("detect", "🎯 Detector"),
    ("news", "📰 Live News"),
    ("dashboard", "📊 Dashboard"),
    ("url", "🔗 URL Analyzer"),
    ("history", "📋 History"),
]

# ── News categories requested for the Streamlit version ──────────────────
NEWS_CATEGORIES = [
    ("general", "🌐 General"),
    ("india", "🇮🇳 India"),
    ("world", "🌍 World"),
    ("technology", "💻 Technology"),
    ("business", "📈 Business"),
    ("sports", "🏏 Sports"),
    ("health", "🏥 Health"),
    ("entertainment", "🎬 Entertainment"),
]

# NewsAPI.org parameters per category (country is applied from settings).
NEWSAPI_QUERY = {
    "general": {"category": "general", "country": True},
    "india": {"category": "general", "country": "in"},
    "world": {"q": "world", "language": "en", "country": False},
    "technology": {"category": "technology", "country": True},
    "business": {"category": "business", "country": True},
    "sports": {"category": "sports", "country": True},
    "health": {"category": "health", "country": True},
    "entertainment": {"category": "entertainment", "country": True},
}

# Key-less live fallback: public RSS feeds published by the news outlets.
# These are fetched at runtime; nothing here is pre-baked "news".
RSS_FEEDS = {
    "general": [
        ("BBC News", "https://feeds.bbci.co.uk/news/rss.xml"),
        ("The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss"),
        ("NDTV", "https://feeds.feedburner.com/ndtvnews-top-stories"),
    ],
    "india": [
        ("The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss"),
        ("NDTV", "https://feeds.feedburner.com/ndtvnews-top-stories"),
        ("Times of India", "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"),
    ],
    "world": [
        ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("The Hindu", "https://www.thehindu.com/news/international/feeder/default.rss"),
    ],
    "technology": [
        ("BBC News", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
        ("The Hindu", "https://www.thehindu.com/sci-tech/technology/feeder/default.rss"),
    ],
    "business": [
        ("BBC News", "https://feeds.bbci.co.uk/news/business/rss.xml"),
        ("The Hindu", "https://www.thehindu.com/business/feeder/default.rss"),
    ],
    "sports": [
        ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml"),
        ("The Hindu", "https://www.thehindu.com/sport/feeder/default.rss"),
    ],
    "health": [
        ("BBC News", "https://feeds.bbci.co.uk/news/health/rss.xml"),
    ],
    "entertainment": [
        ("BBC News", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"),
    ],
}

NEWS_PAGE_SIZE = 12

# ── Example texts (verbatim from the original index.html) ────────────────
EXAMPLES = [
    "SHOCKING: Scientists discover miracle cure for all diseases that MAINSTREAM MEDIA won't cover! Big Pharma is trying to BAN this information. SHARE before it gets DELETED!!! This revolutionary treatment has been EXPOSED by a brave whistleblower insider. They DON'T WANT YOU TO KNOW about this hidden truth!",
    "According to a study published in the New England Journal of Medicine, researchers from Johns Hopkins University have found that regular exercise reduces cardiovascular disease risk by approximately 35%. The study, conducted over five years with 10,000 participants, was peer-reviewed by independent scientists. Health officials confirmed the findings align with existing medical consensus.",
    "BOMBSHELL EXPOSED: Government secretly putting mind-control chemicals in drinking water!! Whistleblower REVEALS the shocking truth they've been hiding for decades. Nobody is talking about this CONSPIRACY! Wake up sheeple! Share this before it's CENSORED and taken down forever!!!",
]

DISCLAIMER = (
    "VeritasAI estimates risk from language patterns. A REAL verdict is not "
    "proof that an article is factually correct and a FAKE verdict is not "
    "proof that it is false. Always verify with multiple trusted sources."
)

TRUSTED_FACT_CHECKERS = [
    ("Alt News", "https://www.altnews.in"),
    ("BOOM", "https://www.boomlive.in"),
    ("PIB Fact Check", "https://factcheck.pib.gov.in"),
    ("Snopes", "https://www.snopes.com"),
    ("PolitiFact", "https://www.politifact.com"),
]

APP_NAME = "VeritasAI"
APP_TAGLINE = "Intelligence Platform"
