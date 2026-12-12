"""Static configuration: modifier library, intent patterns, content/SERP mappings.

Everything here is plain data so it can be extended without touching the logic.
"""

from datetime import datetime

CURRENT_YEAR = datetime.now().year

# --------------------------------------------------------------------------
# Modifier library (used for seed keyword expansion)
#   PREFIX modifiers build "<modifier> <seed>", SUFFIX modifiers "<seed> <modifier>".
#   The category name doubles as the keyword's `modifier_type`.
# --------------------------------------------------------------------------
PREFIX_MODIFIERS = {
    "informational": [
        "guide to", "tips for", "examples of", "definition of", "benefits of",
        "introduction to", "basics of", "learn",
    ],
    "commercial": ["best", "top", "top rated", "best free", "best paid", "alternative to"],
    "transactional": ["buy", "cheap", "discount", "order"],
    "navigational": ["official"],
    "year_based": ["latest", "new", "updated"],
}

SUFFIX_MODIFIERS = {
    "informational": ["tutorial", "guide", "tips", "examples", "definition", "meaning", "benefits"],
    "commercial": ["vs", "review", "alternatives", "pros and cons", "rating", "comparison"],
    "transactional": ["price", "pricing", "cost", "free trial", "download", "coupon", "deal"],
    "navigational": ["login", "sign up", "dashboard", "portal"],
    "long_tail": [
        "for beginners", "step by step", "for small business", "for students",
        "near me", "for marketers", "for free", "checklist", "templates",
        "course", "certification",
    ],
    "year_based": [str(CURRENT_YEAR), str(CURRENT_YEAR + 1)],
}

# Natural-language question templates ({s} = seed keyword)
QUESTION_TEMPLATES = {
    "what": ["what is {s}", "what does {s} mean"],
    "how": ["how does {s} work", "how to use {s}", "how to learn {s}"],
    "why": ["why is {s} important"],
    "when": ["when to use {s}"],
    "where": ["where to learn {s}"],
    "which": ["which {s} is best"],
    "who": ["who uses {s}"],
    "can": ["can beginners learn {s}"],
    "is": ["is {s} worth it"],
}

# Relative search-volume factor by intent (navigational/transactional queries
# are typically rarer than informational ones).
VOLUME_INTENT_FACTOR = {
    "informational": 1.0,
    "commercial": 0.8,
    "transactional": 0.6,
    "navigational": 0.5,
}

# --------------------------------------------------------------------------
# Search-intent patterns. Matching is on whole words / phrases (see assistant.py)
# `weight` lets strong signals (e.g. "buy") outrank weak ones (e.g. "best").
# --------------------------------------------------------------------------
INTENT_PATTERNS = {
    "transactional": {
        "keywords": {
            "buy": 3, "purchase": 3, "order": 2, "price": 3, "pricing": 3,
            "cost": 2, "cheap": 3, "discount": 3, "deal": 2, "coupon": 3,
            "free trial": 3, "download": 2, "subscribe": 2, "hire": 2,
            "near me": 2, "for sale": 3, "quote": 2,
        },
        "content_type": ["Product Page", "Landing Page", "Pricing Page"],
    },
    "commercial": {
        "keywords": {
            "best": 2, "top": 2, "review": 3, "reviews": 3, "comparison": 3,
            "compare": 3, "vs": 3, "versus": 3, "alternative": 3,
            "alternatives": 3, "rating": 2, "pros and cons": 3, "recommended": 2,
            "top rated": 3,
        },
        "content_type": ["Review", "Comparison", "Listicle", "Buyer's Guide"],
    },
    "navigational": {
        "keywords": {
            "login": 4, "log in": 4, "sign in": 4, "sign up": 4, "signup": 4,
            "dashboard": 3, "account": 2, "portal": 3, "official": 3,
            "website": 2, "app download": 2,
        },
        "content_type": ["Homepage", "Login Page", "Dashboard"],
    },
    "informational": {
        "keywords": {
            "how": 2, "what": 2, "why": 2, "when": 2, "where": 2, "who": 2,
            "which": 1, "can": 1, "is": 1, "guide": 3, "tutorial": 3,
            "tips": 2, "learn": 2, "definition": 3, "meaning": 3,
            "examples": 2, "benefits": 2, "introduction": 2, "basics": 2,
            "for beginners": 2, "step by step": 3, "checklist": 2,
            "templates": 1, "course": 1, "certification": 1,
        },
        "content_type": ["Blog Post", "How-to Guide", "Tutorial", "FAQ"],
    },
}

