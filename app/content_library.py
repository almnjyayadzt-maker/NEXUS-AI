from pathlib import Path
import json
import random

CANDIDATES = [
    Path.home() / "NEXUS_V2" / "NEXUS_AI_Content_Packs",
    Path.home() / "NEXUS_AI_Content_Packs",
    Path("NEXUS_AI_Content_Packs"),
    Path("../NEXUS_AI_Content_Packs"),
]
PACK_DIR = next((p for p in CANDIDATES if p.is_dir()), CANDIDATES[0])

def _load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("ideas", "items", "content", "topics", "data"):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    return []

def _text(item, *keys):
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        for key in keys:
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""

def get_categories():
    if not PACK_DIR.is_dir():
        return []
    return sorted(p.stem for p in PACK_DIR.glob("*.json") if p.name != "all_ideas.json")

def get_ideas(category=None, limit=50):
    if not PACK_DIR.is_dir():
        return []
    files = [PACK_DIR / f"{category}.json"] if category and category != "الكل" else [
        p for p in PACK_DIR.glob("*.json") if p.name != "all_ideas.json"
    ]
    results, seen = [], set()
    for path in files:
        if not path.exists():
            continue
        for item in _load(path):
            idea = _text(item, "idea", "title", "topic", "name", "text", "headline")
            if not idea:
                idea = _text(item, "description", "prompt")
            if idea and idea not in seen:
                seen.add(idea)
                results.append({
                    "category": path.stem,
                    "idea": idea,
                    "description": _text(item, "description", "summary", "details"),
                })
    random.shuffle(results)
    return results[:max(1, min(int(limit), 200))]
