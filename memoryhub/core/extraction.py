"""Entity extraction from memory content."""

from __future__ import annotations

import re
from typing import Optional


# Common entity patterns
ENTITY_PATTERNS = {
    "person": re.compile(r"""(?:^|\s)([A-Z][a-z]+(?:\s[A-Z][a-z]+)+)(?:\s|$|[,.!?])"""),
    "email": re.compile(r"""[\w.+-]+@[\w-]+\.[\w.-]+"""),
    "url": re.compile(r"""https?://[^\s<>"{}|\\^`\[\]]+"""),
    "date": re.compile(r"""\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}"""),
    "version": re.compile(r"""v?\d+\.\d+(?:\.\d+)?(?:-[a-zA-Z0-9]+)?"""),
    "hashtag": re.compile(r"""#(\w+)"""),
    "mention": re.compile(r"""@(\w+)"""),
    "file_path": re.compile(r"""(?:/[\w.-]+){2,}|[A-Z]:\\[\w\\.-]+"""),
    "ip_address": re.compile(r"""\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}"""),
    "uuid": re.compile(r"""[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"""),
}

# Common technology/tool names to detect
TECH_KEYWORDS = {
    "python", "javascript", "typescript", "rust", "golang", "java", "c++", "c#",
    "react", "vue", "angular", "svelte", "nextjs", "next.js", "nuxt",
    "fastapi", "flask", "django", "express", "nestjs",
    "postgresql", "mysql", "mongodb", "redis", "sqlite",
    "docker", "kubernetes", "k8s", "terraform", "ansible",
    "aws", "gcp", "azure", "cloudflare", "vercel", "netlify",
    "git", "github", "gitlab", "bitbucket",
    "openai", "anthropic", "claude", "gpt", "gemini", "mistral",
    "langchain", "llamaindex", "llama-index", "huggingface",
    "pytorch", "tensorflow", "scikit-learn", "numpy", "pandas",
    "linux", "macos", "windows", "ubuntu", "debian",
    "nginx", "apache", "caddy",
    "vscode", "vim", "neovim", "emacs",
    "slack", "discord", "telegram", "whatsapp",
    "jira", "confluence", "notion", "obsidian",
}

# Project/service name patterns
SERVICE_PATTERN = re.compile(r"""(?:project|service|app|repo|library|package|module)\s+(?:named?\s+)?['"]?([a-zA-Z][a-zA-Z0-9_-]{1,50})['"]?""", re.IGNORECASE)


def extract_entities(text: str) -> list[dict]:
    """Extract entities from text.

    Returns:
        List of extracted entities with type and value.
    """
    entities = []
    seen = set()

    # Pattern-based extraction
    for entity_type, pattern in ENTITY_PATTERNS.items():
        for match in pattern.finditer(text):
            value = match.group(0).strip()
            if value and value.lower() not in seen:
                seen.add(value.lower())
                entities.append({
                    "entity": value,
                    "type": entity_type,
                })

    # Technology detection
    text_lower = text.lower()
    for tech in TECH_KEYWORDS:
        if tech in text_lower and tech not in seen:
            seen.add(tech)
            entities.append({
                "entity": tech,
                "type": "technology",
            })

    # Project/service name detection
    for match in SERVICE_PATTERN.finditer(text):
        name = match.group(1)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            entities.append({
                "entity": name,
                "type": "project",
            })

    return entities


def extract_sentiment(text: str) -> Optional[float]:
    """Simple rule-based sentiment analysis.

    Returns:
        Float between -1.0 (negative) and 1.0 (positive).
    """
    positive_words = {
        "good", "great", "excellent", "amazing", "awesome", "love", "like",
        "happy", "thanks", "thank", "perfect", "wonderful", "fantastic",
        "brilliant", "helpful", "appreciate", "success", "win", "best",
        "beautiful", "nice", "cool", "superb", "outstanding", "agree",
    }
    negative_words = {
        "bad", "terrible", "awful", "hate", "dislike", "angry", "sad",
        "error", "fail", "broken", "wrong", "problem", "issue", "bug",
        "crash", "slow", "frustrating", "annoying", "horrible", "worst",
        "disappointed", "stupid", "impossible", "stuck", "confused",
    }

    words = text.lower().split()
    if not words:
        return None

    pos_count = sum(1 for w in words if w in positive_words)
    neg_count = sum(1 for w in words if w in negative_words)
    total = pos_count + neg_count

    if total == 0:
        return 0.0

    return round((pos_count - neg_count) / total, 2)