# Tie-break order when two intents score equally (earlier wins).
INTENT_PRIORITY = ["transactional", "commercial", "navigational", "informational"]

# --------------------------------------------------------------------------
# Content type recommendation: first matching cue wins, otherwise the intent
# default (INTENT_PATTERNS[...]["content_type"][0]) is used.
# --------------------------------------------------------------------------
CONTENT_TYPE_RULES = [
    ("how to", "How-to Guide"),
    ("step by step", "How-to Guide"),
    ("tutorial", "Tutorial"),
    ("what is", "Blog Post (Definition)"),
    ("definition", "Blog Post (Definition)"),
    ("meaning", "Blog Post (Definition)"),
    ("why", "Blog Post"),
    ("checklist", "Downloadable Checklist"),
    ("templates", "Template Library"),
    ("examples", "Examples Roundup"),
    ("course", "Course Landing Page"),
    ("certification", "Course Landing Page"),
    ("vs", "Comparison Page"),
    ("versus", "Comparison Page"),
    ("alternative", "Alternatives Roundup"),
    ("review", "Review"),
    ("best", "Listicle"),
    ("top", "Listicle"),
    ("pros and cons", "Comparison Page"),
    ("price", "Pricing Page"),
    ("pricing", "Pricing Page"),
    ("cost", "Pricing Page"),
    ("free trial", "Landing Page"),
    ("coupon", "Landing Page"),
    ("discount", "Landing Page"),
    ("buy", "Product Page"),
    ("download", "Download Page"),
    ("near me", "Local Landing Page"),
    ("login", "Login Page"),
    ("sign up", "Sign-up Page"),
    ("dashboard", "Dashboard"),
]

# --------------------------------------------------------------------------
# SERP feature suggestions
# --------------------------------------------------------------------------
SERP_FEATURES_BY_INTENT = {
    "informational": ["Featured Snippet", "People Also Ask"],
    "commercial": ["Review Stars", "Comparison Table", "People Also Ask"],
    "transactional": ["Shopping Ads", "Pricing Rich Result", "Sitelinks"],
    "navigational": ["Sitelinks", "Knowledge Panel"],
}
SERP_FEATURES_BY_CUE = {
    "how to": ["How-to Rich Result", "Video Carousel"],
    "tutorial": ["Video Carousel"],
    "near me": ["Local Pack", "Maps"],
    "examples": ["Image Pack"],
    "what is": ["Featured Snippet (Definition)", "Knowledge Panel"],
    "vs": ["Comparison Table"],
    "review": ["Review Stars"],
    "step by step": ["How-to Rich Result"],
    "course": ["Course Carousel"],
}

# Volume buckets used for estimation: words -> (min, max) monthly searches
VOLUME_RANGES = {
    1: (50_000, 200_000),
    2: (10_000, 50_000),
    3: (2_000, 15_000),
    4: (500, 4_000),
    5: (100, 1_500),
}

# Difficulty ranges per intent (0-100)
DIFFICULTY_RANGES = {
    "transactional": (60, 90),
    "commercial": (50, 80),
    "informational": (20, 60),
    "navigational": (10, 40),
}

# CPC ranges per intent (USD)
CPC_RANGES = {
    "transactional": (2.0, 10.0),
    "commercial": (1.0, 5.0),
    "informational": (0.2, 2.0),
    "navigational": (0.1, 1.0),
}

# Priority score weights (sum = 100). See assistant.calculate_priority_score.
PRIORITY_WEIGHTS = {"volume": 40, "ease": 40, "intent": 12, "cpc": 8}

# Business value of each intent for the priority score (0-1)
INTENT_VALUE = {
    "transactional": 1.0,
    "commercial": 0.85,
    "informational": 0.5,
    "navigational": 0.2,
}
