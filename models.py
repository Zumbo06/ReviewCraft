"""Data models and template definitions for ReviewCraft."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ReviewDomain(str, Enum):
    VIDEO_GAME = "Video Game"
    MOVIE = "Movie"
    BOOK = "Book"
    TECH_HARDWARE = "Tech Hardware"
    OTHER = "Other"


class ScoringMode(str, Enum):
    MANUAL = "Manual"
    SMART = "Smart"


# ---------------------------------------------------------------------------
# Sub-score definition
# ---------------------------------------------------------------------------

@dataclass
class SubScore:
    name: str
    value: float = 5.0        # 0-10
    weight: float = 0.25      # 0.0 – 1.0  (fractions that sum to 1)

    def to_dict(self) -> dict:
        return {"name": self.name, "value": self.value, "weight": self.weight}

    @classmethod
    def from_dict(cls, d: dict) -> SubScore:
        return cls(**d)


# ---------------------------------------------------------------------------
# Template catalogue – domain-specific fields & sub-score presets
# ---------------------------------------------------------------------------

DOMAIN_FIELDS: dict[ReviewDomain, list[str]] = {
    ReviewDomain.VIDEO_GAME: ["Developer", "Platform", "Playtime", "Performance"],
    ReviewDomain.MOVIE:      ["Director", "Cast", "Cinematography", "Runtime"],
    ReviewDomain.BOOK:       ["Author", "Genre", "Pacing", "Page Count"],
    ReviewDomain.TECH_HARDWARE: ["Manufacturer", "Category", "Price", "Specs"],
    ReviewDomain.OTHER:      ["Creator", "Category", "Release Year", "Notes"],
}

DEFAULT_SUB_SCORES: dict[ReviewDomain, list[SubScore]] = {
    ReviewDomain.VIDEO_GAME: [
        SubScore("Gameplay", 5.0, 0.30),
        SubScore("Visuals", 5.0, 0.20),
        SubScore("Story", 5.0, 0.20),
        SubScore("Audio", 5.0, 0.15),
        SubScore("Value", 5.0, 0.15),
    ],
    ReviewDomain.MOVIE: [
        SubScore("Acting", 5.0, 0.25),
        SubScore("Direction", 5.0, 0.25),
        SubScore("Cinematography", 5.0, 0.20),
        SubScore("Script", 5.0, 0.15),
        SubScore("Soundtrack", 5.0, 0.15),
    ],
    ReviewDomain.BOOK: [
        SubScore("Writing Quality", 5.0, 0.30),
        SubScore("Characters", 5.0, 0.25),
        SubScore("Plot", 5.0, 0.25),
        SubScore("Pacing", 5.0, 0.20),
    ],
    ReviewDomain.TECH_HARDWARE: [
        SubScore("Build Quality", 5.0, 0.25),
        SubScore("Performance", 5.0, 0.25),
        SubScore("Features", 5.0, 0.25),
        SubScore("Value", 5.0, 0.25),
    ],
    ReviewDomain.OTHER: [
        SubScore("Quality", 5.0, 0.30),
        SubScore("Enjoyment", 5.0, 0.30),
        SubScore("Originality", 5.0, 0.20),
        SubScore("Value", 5.0, 0.20),
    ],
}


# ---------------------------------------------------------------------------
# Main Review data model
# ---------------------------------------------------------------------------

@dataclass
class Review:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    domain: ReviewDomain = ReviewDomain.VIDEO_GAME
    title: str = ""
    cover_image_path: str = ""          # local file path or URL
    release_date: str = ""
    domain_fields: dict[str, str] = field(default_factory=dict)

    # Content
    body_text: str = ""
    pros: list[str] = field(default_factory=list)
    cons: list[str] = field(default_factory=list)

    # Scoring
    scoring_mode: ScoringMode = ScoringMode.MANUAL
    manual_score: str = ""              # free-form e.g. "8.5/10"
    sub_scores: list[SubScore] = field(default_factory=list)

    # Branding
    channel_name: str = ""

    # Snippets used
    snippets_inserted: list[str] = field(default_factory=list)

    # Meta
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    # Editor state (for restoring session)
    editor_section_order: list[str] = field(default_factory=list)
    editor_section_content: dict[str, str] = field(default_factory=dict)
    editor_section_positions: dict[str, dict] = field(default_factory=dict)
    editor_node_colors: dict[str, str] = field(default_factory=dict)
    editor_template_id: str = ""
    # Sub-node state
    editor_sub_nodes: dict[str, list[dict]] = field(default_factory=dict)  # {section_id: [SubNodeDef dicts]}
    editor_sub_node_content: dict[str, str] = field(default_factory=dict)  # {"section::sub_id": text}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def computed_score(self) -> float:
        """Weighted sum of sub-scores."""
        total = sum(s.value * s.weight for s in self.sub_scores)
        return round(total, 2)

    def final_score_display(self) -> str:
        if self.scoring_mode == ScoringMode.MANUAL:
            return self.manual_score or "N/A"
        return f"{self.computed_score():.1f}/10"

    def touch(self) -> None:
        self.updated_at = datetime.now().isoformat()

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        d = {
            "id": self.id,
            "domain": self.domain.value,
            "title": self.title,
            "cover_image_path": self.cover_image_path,
            "release_date": self.release_date,
            "domain_fields": self.domain_fields,
            "body_text": self.body_text,
            "pros": self.pros,
            "cons": self.cons,
            "scoring_mode": self.scoring_mode.value,
            "manual_score": self.manual_score,
            "sub_scores": [s.to_dict() for s in self.sub_scores],
            "channel_name": self.channel_name,
            "snippets_inserted": self.snippets_inserted,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            # Editor state
            "editor_section_order": self.editor_section_order,
            "editor_section_content": self.editor_section_content,
            "editor_section_positions": self.editor_section_positions,
            "editor_node_colors": self.editor_node_colors,
            "editor_template_id": self.editor_template_id,
            "editor_sub_nodes": self.editor_sub_nodes,
            "editor_sub_node_content": self.editor_sub_node_content,
        }
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Review:
        r = cls()
        r.id = d.get("id", r.id)
        r.domain = ReviewDomain(d.get("domain", "Video Game"))
        r.title = d.get("title", "")
        r.cover_image_path = d.get("cover_image_path", "")
        r.release_date = d.get("release_date", "")
        r.domain_fields = d.get("domain_fields", {})
        r.body_text = d.get("body_text", "")
        r.pros = d.get("pros", [])
        r.cons = d.get("cons", [])
        r.scoring_mode = ScoringMode(d.get("scoring_mode", "Manual"))
        r.manual_score = d.get("manual_score", "")
        r.sub_scores = [SubScore.from_dict(s) for s in d.get("sub_scores", [])]
        r.channel_name = d.get("channel_name", "")
        r.snippets_inserted = d.get("snippets_inserted", [])
        r.created_at = d.get("created_at", r.created_at)
        r.updated_at = d.get("updated_at", r.updated_at)
        # Editor state
        r.editor_section_order = d.get("editor_section_order", [])
        r.editor_section_content = d.get("editor_section_content", {})
        r.editor_section_positions = d.get("editor_section_positions", {})
        r.editor_node_colors = d.get("editor_node_colors", {})
        r.editor_template_id = d.get("editor_template_id", "")
        r.editor_sub_nodes = d.get("editor_sub_nodes", {})
        r.editor_sub_node_content = d.get("editor_sub_node_content", {})
        return r


# ---------------------------------------------------------------------------
# Snippet library (built-in defaults)
# ---------------------------------------------------------------------------

DEFAULT_SNIPPETS: list[dict[str, str]] = [
    {"name": "Disclosure – Review Code", "text": "*Review code provided by the publisher.*"},
    {"name": "Disclosure – Purchased", "text": "*This product was purchased with my own funds.*"},
    {"name": "Spoiler Warning", "text": "**⚠ SPOILER WARNING — The following section contains major spoilers.**"},
    {"name": "Rating Explanation", "text": "Scores are based on a weighted average across multiple categories."},
    {"name": "Recommendation", "text": "**Verdict:** I would recommend this to fans of the genre."},
]


# ---------------------------------------------------------------------------
# Persistence helpers
# ---------------------------------------------------------------------------

REVIEWS_DIR = Path(__file__).parent / "reviews"
REVIEWS_DIR.mkdir(exist_ok=True)


def save_review(review: Review) -> Path:
    review.touch()
    # Use product title for filename (sanitized)
    import re
    safe_title = re.sub(r'[<>:"/\\|?*]', '', review.title or "untitled")
    safe_title = safe_title.strip()[:60] or "untitled"
    path = REVIEWS_DIR / f"{safe_title}.json"
    path.write_text(json.dumps(review.to_dict(), indent=2), encoding="utf-8")
    return path


def load_review(path: Path) -> Review:
    data = json.loads(path.read_text(encoding="utf-8"))
    return Review.from_dict(data)


def list_saved_reviews() -> list[Path]:
    return sorted(REVIEWS_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)


def new_review(domain: ReviewDomain) -> Review:
    """Factory: pre-populate domain fields and sub-scores."""
    r = Review(domain=domain)
    r.domain_fields = {f: "" for f in DOMAIN_FIELDS[domain]}
    r.sub_scores = [SubScore(s.name, s.value, s.weight) for s in DEFAULT_SUB_SCORES[domain]]
    return r
