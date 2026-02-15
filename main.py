"""ReviewCraft - Minimal multi-step review editor with node-based canvas.

Flow: Domain → Product → Template → Canvas Editor
"""

from __future__ import annotations

import asyncio
import base64
import json
import uuid
from pathlib import Path
from dataclasses import dataclass

from nicegui import ui, events, app

from models import (
    Review, ReviewDomain, ScoringMode, SubScore,
    DOMAIN_FIELDS, DEFAULT_SUB_SCORES,
    new_review, save_review, load_review, list_saved_reviews,
)
from api_services import get_provider, SearchResult, TmdbProvider
from export_engine import (
    export_markdown, export_html, export_plain_text, generate_social_card, export_pdf,
)

UPLOADS = Path(__file__).parent / "uploads"
UPLOADS.mkdir(exist_ok=True)
GALLERY_DIR = UPLOADS / "gallery"
GALLERY_DIR.mkdir(exist_ok=True)

# Serve uploaded files so images are accessible in the browser
app.add_media_files("/uploads", UPLOADS)

CONFIG_FILE = Path(__file__).parent / "config.json"

# ─── Colors ──────────────────────────────────────────────────────────
BG = "#09090b"
SURFACE = "#18181b"
SURFACE2 = "#1f1f23"
BORDER = "#27272a"
MUTED = "#71717a"
TEXT = "#fafafa"
ACCENT = "#8b5cf6"
GREEN = "#22c55e"
RED = "#ef4444"

DOMAIN_ICONS = {
    ReviewDomain.VIDEO_GAME: "sports_esports",
    ReviewDomain.MOVIE: "movie",
    ReviewDomain.BOOK: "menu_book",
    ReviewDomain.TECH_HARDWARE: "memory",
    ReviewDomain.OTHER: "category",
}

# ─── Theme System ────────────────────────────────────────────────────
@dataclass
class AppTheme:
    id: str
    name: str
    bg: str
    surface: str
    surface2: str
    border: str
    muted: str
    text: str
    accent: str
    green: str
    red: str

THEMES = [
    AppTheme("midnight", "Midnight Purple", "#09090b", "#18181b", "#1f1f23", "#27272a", "#71717a", "#fafafa", "#8b5cf6", "#22c55e", "#ef4444"),
    AppTheme("ocean", "Ocean Blue", "#0a0f1a", "#111827", "#1e293b", "#334155", "#64748b", "#f1f5f9", "#3b82f6", "#10b981", "#f43f5e"),
    AppTheme("forest", "Forest Green", "#0a0f0a", "#14231a", "#1a2e1f", "#2d4535", "#6b8e6b", "#f0fdf0", "#22c55e", "#4ade80", "#fb7185"),
    AppTheme("sunset", "Sunset Orange", "#0f0a09", "#1c1412", "#27201c", "#44372f", "#a38b7a", "#fef3e6", "#f97316", "#84cc16", "#f43f5e"),
    AppTheme("rose", "Rose Pink", "#0f0a0c", "#1c1418", "#2a1e24", "#3d2d35", "#9f7a8a", "#fdf2f8", "#ec4899", "#34d399", "#f43f5e"),
    AppTheme("slate", "Classic Slate", "#0c0d0e", "#1a1b1e", "#25272c", "#3a3d45", "#9ca3af", "#f4f4f5", "#6366f1", "#22c55e", "#ef4444"),
]

# Node color presets for customization
NODE_COLORS = [
    {"id": "default", "name": "Default", "bg": "rgba(39,39,42,0.9)", "border": "rgba(63,63,70,0.6)", "accent": "#8b5cf6"},
    {"id": "purple", "name": "Purple", "bg": "rgba(88,28,135,0.3)", "border": "rgba(139,92,246,0.4)", "accent": "#a78bfa"},
    {"id": "blue", "name": "Blue", "bg": "rgba(30,58,138,0.3)", "border": "rgba(59,130,246,0.4)", "accent": "#60a5fa"},
    {"id": "green", "name": "Green", "bg": "rgba(20,83,45,0.3)", "border": "rgba(34,197,94,0.4)", "accent": "#4ade80"},
    {"id": "orange", "name": "Orange", "bg": "rgba(124,45,18,0.3)", "border": "rgba(249,115,22,0.4)", "accent": "#fb923c"},
    {"id": "pink", "name": "Pink", "bg": "rgba(131,24,67,0.3)", "border": "rgba(236,72,153,0.4)", "accent": "#f472b6"},
    {"id": "cyan", "name": "Cyan", "bg": "rgba(22,78,99,0.3)", "border": "rgba(6,182,212,0.4)", "accent": "#22d3ee"},
    {"id": "red", "name": "Red", "bg": "rgba(127,29,29,0.3)", "border": "rgba(239,68,68,0.4)", "accent": "#f87171"},
]

# ─── Review Templates ────────────────────────────────────────────────
@dataclass
class ReviewTemplate:
    id: str
    name: str
    description: str
    icon: str
    sections: list[str]

TEMPLATES = [
    ReviewTemplate("standard", "Standard Review", "Intro, body, pros/cons, verdict", "article",
                   ["intro", "body", "pros_cons", "verdict"]),
    ReviewTemplate("quick", "Quick Take", "Short and concise", "bolt",
                   ["summary", "pros_cons", "verdict"]),
    ReviewTemplate("deep_dive", "Deep Dive", "Comprehensive analysis", "psychology",
                   ["intro", "story", "gameplay", "visuals", "audio", "pros_cons", "verdict"]),
    ReviewTemplate("comparison", "Comparison", "Compare with similar products", "compare",
                   ["intro", "comparison", "pros_cons", "verdict"]),
    ReviewTemplate("freeform", "Freeform Canvas", "Blank canvas", "brush",
                   ["canvas"]),
    ReviewTemplate("classic", "Classic Mode", "Traditional word processor style", "edit_document",
                   ["classic_editor"]),
]

SECTION_LABELS = {
    # ── Universal sections (all domains) ──
    "intro": "Introduction",
    "body": "Review Body",
    "summary": "Quick Summary",
    "comparison": "Comparison",
    "pros_cons": "Pros & Cons",
    "verdict": "Final Verdict",
    "value": "Value for Money",
    "canvas": "Your Review",
    "custom": "Custom Section",
    "classic_editor": "Classic Editor",
    # ── Video Game sections ──
    "gameplay": "Gameplay / Experience",
    "story": "Story & Narrative",
    "visuals": "Graphics & Visuals",
    "audio": "Sound & Music",
    "performance": "Performance",
    "multiplayer": "Multiplayer",
    "replayability": "Replayability",
    "characters": "Characters",
    "world_building": "World Building",
    "controls": "Controls & UI",
    "dlc": "DLC & Updates",
    "difficulty": "Difficulty & Balance",
    # ── Movie sections ──
    "acting": "Acting & Cast",
    "direction": "Direction",
    "cinematography": "Cinematography",
    "screenplay": "Screenplay & Writing",
    "soundtrack": "Soundtrack & Score",
    "vfx": "Visual Effects",
    "pacing": "Pacing & Editing",
    "themes": "Themes & Message",
    # ── Book sections ──
    "writing_style": "Writing Style",
    "plot": "Plot & Structure",
    "book_characters": "Characters & Development",
    "world_building_book": "World Building",
    "readability": "Readability & Flow",
    "emotional_impact": "Emotional Impact",
    # ── Tech Hardware sections ──
    "design": "Design & Build Quality",
    "specs": "Specifications",
    "benchmarks": "Benchmarks & Tests",
    "display": "Display Quality",
    "battery": "Battery Life",
    "connectivity": "Connectivity & Ports",
    "software": "Software & Ecosystem",
    "thermals": "Thermals & Noise",
    "durability": "Durability",
    "portability": "Portability",
    "compatibility": "Compatibility",
    "unboxing": "Unboxing & Packaging",
    "user_experience": "User Experience",
    "camera": "Camera",
    "upgradability": "Upgradability",
    # ── Shared / cross-domain ──
    "accessibility": "Accessibility",
    "technical": "Technical Analysis",
    "ecosystem": "Ecosystem & Integration",
    "longevity": "Longevity & Updates",
    # ── Special ──
    "image_gallery": "Image Gallery",
}

SECTION_ICONS = {
    # Universal
    "intro": "flag", "body": "article", "summary": "summarize",
    "comparison": "compare", "pros_cons": "thumbs_up_down",
    "verdict": "gavel", "canvas": "brush", "value": "attach_money",
    "custom": "edit_note", "classic_editor": "edit_document",
    # Video Game
    "gameplay": "sports_esports", "story": "auto_stories", "visuals": "palette",
    "audio": "music_note", "performance": "speed", "multiplayer": "groups",
    "replayability": "replay", "characters": "person", "world_building": "public",
    "controls": "gamepad", "dlc": "extension", "difficulty": "fitness_center",
    # Movie
    "acting": "theater_comedy", "direction": "video_camera_front",
    "cinematography": "camera", "screenplay": "description",
    "soundtrack": "library_music", "vfx": "auto_fix_high",
    "pacing": "timer", "themes": "lightbulb",
    # Book
    "writing_style": "edit_note", "plot": "timeline",
    "book_characters": "person_search", "world_building_book": "castle",
    "readability": "chrome_reader_mode", "emotional_impact": "favorite",
    # Tech Hardware
    "design": "design_services", "specs": "list_alt",
    "benchmarks": "bar_chart", "display": "monitor",
    "battery": "battery_charging_full", "connectivity": "cable",
    "software": "terminal", "thermals": "thermostat",
    "durability": "shield", "portability": "luggage",
    "compatibility": "devices", "unboxing": "inventory_2",
    "user_experience": "touch_app", "camera": "photo_camera",
    "upgradability": "construction",
    # Shared
    "accessibility": "accessibility", "technical": "build",
    "ecosystem": "hub", "longevity": "update",
    # Special
    "image_gallery": "collections",
}

# ── Section → Domain Category Mapping ─────────────────────────────
# Each section lists which domains it's relevant to.
# "all" means universal (available in every domain).
SECTION_CATEGORIES: dict[str, list[str]] = {
    # Universal
    "intro": ["all"],
    "body": ["all"],
    "summary": ["all"],
    "comparison": ["all"],
    "pros_cons": ["all"],
    "verdict": ["all"],
    "value": ["all"],
    "canvas": ["all"],
    "custom": ["all"],
    "classic_editor": ["all"],
    # Video Game
    "gameplay": ["Video Game"],
    "story": ["Video Game", "Movie", "Book"],
    "visuals": ["Video Game", "Movie"],
    "audio": ["Video Game", "Movie"],
    "performance": ["Video Game", "Tech Hardware"],
    "multiplayer": ["Video Game"],
    "replayability": ["Video Game"],
    "characters": ["Video Game", "Movie"],
    "world_building": ["Video Game"],
    "controls": ["Video Game"],
    "dlc": ["Video Game"],
    "difficulty": ["Video Game"],
    # Movie
    "acting": ["Movie"],
    "direction": ["Movie"],
    "cinematography": ["Movie"],
    "screenplay": ["Movie", "Book"],
    "soundtrack": ["Movie", "Video Game"],
    "vfx": ["Movie"],
    "pacing": ["Movie", "Book"],
    "themes": ["Movie", "Book"],
    # Book
    "writing_style": ["Book"],
    "plot": ["Book", "Movie", "Video Game"],
    "book_characters": ["Book"],
    "world_building_book": ["Book"],
    "readability": ["Book"],
    "emotional_impact": ["Book", "Movie"],
    # Tech Hardware
    "design": ["Tech Hardware"],
    "specs": ["Tech Hardware"],
    "benchmarks": ["Tech Hardware"],
    "display": ["Tech Hardware"],
    "battery": ["Tech Hardware"],
    "connectivity": ["Tech Hardware"],
    "software": ["Tech Hardware"],
    "thermals": ["Tech Hardware"],
    "durability": ["Tech Hardware"],
    "portability": ["Tech Hardware"],
    "compatibility": ["Tech Hardware"],
    "unboxing": ["Tech Hardware", "Other"],
    "user_experience": ["Tech Hardware"],
    "camera": ["Tech Hardware"],
    "upgradability": ["Tech Hardware"],
    # Shared
    "accessibility": ["Video Game", "Tech Hardware", "Book"],
    "technical": ["Video Game", "Tech Hardware"],
    "ecosystem": ["Tech Hardware"],
    "longevity": ["Tech Hardware", "Video Game"],
    # Special
    "image_gallery": ["all"],
}

# Category display info
CATEGORY_INFO = {
    "all":           {"label": "Universal",      "icon": "apps",            "color": "#8b5cf6"},
    "Video Game":    {"label": "Video Game",     "icon": "sports_esports",  "color": "#3b82f6"},
    "Movie":         {"label": "Movie",          "icon": "movie",           "color": "#f97316"},
    "Book":          {"label": "Book",           "icon": "menu_book",       "color": "#22c55e"},
    "Tech Hardware": {"label": "Tech Hardware",  "icon": "memory",          "color": "#06b6d4"},
    "Other":         {"label": "Other",          "icon": "category",        "color": "#a855f7"},
}


def get_section_category_color(section_id: str) -> str:
    """Get the primary category color for a section."""
    cats = SECTION_CATEGORIES.get(section_id, ["all"])
    primary = cats[0]
    return CATEGORY_INFO.get(primary, CATEGORY_INFO["all"])["color"]


def get_sections_for_domain(domain_value: str) -> dict[str, list[str]]:
    """Get sections grouped by relevance for a specific domain.
    Returns dict with keys: 'recommended', 'shared', 'other'"""
    recommended = []  # sections where this domain is the primary (first) category
    shared = []       # sections available for this domain but not primary
    universal = []    # sections available for all domains
    other = []        # sections for other domains

    for sid, cats in SECTION_CATEGORIES.items():
        if sid in ("canvas", "classic_editor"):  # skip internal
            continue
        if "all" in cats:
            universal.append(sid)
        elif domain_value in cats:
            if cats[0] == domain_value:
                recommended.append(sid)
            else:
                shared.append(sid)
        else:
            other.append(sid)
    return {
        "recommended": recommended,
        "universal": universal,
        "shared": shared,
        "other": other,
    }


# All available sections for template creation
AVAILABLE_SECTIONS = list(SECTION_LABELS.keys())


# ─── Sub-Node System ─────────────────────────────────────────────────
@dataclass
class SubNodeDef:
    """A sub-node definition inside a parent section node."""
    id: str
    label: str
    icon: str = "notes"
    is_builtin: bool = True

    def to_dict(self) -> dict:
        return {"id": self.id, "label": self.label, "icon": self.icon, "is_builtin": self.is_builtin}

    @classmethod
    def from_dict(cls, d: dict) -> SubNodeDef:
        return cls(id=d["id"], label=d["label"], icon=d.get("icon", "notes"), is_builtin=d.get("is_builtin", True))


# Built-in sub-nodes per section type
BUILTIN_SUB_NODES: dict[str, list[SubNodeDef]] = {
    # ── Video Game ──
    "gameplay": [
        SubNodeDef("gp_mechanics", "Core Mechanics", "extension"),
        SubNodeDef("gp_controls_feel", "Controls Feel", "gamepad"),
        SubNodeDef("gp_difficulty", "Difficulty Curve", "trending_up"),
        SubNodeDef("gp_progression", "Progression System", "military_tech"),
    ],
    "story": [
        SubNodeDef("st_plot", "Plot Overview", "timeline"),
        SubNodeDef("st_writing", "Writing Quality", "edit"),
        SubNodeDef("st_twists", "Twists & Surprises", "bolt"),
        SubNodeDef("st_ending", "Ending", "flag"),
    ],
    "visuals": [
        SubNodeDef("vis_art_style", "Art Style", "brush"),
        SubNodeDef("vis_textures", "Textures & Detail", "texture"),
        SubNodeDef("vis_lighting", "Lighting & Effects", "wb_sunny"),
        SubNodeDef("vis_animation", "Animation Quality", "animation"),
    ],
    "audio": [
        SubNodeDef("aud_ost", "Soundtrack / OST", "library_music"),
        SubNodeDef("aud_sfx", "Sound Effects", "graphic_eq"),
        SubNodeDef("aud_voice", "Voice Acting", "record_voice_over"),
    ],
    "performance": [
        SubNodeDef("perf_framerate", "Frame Rate", "speed"),
        SubNodeDef("perf_loading", "Load Times", "hourglass_empty"),
        SubNodeDef("perf_bugs", "Bugs & Stability", "bug_report"),
    ],
    "multiplayer": [
        SubNodeDef("mp_modes", "Game Modes", "sports_esports"),
        SubNodeDef("mp_matchmaking", "Matchmaking", "people"),
        SubNodeDef("mp_community", "Community & Social", "forum"),
    ],
    "characters": [
        SubNodeDef("ch_protagonist", "Protagonist", "person"),
        SubNodeDef("ch_supporting", "Supporting Cast", "groups"),
        SubNodeDef("ch_villain", "Antagonist(s)", "person_off"),
        SubNodeDef("ch_development", "Character Growth", "trending_up"),
    ],
    "world_building": [
        SubNodeDef("wb_lore", "Lore & History", "history_edu"),
        SubNodeDef("wb_environment", "Environments", "landscape"),
        SubNodeDef("wb_atmosphere", "Atmosphere", "cloud"),
    ],
    "controls": [
        SubNodeDef("ctrl_layout", "Button Layout", "keyboard"),
        SubNodeDef("ctrl_response", "Responsiveness", "touch_app"),
        SubNodeDef("ctrl_ui_design", "UI/HUD Design", "dashboard"),
    ],
    # ── Movie ──
    "acting": [
        SubNodeDef("act_lead", "Lead Performances", "star"),
        SubNodeDef("act_supporting", "Supporting Cast", "groups"),
        SubNodeDef("act_chemistry", "Chemistry & Dynamics", "favorite"),
    ],
    "direction": [
        SubNodeDef("dir_vision", "Director's Vision", "visibility"),
        SubNodeDef("dir_pacing", "Scene Pacing", "timer"),
        SubNodeDef("dir_style", "Visual Style", "auto_fix_high"),
    ],
    "cinematography": [
        SubNodeDef("cin_shots", "Shot Composition", "crop"),
        SubNodeDef("cin_color", "Color Grading", "palette"),
        SubNodeDef("cin_movement", "Camera Movement", "videocam"),
    ],
    "screenplay": [
        SubNodeDef("scr_dialogue", "Dialogue", "chat"),
        SubNodeDef("scr_structure", "Story Structure", "account_tree"),
        SubNodeDef("scr_humor", "Humor & Tone", "sentiment_satisfied"),
    ],
    "soundtrack": [
        SubNodeDef("snd_score", "Original Score", "music_note"),
        SubNodeDef("snd_licensed", "Licensed Tracks", "queue_music"),
        SubNodeDef("snd_sound_design", "Sound Design", "graphic_eq"),
    ],
    "pacing": [
        SubNodeDef("pace_runtime", "Runtime Analysis", "schedule"),
        SubNodeDef("pace_flow", "Scene Flow", "swap_vert"),
    ],
    # ── Book ──
    "writing_style": [
        SubNodeDef("ws_prose", "Prose Quality", "text_fields"),
        SubNodeDef("ws_voice", "Narrative Voice", "record_voice_over"),
        SubNodeDef("ws_language", "Language & Vocabulary", "translate"),
    ],
    "plot": [
        SubNodeDef("pl_structure", "Structure", "account_tree"),
        SubNodeDef("pl_twists", "Plot Twists", "bolt"),
        SubNodeDef("pl_resolution", "Resolution", "done_all"),
    ],
    "book_characters": [
        SubNodeDef("bc_protagonist", "Main Character", "person"),
        SubNodeDef("bc_supporting", "Supporting Cast", "groups"),
        SubNodeDef("bc_arcs", "Character Arcs", "trending_up"),
    ],
    "readability": [
        SubNodeDef("rd_flow", "Reading Flow", "autorenew"),
        SubNodeDef("rd_chapter", "Chapter Structure", "format_list_numbered"),
    ],
    # ── Tech Hardware ──
    "design": [
        SubNodeDef("des_materials", "Materials & Finish", "layers"),
        SubNodeDef("des_ergonomics", "Ergonomics", "pan_tool"),
        SubNodeDef("des_aesthetics", "Visual Appeal", "palette"),
        SubNodeDef("des_weight", "Weight & Size", "straighten"),
    ],
    "specs": [
        SubNodeDef("sp_processor", "Processor / Chipset", "memory"),
        SubNodeDef("sp_memory", "RAM / Storage", "storage"),
        SubNodeDef("sp_io", "I/O & Expansion", "usb"),
    ],
    "benchmarks": [
        SubNodeDef("bm_synthetic", "Synthetic Tests", "science"),
        SubNodeDef("bm_realworld", "Real-World Tests", "work"),
        SubNodeDef("bm_comparison", "vs Competitors", "compare"),
    ],
    "display": [
        SubNodeDef("dsp_resolution", "Resolution & PPI", "hd"),
        SubNodeDef("dsp_color", "Color Accuracy", "palette"),
        SubNodeDef("dsp_brightness", "Brightness & HDR", "wb_sunny"),
        SubNodeDef("dsp_refresh", "Refresh Rate", "speed"),
    ],
    "battery": [
        SubNodeDef("bat_life", "Battery Life Tests", "battery_full"),
        SubNodeDef("bat_charging", "Charging Speed", "electric_bolt"),
        SubNodeDef("bat_endurance", "Real-World Usage", "schedule"),
    ],
    "connectivity": [
        SubNodeDef("con_ports", "Ports & Slots", "usb"),
        SubNodeDef("con_wireless", "WiFi & Bluetooth", "wifi"),
        SubNodeDef("con_cellular", "Cellular / 5G", "cell_tower"),
    ],
    "software": [
        SubNodeDef("sw_os", "OS / Firmware", "computer"),
        SubNodeDef("sw_apps", "Bundled Apps", "apps"),
        SubNodeDef("sw_updates", "Update Policy", "system_update"),
    ],
    "thermals": [
        SubNodeDef("th_temps", "Temperature Tests", "thermostat"),
        SubNodeDef("th_noise", "Fan Noise", "volume_up"),
        SubNodeDef("th_throttling", "Throttling", "trending_down"),
    ],
    "camera": [
        SubNodeDef("cam_photo", "Photo Quality", "photo"),
        SubNodeDef("cam_video", "Video Quality", "videocam"),
        SubNodeDef("cam_lowlight", "Low Light", "dark_mode"),
    ],
    # ── Universal ──
    "intro": [
        SubNodeDef("in_hook", "Opening Hook", "bolt"),
        SubNodeDef("in_context", "Context & Background", "info"),
    ],
    "comparison": [
        SubNodeDef("cmp_competitor1", "Competitor A", "looks_one"),
        SubNodeDef("cmp_competitor2", "Competitor B", "looks_two"),
        SubNodeDef("cmp_winner", "Winner", "emoji_events"),
    ],
    "verdict": [
        SubNodeDef("vrd_summary", "Summary Points", "checklist"),
        SubNodeDef("vrd_who_for", "Who Is It For?", "people"),
        SubNodeDef("vrd_final_word", "Final Word", "gavel"),
    ],
    "value": [
        SubNodeDef("val_price", "Price Point", "sell"),
        SubNodeDef("val_alternatives", "Alternatives", "compare_arrows"),
        SubNodeDef("val_worth", "Worth It?", "thumb_up"),
    ],
}


def get_default_sub_nodes(section_id: str) -> list[SubNodeDef]:
    """Return fresh copies of built-in sub-nodes for a section."""
    builtins = BUILTIN_SUB_NODES.get(section_id, [])
    return [SubNodeDef(s.id, s.label, s.icon, True) for s in builtins]


def get_all_builtin_sub_node_ids(section_id: str) -> set[str]:
    return {s.id for s in BUILTIN_SUB_NODES.get(section_id, [])}


# ─── Custom Templates Storage ──────────────────────────────────────
CUSTOM_TEMPLATES_FILE = Path(__file__).parent / "custom_templates.json"

def load_custom_templates() -> list[ReviewTemplate]:
    """Load user-created templates from JSON."""
    if CUSTOM_TEMPLATES_FILE.exists():
        try:
            data = json.loads(CUSTOM_TEMPLATES_FILE.read_text(encoding="utf-8"))
            return [
                ReviewTemplate(
                    id=t["id"],
                    name=t["name"],
                    description=t.get("description", ""),
                    icon=t.get("icon", "description"),
                    sections=t["sections"]
                )
                for t in data
            ]
        except Exception:
            pass  # corrupt templates file
    return []

def save_custom_templates(templates: list[ReviewTemplate]):
    """Save custom templates to JSON."""
    data = [
        {
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "icon": t.icon,
            "sections": t.sections
        }
        for t in templates
    ]
    CUSTOM_TEMPLATES_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

def get_all_templates() -> list[ReviewTemplate]:
    """Get built-in + custom templates."""
    return TEMPLATES + load_custom_templates()

def delete_custom_template(template_id: str):
    """Delete a custom template by ID."""
    templates = load_custom_templates()
    templates = [t for t in templates if t.id != template_id]
    save_custom_templates(templates)


# ─── Custom Scoring Systems ─────────────────────────────────────────
@dataclass
class ScoringCategory:
    name: str
    weight: float = 0.25  # 0.0 - 1.0

@dataclass
class ScoringSystem:
    id: str
    name: str
    categories: list[ScoringCategory]
    description: str = ""

SCORING_SYSTEMS_FILE = Path(__file__).parent / "scoring_systems.json"

# Built-in scoring systems (read-only)
BUILTIN_SCORING_SYSTEMS: list[ScoringSystem] = [
    ScoringSystem(
        id="default_game",
        name="Standard Game Score",
        description="Default 5-category game scoring",
        categories=[
            ScoringCategory("Gameplay", 0.30),
            ScoringCategory("Visuals", 0.20),
            ScoringCategory("Story", 0.20),
            ScoringCategory("Audio", 0.15),
            ScoringCategory("Value", 0.15),
        ]
    ),
    ScoringSystem(
        id="default_movie",
        name="Standard Movie Score",
        description="Default 5-category movie scoring",
        categories=[
            ScoringCategory("Acting", 0.25),
            ScoringCategory("Direction", 0.25),
            ScoringCategory("Cinematography", 0.20),
            ScoringCategory("Script", 0.15),
            ScoringCategory("Soundtrack", 0.15),
        ]
    ),
    ScoringSystem(
        id="simple_3",
        name="Simple 3-Point",
        description="Quality, Entertainment, Value",
        categories=[
            ScoringCategory("Quality", 0.40),
            ScoringCategory("Entertainment", 0.35),
            ScoringCategory("Value", 0.25),
        ]
    ),
    ScoringSystem(
        id="detailed_10",
        name="Detailed 10-Point",
        description="Comprehensive review scoring",
        categories=[
            ScoringCategory("Gameplay/Core", 0.15),
            ScoringCategory("Graphics", 0.10),
            ScoringCategory("Sound", 0.10),
            ScoringCategory("Story/Narrative", 0.10),
            ScoringCategory("Innovation", 0.10),
            ScoringCategory("Replayability", 0.10),
            ScoringCategory("Value", 0.10),
            ScoringCategory("Controls", 0.10),
            ScoringCategory("Performance", 0.10),
            ScoringCategory("Fun Factor", 0.05),
        ]
    ),
]

def load_custom_scoring_systems() -> list[ScoringSystem]:
    """Load user-created scoring systems from JSON."""
    if SCORING_SYSTEMS_FILE.exists():
        try:
            data = json.loads(SCORING_SYSTEMS_FILE.read_text(encoding="utf-8"))
            return [
                ScoringSystem(
                    id=s["id"],
                    name=s["name"],
                    description=s.get("description", ""),
                    categories=[ScoringCategory(c["name"], c["weight"]) for c in s["categories"]]
                )
                for s in data
            ]
        except Exception:
            pass  # corrupt scoring file
    return []

def save_custom_scoring_systems(systems: list[ScoringSystem]):
    """Save custom scoring systems to JSON."""
    data = [
        {
            "id": s.id,
            "name": s.name,
            "description": s.description,
            "categories": [{"name": c.name, "weight": c.weight} for c in s.categories]
        }
        for s in systems
    ]
    SCORING_SYSTEMS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

def get_all_scoring_systems() -> list[ScoringSystem]:
    """Get built-in + custom scoring systems."""
    return BUILTIN_SCORING_SYSTEMS + load_custom_scoring_systems()

def delete_custom_scoring_system(system_id: str):
    """Delete a custom scoring system by ID."""
    systems = load_custom_scoring_systems()
    systems = [s for s in systems if s.id != system_id]
    save_custom_scoring_systems(systems)

def apply_scoring_system(review: Review, system: ScoringSystem):
    """Apply a scoring system to a review, replacing its sub_scores."""
    review.sub_scores = [
        SubScore(cat.name, 5.0, cat.weight) for cat in system.categories
    ]


# ─── Snippet System ──────────────────────────────────────────────────
SNIPPETS_FILE = Path(__file__).parent / "custom_snippets.json"

@dataclass
class Snippet:
    id: str
    name: str
    text: str
    category: str = "General"  # Category for organizing snippets
    
    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "text": self.text, "category": self.category}
    
    @classmethod
    def from_dict(cls, d: dict) -> "Snippet":
        return cls(id=d["id"], name=d["name"], text=d["text"], category=d.get("category", "General"))

# Built-in snippets (converted to Snippet objects)
BUILTIN_SNIPPETS = [
    Snippet("builtin_disclosure_code", "Disclosure – Review Code", "*Review code provided by the publisher.*", "Disclosures"),
    Snippet("builtin_disclosure_purchased", "Disclosure – Purchased", "*This product was purchased with my own funds.*", "Disclosures"),
    Snippet("builtin_spoiler", "Spoiler Warning", "**⚠ SPOILER WARNING — The following section contains major spoilers.**", "Warnings"),
    Snippet("builtin_rating_explain", "Rating Explanation", "Scores are based on a weighted average across multiple categories.", "Score"),
    Snippet("builtin_recommendation", "Recommendation", "**Verdict:** I would recommend this to fans of the genre.", "Verdict"),
    Snippet("builtin_tl_dr", "TL;DR", "**TL;DR:** ", "Summary"),
    Snippet("builtin_update_note", "Update Note", "*[Update: This review has been updated to reflect changes in version X.X]*", "Notes"),
    Snippet("builtin_performance", "Performance Note", "Testing was done on [Platform/Specs]. Performance may vary.", "Technical"),
]

def load_custom_snippets() -> list[Snippet]:
    """Load custom snippets from JSON file."""
    if SNIPPETS_FILE.exists():
        try:
            data = json.loads(SNIPPETS_FILE.read_text(encoding="utf-8"))
            return [Snippet.from_dict(s) for s in data]
        except Exception:
            pass  # corrupt snippets file
    return []

def save_custom_snippets(snippets: list[Snippet]):
    """Save custom snippets to JSON."""
    data = [s.to_dict() for s in snippets]
    SNIPPETS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

def get_all_snippets() -> list[Snippet]:
    """Get built-in + custom snippets."""
    return BUILTIN_SNIPPETS + load_custom_snippets()

def add_custom_snippet(name: str, text: str, category: str = "Custom") -> Snippet:
    """Add a new custom snippet."""
    snippets = load_custom_snippets()
    new_snippet = Snippet(id=str(uuid.uuid4()), name=name, text=text, category=category)
    snippets.append(new_snippet)
    save_custom_snippets(snippets)
    return new_snippet

def delete_custom_snippet(snippet_id: str):
    """Delete a custom snippet by ID."""
    snippets = load_custom_snippets()
    snippets = [s for s in snippets if s.id != snippet_id]
    save_custom_snippets(snippets)

def update_custom_snippet(snippet_id: str, name: str, text: str, category: str):
    """Update an existing custom snippet."""
    snippets = load_custom_snippets()
    for s in snippets:
        if s.id == snippet_id:
            s.name = name
            s.text = text
            s.category = category
            break
    save_custom_snippets(snippets)


# ─── CSS ─────────────────────────────────────────────────────────────
def generate_css(theme: AppTheme = None) -> str:
    """Generate CSS with theme colors."""
    if theme is None:
        theme = THEMES[0]
    return f"""
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root {{
    color-scheme: dark;
    --theme-bg: {theme.bg};
    --theme-surface: {theme.surface};
    --theme-surface2: {theme.surface2};
    --theme-border: {theme.border};
    --theme-muted: {theme.muted};
    --theme-text: {theme.text};
    --theme-accent: {theme.accent};
    --theme-green: {theme.green};
    --theme-red: {theme.red};
}}
body {{ font-family: 'Inter', system-ui, sans-serif; background: var(--theme-bg); color: var(--theme-text); margin: 0; scroll-behavior: smooth; }}
.nicegui-content {{ padding: 0 !important; }}

* {{ box-sizing: border-box; }}

::-webkit-scrollbar {{ width: 6px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{ background: var(--theme-border); border-radius: 3px; }}
::-webkit-scrollbar-thumb:hover {{ background: var(--theme-muted); }}

.q-field--dark .q-field__control {{
    background: var(--theme-surface2) !important;
    border: 1px solid var(--theme-border) !important;
    border-radius: 12px !important;
}}
.q-field--dark .q-field__native, .q-field--dark .q-field__input {{ color: var(--theme-text) !important; }}

/* Step cards */
.step-card {{
    background: linear-gradient(145deg, var(--theme-surface) 0%, var(--theme-surface2) 100%);
    border: 1px solid var(--theme-border);
    border-radius: 20px;
    padding: 28px;
    cursor: pointer;
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
    backdrop-filter: blur(10px);
    position: relative;
    overflow: hidden;
}}
.step-card::before {{
    content: '';
    position: absolute;
    inset: 0;
    background: radial-gradient(circle at 50% 0%, rgba(139,92,246,0.08) 0%, transparent 60%);
    opacity: 0;
    transition: opacity 0.3s;
}}
.step-card:hover {{
    border-color: var(--theme-accent);
    transform: translateY(-4px);
    box-shadow: 0 20px 40px -12px rgba(0,0,0,0.4), 0 0 0 1px rgba(139,92,246,0.2);
}}
.step-card:hover::before {{ opacity: 1; }}
.step-card.selected {{
    border-color: var(--theme-accent);
    background: linear-gradient(145deg, rgba(139,92,246,0.15) 0%, var(--theme-surface) 100%);
    box-shadow: 0 0 0 1px var(--theme-accent), 0 8px 32px -8px rgba(139,92,246,0.3);
}}

/* Section nodes - modern glass card style */
.section-node {{
    background: linear-gradient(160deg, rgba(39,39,42,0.9) 0%, rgba(24,24,27,0.95) 100%);
    border: 1px solid rgba(63,63,70,0.6);
    border-radius: 20px;
    padding: 20px 24px;
    cursor: grab;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    min-height: 140px;
    display: flex;
    flex-direction: column;
    position: relative;
    backdrop-filter: blur(12px);
    box-shadow: 0 4px 24px -4px rgba(0,0,0,0.3);
}}
.section-node::before {{
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 1px;
    background: linear-gradient(90deg, transparent 0%, rgba(255,255,255,0.1) 50%, transparent 100%);
}}
.section-node:hover {{
    border-color: rgba(139,92,246,0.5);
    transform: translateY(-2px);
    box-shadow: 0 12px 40px -8px rgba(0,0,0,0.5), 0 0 0 1px rgba(139,92,246,0.15);
}}
.section-node:active {{ cursor: grabbing; }}
.section-node.dragging {{
    opacity: 0.4;
    transform: scale(0.95) rotate(2deg);
    box-shadow: none;
}}
.section-node.drag-over {{
    border-color: var(--theme-accent) !important;
    background: linear-gradient(160deg, rgba(139,92,246,0.2) 0%, rgba(24,24,27,0.95) 100%) !important;
    transform: scale(1.02);
    box-shadow: 0 0 0 2px var(--theme-accent), 0 16px 48px -8px rgba(139,92,246,0.3);
}}

/* Drag handle indicator */
.drag-handle {{
    width: 24px;
    height: 24px;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.06);
    transition: all 0.2s;
}}
.section-node:hover .drag-handle {{
    background: rgba(139,92,246,0.15);
    border-color: rgba(139,92,246,0.3);
}}

/* Section icon badge */
.section-icon-badge {{
    width: 36px;
    height: 36px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, rgba(139,92,246,0.2) 0%, rgba(139,92,246,0.05) 100%);
    border: 1px solid rgba(139,92,246,0.2);
}}

/* Full screen editor modal */
.fullscreen-editor {{
    position: fixed;
    inset: 0;
    background: var(--theme-bg);
    z-index: 1000;
    display: flex;
    flex-direction: column;
}}
.fullscreen-editor textarea {{
    flex: 1;
    font-size: 17px !important;
    line-height: 1.85 !important;
    padding: 40px 48px !important;
    border: none !important;
    background: transparent !important;
    resize: none;
    font-family: 'Georgia', 'Times New Roman', serif;
    letter-spacing: 0.01em;
}}
.fs-toolbar {{
    display: flex;
    align-items: center;
    gap: 2px;
    padding: 6px 16px;
    background: var(--theme-surface);
    border-bottom: 1px solid var(--theme-border);
    flex-shrink: 0;
    overflow-x: auto;
}}
.fs-toolbar .q-btn {{
    min-width: 36px !important;
    min-height: 36px !important;
}}
.fs-toolbar-divider {{
    width: 1px;
    height: 24px;
    background: var(--theme-border);
    margin: 0 6px;
    flex-shrink: 0;
}}
.fs-sidebar {{
    width: 280px;
    flex-shrink: 0;
    background: var(--theme-surface);
    border-left: 1px solid var(--theme-border);
    overflow-y: auto;
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    transition: width 0.2s, padding 0.2s, opacity 0.2s;
}}
.fs-sidebar.collapsed {{
    width: 0;
    padding: 0;
    opacity: 0;
    overflow: hidden;
}}
.fs-sidebar-section {{
    background: rgba(255,255,255,0.02);
    border: 1px solid var(--theme-border);
    border-radius: 12px;
    padding: 12px;
}}
.fs-sidebar-section-title {{
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-weight: 600;
    margin-bottom: 8px;
}}
.fs-prompt-chip {{
    padding: 6px 10px;
    border-radius: 8px;
    font-size: 12px;
    cursor: pointer;
    background: rgba(139,92,246,0.08);
    border: 1px solid rgba(139,92,246,0.15);
    transition: all 0.15s;
    color: var(--theme-muted);
}}
.fs-prompt-chip:hover {{
    background: rgba(139,92,246,0.15);
    border-color: rgba(139,92,246,0.3);
    color: var(--theme-text);
}}
.fs-editor-body {{
    display: flex;
    flex: 1;
    overflow: hidden;
}}
.fs-writing-area {{
    flex: 1;
    display: flex;
    flex-direction: column;
    overflow: auto;
}}
.fs-preview {{
    flex: 1;
    overflow-y: auto;
    padding: 40px 48px;
    border-left: 1px solid var(--theme-border);
    display: none;
    background: var(--theme-bg);
}}
.fs-preview.active {{
    display: block;
}}
.fs-preview .md-body {{
    font-size: 15px;
    line-height: 1.8;
    color: var(--theme-text);
    font-family: 'Georgia', 'Times New Roman', serif;
}}
.fs-preview .md-body h1 {{ font-size: 1.8em; font-weight: 700; margin: 1em 0 0.5em; }}
.fs-preview .md-body h2 {{ font-size: 1.5em; font-weight: 600; margin: 0.8em 0 0.4em; border-bottom: 1px solid var(--theme-border); padding-bottom: 0.3em; }}
.fs-preview .md-body h3 {{ font-size: 1.25em; font-weight: 600; margin: 0.6em 0 0.3em; }}
.fs-preview .md-body strong {{ font-weight: 700; color: #ffffff; }}
.fs-preview .md-body em {{ font-style: italic; color: #d4d4d8; }}
.fs-preview .md-body del {{ text-decoration: line-through; opacity: 0.6; }}
.fs-preview .md-body code {{ background: rgba(139,92,246,0.15); padding: 2px 6px; border-radius: 4px; font-size: 0.9em; font-family: 'Consolas', monospace; }}
.fs-preview .md-body pre {{ background: rgba(0,0,0,0.3); padding: 16px; border-radius: 8px; overflow-x: auto; margin: 1em 0; }}
.fs-preview .md-body pre code {{ background: none; padding: 0; }}
.fs-preview .md-body blockquote {{ border-left: 3px solid var(--theme-accent); padding: 8px 16px; margin: 1em 0; opacity: 0.85; }}
.fs-preview .md-body ul, .fs-preview .md-body ol {{ padding-left: 1.5em; margin: 0.5em 0; }}
.fs-preview .md-body li {{ margin: 0.25em 0; }}
.fs-preview .md-body hr {{ border: none; border-top: 1px solid var(--theme-border); margin: 1.5em 0; }}
.fs-preview .md-body a {{ color: var(--theme-accent); text-decoration: underline; }}
.fs-preview .md-body table {{ border-collapse: collapse; width: 100%; margin: 1em 0; }}
.fs-preview .md-body th, .fs-preview .md-body td {{ border: 1px solid var(--theme-border); padding: 8px 12px; text-align: left; }}
.fs-preview .md-body th {{ font-weight: 600; background: rgba(255,255,255,0.03); }}
.fs-preview .md-body img {{ max-width: 100%; border-radius: 8px; }}
.fs-preview .md-body p {{ margin: 0.5em 0; }}
.fs-preview-label {{
    position: absolute;
    top: 12px;
    right: 16px;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    opacity: 0.4;
}}

/* Node preview text */
.node-preview {{
    color: var(--theme-muted);
    font-size: 13px;
    line-height: 1.6;
    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: 4;
    -webkit-box-orient: vertical;
    margin-top: 10px;
    padding: 12px;
    background: rgba(0,0,0,0.2);
    border-radius: 10px;
    border: 1px solid rgba(255,255,255,0.03);
}}
.node-preview p {{ margin: 0.25em 0; }}
.node-preview img {{ max-width: 100%; max-height: 120px; border-radius: 6px; margin: 4px 0; object-fit: cover; }}
.node-preview h1,.node-preview h2,.node-preview h3 {{ font-size: 1em; font-weight: 600; margin: 0.3em 0; color: var(--theme-text); }}
.node-preview strong {{ color: var(--theme-text); }}
.node-preview em {{ color: var(--theme-muted); }}
.node-preview code {{ background: rgba(139,92,246,0.15); padding: 1px 4px; border-radius: 3px; font-size: 0.9em; }}
.node-preview blockquote {{ border-left: 2px solid var(--theme-accent); padding-left: 8px; opacity: 0.8; }}
.node-preview ul, .node-preview ol {{ padding-left: 1.2em; }}

/* Result row */
.result-row {{
    padding: 12px 16px;
    border-radius: 12px;
    cursor: pointer;
    transition: background 0.15s;
}}
.result-row:hover {{ background: rgba(255,255,255,0.05); }}

/* Sub-node items */
.sub-node-item:hover {{ background: rgba(139,92,246,0.08) !important; border-color: rgba(139,92,246,0.25) !important; }}

/* Image gallery */
.img-gallery-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
    gap: 8px;
    padding: 8px 0;
}}
.img-gallery-item {{
    position: relative;
    border-radius: 10px;
    overflow: hidden;
    border: 2px solid transparent;
    background: rgba(0,0,0,0.3);
    aspect-ratio: 1;
    cursor: pointer;
    transition: all 0.15s ease;
}}
.img-gallery-item:hover {{
    border-color: rgba(139,92,246,0.5);
    transform: scale(1.02);
}}
.img-gallery-item img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
}}
.img-gallery-item .img-overlay {{
    position: absolute;
    inset: 0;
    background: linear-gradient(transparent 50%, rgba(0,0,0,0.7));
    opacity: 0;
    transition: opacity 0.15s;
    display: flex;
    align-items: flex-end;
    padding: 6px;
}}
.img-gallery-item:hover .img-overlay {{
    opacity: 1;
}}
.img-gallery-item .img-caption {{
    font-size: 10px;
    color: #fff;
    line-height: 1.3;
    max-height: 2.6em;
    overflow: hidden;
}}
.img-gallery-item .img-delete {{
    position: absolute;
    top: 4px;
    right: 4px;
    opacity: 0;
    transition: opacity 0.15s;
}}
.img-gallery-item:hover .img-delete {{
    opacity: 1;
}}
.img-gallery-add {{
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    border: 2px dashed rgba(139,92,246,0.3);
    border-radius: 10px;
    aspect-ratio: 1;
    cursor: pointer;
    transition: all 0.15s;
    background: rgba(139,92,246,0.03);
}}
.img-gallery-add:hover {{
    border-color: rgba(139,92,246,0.6);
    background: rgba(139,92,246,0.08);
}}
/* Drop zone indicator */
.drop-zone {{
    min-height: 80px;
    border: 2px dashed rgba(139,92,246,0.3);
    border-radius: 16px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--theme-muted);
    font-size: 13px;
    transition: all 0.2s;
}}
.drop-zone.active {{
    border-color: var(--theme-accent);
    background: rgba(139,92,246,0.1);
}}

/* Free-position canvas */
.canvas-container {{
    position: relative;
    width: 100%;
    min-height: calc(100vh - 120px);
    background: 
        radial-gradient(circle at 50% 50%, rgba(139,92,246,0.03) 0%, transparent 50%),
        linear-gradient(rgba(39,39,42,0.3) 1px, transparent 1px),
        linear-gradient(90deg, rgba(39,39,42,0.3) 1px, transparent 1px);
    background-size: 100% 100%, 40px 40px, 40px 40px;
    border-radius: 16px;
    overflow: visible;
}}

.draggable-node {{
    position: absolute;
    cursor: move;
    user-select: none;
    transition: box-shadow 0.2s, transform 0.1s;
    z-index: 1;
}}
.draggable-node:hover {{
    z-index: 10;
}}
.draggable-node.dragging {{
    z-index: 100;
    box-shadow: 0 20px 60px -10px rgba(0,0,0,0.5), 0 0 0 2px var(--theme-accent);
    transform: scale(1.02);
    cursor: grabbing;
}}

.resize-handle {{
    position: absolute;
    width: 12px;
    height: 12px;
    bottom: 4px;
    right: 4px;
    cursor: se-resize;
    opacity: 0.3;
    transition: opacity 0.2s;
}}
.draggable-node:hover .resize-handle {{
    opacity: 0.7;
}}

/* Preview section ordering */
.preview-section {{
    cursor: move;
    transition: all 0.2s;
}}
.preview-section:hover {{
    transform: translateX(4px);
}}
.preview-section.dragging {{
    opacity: 0.5;
    background: rgba(139,92,246,0.1);
}}
</style>
<script>
(function() {{
    if (window._dragSystemInit) return;
    window._dragSystemInit = true;
    
    let draggedNode = null;
    let offsetX = 0, offsetY = 0;
    let isResizing = false;
    
    // Use event delegation - attach to document once
    document.addEventListener('mousedown', function(e) {{
        // Check if clicking on resize handle
        const resizeHandle = e.target.closest('.resize-handle');
        if (resizeHandle) {{
            const node = resizeHandle.closest('.draggable-node');
            if (node) {{
                e.preventDefault();
                e.stopPropagation();
                isResizing = true;
                draggedNode = node;
                node.classList.add('dragging');
                return;
            }}
        }}
        
        // Check if clicking on drag header
        const header = e.target.closest('.drag-header');
        if (header) {{
            // Ignore if clicking on interactive elements
            if (e.target.closest('button, input, textarea, .q-field, .q-btn')) return;
            
            const node = header.closest('.draggable-node');
            if (node) {{
                e.preventDefault();
                draggedNode = node;
                node.classList.add('dragging');
                const rect = node.getBoundingClientRect();
                offsetX = e.clientX - rect.left;
                offsetY = e.clientY - rect.top;
            }}
        }}
    }});
    
    document.addEventListener('mousemove', function(e) {{
        if (!draggedNode) return;
        
        const container = draggedNode.parentElement;
        if (!container) return;
        const containerRect = container.getBoundingClientRect();
        
        if (isResizing) {{
            const nodeRect = draggedNode.getBoundingClientRect();
            const newW = Math.max(280, e.clientX - nodeRect.left);
            const newH = Math.max(120, e.clientY - nodeRect.top);
            draggedNode.style.width = newW + 'px';
            draggedNode.style.height = newH + 'px';
        }} else {{
            const x = Math.max(0, e.clientX - containerRect.left - offsetX);
            const y = Math.max(0, e.clientY - containerRect.top - offsetY);
            draggedNode.style.left = x + 'px';
            draggedNode.style.top = y + 'px';
        }}
    }});
    
    document.addEventListener('mouseup', function(e) {{
        if (!draggedNode) return;
        
        // Sync position back to Python
        const nodeId = draggedNode.id;
        if (nodeId && nodeId.startsWith('node_')) {{
            const sectionId = nodeId.replace('node_', '');
            const style = draggedNode.style;
            const x = parseInt(style.left) || 0;
            const y = parseInt(style.top) || 0;
            const w = parseInt(style.width) || 380;
            const h = parseInt(style.height) || 200;
            // Send to Python via custom event
            window.syncNodePosition(sectionId, x, y, w, h);
        }}
        
        draggedNode.classList.remove('dragging');
        draggedNode = null;
        isResizing = false;
    }});
}})();
</script>
"""

# Keep default CSS for backwards compatibility
CSS = generate_css(THEMES[0])


# ─── Global Config (API Keys) ────────────────────────────────────────
def load_config() -> dict:
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass  # corrupt config file
    return {}

def save_config(cfg: dict):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")


# ─── State ───────────────────────────────────────────────────────────
class AppState:
    def __init__(self):
        self.step: int = 1
        self.review: Review = new_review(ReviewDomain.VIDEO_GAME)
        self.selected_template: ReviewTemplate = TEMPLATES[0]
        self.section_content: dict[str, str] = {}
        self.section_order: list[str] = []  # For drag reordering
        self.section_positions: dict[str, dict] = {}  # {section_id: {x, y, w, h}}
        self.node_colors: dict[str, str] = {}  # {section_id: color_id}
        # Sub-nodes: {section_id: [SubNodeDef, ...]}  – which sub-nodes exist in each section
        self.sub_nodes: dict[str, list[SubNodeDef]] = {}
        # Sub-node content: {"section_id::sub_node_id": "text"}
        self.sub_node_content: dict[str, str] = {}
        # Collapsed state for sub-node area: {section_id: bool}
        self.sub_nodes_collapsed: dict[str, bool] = {}
        # Global API keys and theme (loaded from config)
        cfg = load_config()
        self.tmdb_key: str = cfg.get("tmdb_key", "")
        self.rawg_key: str = cfg.get("rawg_key", "")
        self.igdb_client_id: str = cfg.get("igdb_client_id", "")
        self.igdb_client_secret: str = cfg.get("igdb_client_secret", "")
        self.current_theme_id: str = cfg.get("theme_id", "midnight")
        self.search_results: list[SearchResult] = []
        self._container = None
    
    def get_theme(self) -> AppTheme:
        """Get the current theme object."""
        for t in THEMES:
            if t.id == self.current_theme_id:
                return t
        return THEMES[0]
    
    def set_theme(self, theme_id: str):
        """Set the current theme and save to config."""
        self.current_theme_id = theme_id
        cfg = load_config()
        cfg["theme_id"] = theme_id
        save_config(cfg)
    
    def init_positions(self):
        """Initialize default positions for sections in a grid layout."""
        cols = 2
        card_w, card_h = 380, 200
        gap = 24
        start_x, start_y = 24, 100
        for i, sid in enumerate(self.section_order):
            if sid not in self.section_positions:
                row, col = divmod(i, cols)
                self.section_positions[sid] = {
                    'x': start_x + col * (card_w + gap),
                    'y': start_y + row * (card_h + gap),
                    'w': card_w,
                    'h': card_h
                }


# ─── Page ────────────────────────────────────────────────────────────
def apply_theme_js(theme: AppTheme) -> str:
    """Generate JavaScript to apply theme CSS variables."""
    return f"""
        document.documentElement.style.setProperty('--theme-bg', '{theme.bg}');
        document.documentElement.style.setProperty('--theme-surface', '{theme.surface}');
        document.documentElement.style.setProperty('--theme-surface2', '{theme.surface2}');
        document.documentElement.style.setProperty('--theme-border', '{theme.border}');
        document.documentElement.style.setProperty('--theme-muted', '{theme.muted}');
        document.documentElement.style.setProperty('--theme-text', '{theme.text}');
        document.documentElement.style.setProperty('--theme-accent', '{theme.accent}');
        document.documentElement.style.setProperty('--theme-green', '{theme.green}');
        document.documentElement.style.setProperty('--theme-red', '{theme.red}');
        document.body.style.background = '{theme.bg}';
        document.body.style.color = '{theme.text}';
    """

@ui.page("/")
async def index():
    state = AppState()
    # Apply theme-based CSS
    ui.add_head_html(generate_css(state.get_theme()))

    async def auto_save():
        while True:
            await asyncio.sleep(120)
            try:
                if state.step == 4 and state.review.title.strip():
                    # Save editor state along with review
                    compile_sections(state)
                    state.review.editor_section_order = state.section_order.copy()
                    state.review.editor_section_content = state.section_content.copy()
                    state.review.editor_section_positions = state.section_positions.copy()
                    state.review.editor_node_colors = state.node_colors.copy()
                    state.review.editor_template_id = state.selected_template.id if state.selected_template else ""
                    state.review.editor_sub_nodes = {
                        sid: [sn.to_dict() for sn in subs]
                        for sid, subs in state.sub_nodes.items()
                    }
                    state.review.editor_sub_node_content = state.sub_node_content.copy()
                    save_review(state.review)
                    with state._container:
                        ui.notify("Auto-saved", type="info", position="bottom-right", timeout=1200)
            except Exception:
                try:
                    with state._container:
                        ui.notify("Auto-save failed", type="warning", position="bottom-right", timeout=2000)
                except Exception:
                    pass  # client disconnected
    asyncio.create_task(auto_save())

    state._container = ui.element("div").classes("w-full min-h-screen")
    render(state)


def render(state: AppState):
    if not state._container:
        return
    state._container.clear()
    with state._container:
        if state.step == 1:
            render_step1(state)
        elif state.step == 2:
            render_step2(state)
        elif state.step == 3:
            render_step3(state)
        elif state.step == 4:
            render_step4(state)


# ─── Step 1: Domain ──────────────────────────────────────────────────
def render_step1(state: AppState):
    selected = {"val": state.review.domain}
    cards: dict[ReviewDomain, ui.element] = {}

    with ui.column().classes("w-full min-h-screen items-center justify-center px-4"):
        with ui.column().classes("items-center gap-2 mb-10"):
            ui.icon("rate_review", size="56px").classes("text-violet-400")
            ui.label("ReviewCraft").classes("text-4xl font-bold")
            ui.label("What are you reviewing?").classes(f"text-lg text-[{MUTED}]")

        step_indicator(1, state)

        def sel(d):
            selected["val"] = d
            for dom, el in cards.items():
                cl = [c for c in el._classes if c != "selected"]
                if dom == d: cl.append("selected")
                el._classes = cl
                el.update()

        with ui.row().classes("gap-4 justify-center flex-wrap mt-8"):
            for d in ReviewDomain:
                c = ui.element("div").classes(
                    "step-card w-36 text-center" + (" selected" if d == selected["val"] else "")
                ).on("click", lambda _, dom=d: sel(dom))
                cards[d] = c
                with c:
                    ui.icon(DOMAIN_ICONS[d], size="48px").classes("text-violet-400 mx-auto mb-3")
                    ui.label(d.value).classes("text-sm font-medium")

        def go():
            state.review = new_review(selected["val"])
            state.step = 2
            render(state)

        ui.button("Continue", on_click=go, icon="arrow_forward").props(
            "unelevated color=purple size=lg no-caps"
        ).classes("mt-10 px-12 rounded-xl font-semibold")

        # Settings buttons (global)
        with ui.row().classes("gap-4 mt-4"):
            ui.button("Theme", icon="palette", on_click=lambda: open_theme_selector(state)).props(
                "flat size=sm no-caps"
            ).classes(f"text-[{MUTED}]")
            ui.button("Scoring Systems", icon="leaderboard", on_click=lambda: open_scoring_systems(state)).props(
                "flat size=sm no-caps"
            ).classes(f"text-[{MUTED}]")
            ui.button("API Settings", icon="settings", on_click=lambda: open_settings(state)).props(
                "flat size=sm no-caps"
            ).classes(f"text-[{MUTED}]")

        # Load saved
        saved = list_saved_reviews()
        if saved:
            with ui.column().classes("items-center gap-2 mt-6"):
                ui.label("or load saved review").classes(f"text-sm text-[{MUTED}]")
                def load_it(p):
                    if p:
                        try:
                            review = load_review(Path(p))
                        except Exception:
                            ui.notify("Failed to load review", type="negative")
                            return
                        state.review = review
                        state.step = 4
                        # Restore editor state if available
                        if review.editor_section_order:
                            state.section_order = review.editor_section_order.copy()
                            state.section_content = review.editor_section_content.copy()
                            state.section_positions = review.editor_section_positions.copy()
                            state.node_colors = review.editor_node_colors.copy() if review.editor_node_colors else {}
                            # Restore sub-node state
                            state.sub_nodes = {
                                sid: [SubNodeDef.from_dict(d) for d in defs]
                                for sid, defs in (review.editor_sub_nodes or {}).items()
                            }
                            state.sub_node_content = (review.editor_sub_node_content or {}).copy()
                            # Try to find matching template
                            all_templates = get_all_templates()
                            matching = next((t for t in all_templates if t.id == review.editor_template_id), None)
                            state.selected_template = matching or TEMPLATES[4]  # freeform fallback
                        else:
                            # Legacy: no editor state saved
                            state.selected_template = TEMPLATES[4]  # freeform
                            state.section_order = ["canvas"]
                            state.section_content = {"canvas": review.body_text}
                            state.section_positions = {}
                            state.node_colors = {}
                        render(state)
                
                def delete_saved(p_str):
                    """Delete a saved review file."""
                    try:
                        Path(p_str).unlink()
                        ui.notify("Review deleted", type="info")
                        render(state)
                    except Exception:
                        ui.notify("Failed to delete", type="negative")
                
                with ui.scroll_area().classes("w-80 max-h-48"):
                    for p in saved[:15]:
                        with ui.row().classes("result-row items-center gap-3 w-full"):
                            ui.icon("description", size="18px").classes(f"text-[{MUTED}]")
                            ui.label(p.stem[:30]).classes("text-sm font-medium flex-grow cursor-pointer truncate").on("click", lambda _, path=str(p): load_it(path))
                            ui.button(icon="delete", on_click=lambda _, path=str(p): delete_saved(path)).props("flat round size=xs").classes(f"text-[{MUTED}] hover:text-red-400")


# ─── Step 2: Product ─────────────────────────────────────────────────
def render_step2(state: AppState):
    is_manual_only = state.review.domain in (ReviewDomain.TECH_HARDWARE, ReviewDomain.OTHER)
    
    with ui.column().classes("w-full min-h-screen items-center px-4 py-12"):
        with ui.row().classes("items-center gap-3 mb-6"):
            ui.button(icon="home", on_click=lambda: go_step(state, 1)).props("flat round").classes("text-zinc-400").tooltip("Home")
            ui.button(icon="arrow_back", on_click=lambda: go_step(state, 1)).props("flat round").classes("text-zinc-400")
            ui.label("Select Product").classes("text-2xl font-bold")

        step_indicator(2, state)

        with ui.row().classes("gap-8 mt-8 max-w-5xl justify-center flex-wrap"):
            # Search panel – only for domains with a database
            if not is_manual_only:
                with ui.element("div").classes("step-card").style("width:420px"):
                    ui.icon("search", size="36px").classes("text-violet-400 mb-2")
                    ui.label("Search Database").classes("text-lg font-semibold mb-4")

                    search_in = ui.input(placeholder="Search...").props("dense outlined").classes("w-full")
                    results_scroll = ui.scroll_area().classes("w-full h-72 mt-3")
                    results = results_scroll

                    async def search():
                        q = search_in.value
                        if not q.strip(): return
                        results.clear()
                        with results:
                            ui.spinner("dots", size="lg").classes("mx-auto my-4 text-violet-400")
                        provider = get_provider(
                            state.review.domain,
                            tmdb_key=state.tmdb_key, rawg_key=state.rawg_key,
                            igdb_client_id=state.igdb_client_id, igdb_client_secret=state.igdb_client_secret,
                        )
                        try:
                            state.search_results = await provider.search(q)
                        except Exception as ex:
                            results.clear()
                            with results: ui.label(f"Error: {ex}").classes("text-red-400 text-sm")
                            return
                        results.clear()
                        if not state.search_results:
                            with results: ui.label("No results").classes(f"text-sm text-[{MUTED}] my-4")
                            return
                        with results:
                            for res in state.search_results[:10]:
                                with ui.row().classes("result-row items-center gap-3 w-full").on("click", lambda _, r=res: pick(r)):
                                    if res.thumbnail_url:
                                        ui.image(res.thumbnail_url).classes("w-10 h-14 object-cover rounded shrink-0")
                                    else:
                                        ui.element("div").classes(f"w-10 h-14 rounded bg-[{BORDER}] shrink-0")
                                    with ui.column().classes("gap-0"):
                                        ui.label(res.title).classes("text-sm font-medium")
                                        extras = []
                                        if res.year:
                                            extras.append(res.year)
                                        if res.extra.get("Author"):
                                            extras.append(res.extra["Author"])
                                        ui.label(" · ".join(extras) if extras else "").classes(f"text-xs text-[{MUTED}]")

                    async def pick(res: SearchResult):
                        r = state.review
                        r.title = res.title
                        r.release_date = res.extra.get("release_date", res.year)
                        r.cover_image_path = res.thumbnail_url or ""
                        for k, v in res.extra.items():
                            if k in r.domain_fields and v:
                                r.domain_fields[k] = v
                        if r.domain == ReviewDomain.MOVIE and state.tmdb_key:
                            tid = res.extra.get("tmdb_id")
                            if tid:
                                try:
                                    creds = await TmdbProvider(state.tmdb_key).get_credits(int(tid))
                                    for k, v in creds.items():
                                        if k in r.domain_fields and v:
                                            r.domain_fields[k] = v
                                except Exception:
                                    pass  # TMDB credits fetch failed
                        state.step = 3
                        render(state)

                    search_in.on("keydown.enter", search)
                    ui.button("Search", icon="search", on_click=search).props("unelevated color=purple no-caps").classes("w-full mt-2")

            # Manual entry
            card_width = "width:420px" if not is_manual_only else "width:560px"
            with ui.element("div").classes("step-card").style(card_width):
                ui.icon("edit", size="36px").classes("text-violet-400 mb-2")
                label_text = "Enter Manually" if not is_manual_only else "Enter Product Details"
                ui.label(label_text).classes("text-lg font-semibold mb-4")
                
                if is_manual_only:
                    ui.label("No database available for this category — enter details manually.").classes(f"text-sm text-[{MUTED}] mb-4")

                r = state.review
                ui.input("Title", value=r.title, on_change=lambda e: setattr(r, "title", e.value)).props("dense outlined").classes("w-full mb-2")
                ui.input("Release Date", value=r.release_date, on_change=lambda e: setattr(r, "release_date", e.value)).props("dense outlined").classes("w-full mb-2")
                for fn in DOMAIN_FIELDS[r.domain]:
                    ui.input(fn, value=r.domain_fields.get(fn, ""), on_change=lambda e, f=fn: r.domain_fields.update({f: e.value})).props("dense outlined").classes("w-full mb-2")

                async def up(e):
                    p = UPLOADS / e.file.name
                    p.write_bytes(await e.file.read())
                    r.cover_image_path = f"/uploads/{e.file.name}"
                    ui.notify("Cover uploaded", type="positive")
                ui.upload(label="Upload Cover", on_upload=up, auto_upload=True).props("accept='.jpg,.jpeg,.png,.webp' flat dense color=purple").classes("w-full mt-2")

                def cont():
                    if not r.title.strip():
                        ui.notify("Enter a title", type="warning")
                        return
                    state.step = 3
                    render(state)
                ui.button("Continue", icon="arrow_forward", on_click=cont).props("unelevated color=purple no-caps").classes("w-full mt-4")


# ─── Step 3: Template ────────────────────────────────────────────────
def render_step3(state: AppState):
    all_templates = get_all_templates()
    selected = {"val": state.selected_template}
    cards: dict[str, ui.element] = {}

    with ui.column().classes("w-full min-h-screen items-center px-4 py-12"):
        with ui.row().classes("items-center gap-3 mb-4"):
            ui.button(icon="home", on_click=lambda: go_home(state)).props("flat round").classes("text-zinc-400").tooltip("Home")
            ui.button(icon="arrow_back", on_click=lambda: go_step(state, 2)).props("flat round").classes("text-zinc-400")
            ui.label("Choose Template").classes("text-2xl font-bold")
            ui.space()
            ui.button("Create Template", icon="add", on_click=lambda: open_template_creator(state)).props("outline color=purple no-caps").classes("px-4")

        r = state.review
        with ui.row().classes("items-center gap-4 mb-6"):
            if r.cover_image_path:
                ui.image(r.cover_image_path).classes("w-14 h-18 object-cover rounded-lg")
            with ui.column().classes("gap-0"):
                ui.label(r.title or "Untitled").classes("font-semibold")
                ui.label(r.domain.value).classes(f"text-sm text-[{MUTED}]")

        step_indicator(3, state)

        def sel(t):
            selected["val"] = t
            for tid, el in cards.items():
                cl = [c for c in el._classes if c != "selected"]
                if tid == t.id: cl.append("selected")
                el._classes = cl
                el.update()

        # Built-in templates
        ui.label("Built-in Templates").classes(f"text-sm uppercase tracking-wider text-[{MUTED}] font-semibold mt-6")
        with ui.row().classes("gap-4 justify-center flex-wrap mt-3 max-w-4xl"):
            for t in TEMPLATES:
                c = ui.element("div").classes(
                    "step-card w-48 text-center" + (" selected" if t.id == selected["val"].id else "")
                ).on("click", lambda _, tpl=t: sel(tpl))
                cards[t.id] = c
                with c:
                    ui.icon(t.icon, size="32px").classes("text-violet-400 mb-2 mx-auto")
                    ui.label(t.name).classes("text-sm font-semibold mb-1")
                    ui.label(t.description).classes(f"text-xs text-[{MUTED}]")

        # Custom templates (if any)
        custom_templates = load_custom_templates()
        if custom_templates:
            ui.label("Your Templates").classes(f"text-sm uppercase tracking-wider text-[{MUTED}] font-semibold mt-8")
            with ui.row().classes("gap-4 justify-center flex-wrap mt-3 max-w-4xl"):
                for t in custom_templates:
                    c = ui.element("div").classes(
                        "step-card w-48 text-center relative" + (" selected" if t.id == selected["val"].id else "")
                    ).on("click", lambda _, tpl=t: sel(tpl))
                    cards[t.id] = c
                    with c:
                        # Delete button for custom templates
                        def delete_tpl(tid=t.id):
                            delete_custom_template(tid)
                            ui.notify("Template deleted", type="info")
                            render(state)
                        ui.button(icon="close", on_click=lambda _, tid=t.id: delete_tpl(tid)).props("flat round size=xs").classes(f"absolute top-2 right-2 text-[{MUTED}] hover:text-red-400")
                        
                        ui.icon(t.icon, size="32px").classes("text-violet-400 mb-2 mx-auto")
                        ui.label(t.name).classes("text-sm font-semibold mb-1")
                        ui.label(t.description or f"{len(t.sections)} sections").classes(f"text-xs text-[{MUTED}]")

        def go():
            state.selected_template = selected["val"]
            state.section_order = list(selected["val"].sections)
            state.section_content = {s: "" for s in state.section_order}
            state.section_positions = {}  # Reset positions for new template
            # Initialize sub-nodes for the template sections
            state.sub_nodes = {}
            state.sub_node_content = {}
            for sid in state.section_order:
                defaults = get_default_sub_nodes(sid)
                if defaults:
                    state.sub_nodes[sid] = defaults
            state.step = 4
            render(state)

        ui.button("Start Writing", icon="edit", on_click=go).props("unelevated color=purple size=lg no-caps").classes("mt-8 px-12 rounded-xl font-semibold")


# ─── Step 4: Canvas Editor ───────────────────────────────────────────
def render_step4(state: AppState):
    r = state.review

    # Check if classic mode
    is_classic_mode = "classic_editor" in state.section_order
    
    if is_classic_mode:
        render_classic_mode(state)
        return

    # Expose syncNodePosition to JavaScript for persisting drag positions
    def sync_position(e):
        data = e.args
        if data and len(data) >= 5:
            section_id, x, y, w, h = data[0], data[1], data[2], data[3], data[4]
            state.section_positions[section_id] = {'x': x, 'y': y, 'w': w, 'h': h}
    
    ui.on('syncNodePosition', sync_position)
    ui.run_javascript('''
        window.syncNodePosition = function(sectionId, x, y, w, h) {
            emitEvent('syncNodePosition', [sectionId, x, y, w, h]);
        };
    ''')

    with ui.row().classes("w-full min-h-screen"):
        # Sidebar
        with ui.column().classes(f"w-72 shrink-0 bg-[{SURFACE}] border-r border-[{BORDER}] p-5 gap-4 sticky top-0 h-screen overflow-y-auto"):
            with ui.row().classes("w-full items-center gap-1 mb-2"):
                ui.button(icon="home", on_click=lambda: go_home(state)).props("flat round size=sm").classes(f"text-[{MUTED}]").tooltip("Home")
                ui.button("Back", icon="arrow_back", on_click=lambda: go_step(state, 3)).props("flat size=sm no-caps").classes(f"text-[{MUTED}]")

            if r.cover_image_path:
                ui.image(r.cover_image_path).classes("w-full h-36 object-cover rounded-xl")
            ui.label(r.title or "Untitled").classes("text-lg font-semibold mt-2")
            ui.label(r.domain.value).classes(f"text-sm text-[{MUTED}]")

            ui.separator().classes(f"my-3 bg-[{BORDER}]")

            # Scoring
            ui.label("Score").classes(f"text-xs uppercase tracking-wider text-[{MUTED}] font-semibold")
            ui.toggle(
                {ScoringMode.MANUAL.value: "Manual", ScoringMode.SMART.value: "Smart"},
                value=r.scoring_mode.value,
                on_change=lambda e: switch_score(r, e.value, state),
            ).props("dense size=sm color=purple no-caps").classes("mt-1")

            score_container = ui.column().classes("w-full gap-0")
            
            def rebuild_score_ui():
                score_container.clear()
                with score_container:
                    if r.scoring_mode == ScoringMode.MANUAL:
                        ui.input("Score", value=r.manual_score, on_change=lambda e: setattr(r, "manual_score", e.value)).props("dense outlined").classes("w-full mt-2")
                    else:
                        # Scoring system selector
                        all_systems = get_all_scoring_systems()
                        system_options = {s.id: s.name for s in all_systems}
                        
                        def apply_system(system_id: str):
                            system = next((s for s in all_systems if s.id == system_id), None)
                            if system:
                                apply_scoring_system(r, system)
                                rebuild_score_ui()
                        
                        with ui.row().classes("w-full items-center gap-2 mb-2"):
                            ui.icon("tune", size="16px").classes(f"text-[{MUTED}]")
                            ui.select(options=system_options, label="Scoring System", on_change=lambda e: apply_system(e.value)).props("dense outlined").classes("flex-grow text-xs")
                        
                        for i, ss in enumerate(r.sub_scores):
                            with ui.row().classes("w-full items-center gap-2 mt-2"):
                                ui.label(ss.name).classes(f"text-xs text-[{TEXT}] w-24 shrink-0")
                                
                                def make_slider_handler(idx: int):
                                    def handler(e):
                                        r.sub_scores[idx].value = float(e.args)
                                        rebuild_score_ui()
                                    return handler
                                
                                ui.slider(min=0, max=10, step=0.5, value=ss.value).on(
                                    "update:model-value", make_slider_handler(i)
                                ).props("color=purple dense").classes("flex-grow")
                                ui.label(f"{ss.value:.1f}").classes("text-xs w-8 text-right text-violet-400")
                        ui.label(f"Final: {r.computed_score():.1f}/10").classes("text-xl font-bold text-green-400 mt-3")
            
            rebuild_score_ui()

            ui.separator().classes(f"my-3 bg-[{BORDER}]")

            ui.button("Save", icon="save", on_click=lambda: do_save(state)).props("unelevated color=purple no-caps").classes("w-full")
            ui.button("Preview", icon="visibility", on_click=lambda: open_preview(state)).props("outline color=purple no-caps").classes("w-full")
            with ui.dropdown_button("Export", icon="download", auto_close=True).props("outline color=purple no-caps").classes("w-full"):
                for lbl, fmt in [("Markdown", "md"), ("HTML", "html"), ("PDF", "pdf"), ("Text", "txt"), ("Social Card", "png")]:
                    ui.item(lbl, on_click=lambda f=fmt: do_export(state, f))
            ui.button("Snippet", icon="text_snippet", on_click=lambda: open_snippets(state)).props("flat no-caps").classes(f"w-full text-[{MUTED}]")
            
            ui.separator().classes(f"my-3 bg-[{BORDER}]")
            
            # Template actions
            ui.button("Add Section", icon="add_box", on_click=lambda: open_add_section_dialog(state)).props("outline color=purple no-caps").classes("w-full")
            ui.button("Save as Template", icon="bookmark_add", on_click=lambda: open_save_template_dialog(state)).props("flat no-caps").classes(f"w-full text-[{MUTED}]")

            # Word count & stats
            ui.separator().classes(f"my-3 bg-[{BORDER}]")
            def _word_count():
                total = 0
                for sid in state.section_order:
                    if sid == "canvas":
                        total += len(r.body_text.split()) if r.body_text else 0
                    elif sid == "pros_cons":
                        total += sum(len(p.split()) for p in r.pros if p)
                        total += sum(len(c.split()) for c in r.cons if c)
                    else:
                        txt = state.section_content.get(sid, "")
                        total += len(txt.split()) if txt else 0
                    # Count sub-node content
                    for sn in state.sub_nodes.get(sid, []):
                        sn_txt = state.sub_node_content.get(f"{sid}::{sn.id}", "")
                        total += len(sn_txt.split()) if sn_txt else 0
                return total
            
            with ui.row().classes("items-center gap-2"):
                ui.icon("text_fields", size="16px").classes(f"text-[{MUTED}]")
                ui.label(f"{_word_count()} words · {len(state.section_order)} sections").classes(f"text-xs text-[{MUTED}]")

        # Canvas area with free-position nodes
        with ui.column().classes("flex-grow p-4 overflow-auto"):
            # Title bar
            with ui.row().classes("items-center gap-4 mb-4"):
                ui.input(value=r.title or "", placeholder="Review Title", on_change=lambda e: setattr(r, "title", e.value)).props("dense borderless input-class='text-2xl font-bold'").classes("flex-grow")
                ui.input("By", value=r.channel_name, on_change=lambda e: setattr(r, "channel_name", e.value)).props("dense outlined").classes("w-40")
                ui.button("Reset Layout", icon="grid_view", on_click=lambda: reset_layout(state)).props("flat size=sm no-caps").classes(f"text-[{MUTED}]")

            # Initialize positions if needed
            state.init_positions()

            # Canvas container with position tracking
            canvas = ui.element("div").classes("canvas-container").props('id="review-canvas"')
            
            with canvas:
                for section_id in state.section_order:
                    build_draggable_node(state, section_id)


def render_classic_mode(state: AppState):
    """Render classic word processor-style review editor."""
    r = state.review
    
    # Store classic content in section_content
    if "classic_editor" not in state.section_content:
        state.section_content["classic_editor"] = r.body_text or ""
    
    # Page size options
    PAGE_SIZES = {
        "letter": {"name": "Letter", "width": 816, "height": 1056},
        "a4": {"name": "A4", "width": 794, "height": 1123},
        "legal": {"name": "Legal", "width": 816, "height": 1344},
        "a5": {"name": "A5", "width": 559, "height": 794},
    }
    
    # Current page size (stored in state)
    if not hasattr(state, 'classic_page_size'):
        state.classic_page_size = "letter"
    
    page_info = PAGE_SIZES[state.classic_page_size]
    
    # CSS for classic mode
    classic_css = f"""
    <style>
    /* ── Classic Editor — MS Word-like layout ── */
    .ce-chrome {{
        position: fixed !important;
        inset: 0;
        display: flex;
        flex-direction: column;
        background: #1e1e1e;
        z-index: 50;
    }}
    /* ── Menu bar ── */
    .ce-menubar {{
        background: {SURFACE};
        border-bottom: 1px solid rgba(255,255,255,0.06);
        padding: 0 12px;
        display: flex;
        align-items: center;
        height: 36px;
        gap: 2px;
        flex-shrink: 0;
    }}
    .ce-menubar .q-btn {{ min-height: 26px !important; font-size: 12px !important; }}
    /* ── Toolbar ── */
    .ce-toolbar {{
        background: {SURFACE};
        border-bottom: 1px solid {BORDER};
        padding: 3px 12px;
        display: flex;
        align-items: center;
        gap: 2px;
        flex-shrink: 0;
        flex-wrap: wrap;
    }}
    /* ── Button groups ── */
    .ce-btn-group {{
        display: inline-flex;
        align-items: center;
        gap: 1px;
        background: rgba(255,255,255,0.04);
        border-radius: 6px;
        padding: 2px;
        margin: 0 2px;
    }}
    .ce-btn-group .q-btn {{
        min-width: 28px !important;
        min-height: 26px !important;
        border-radius: 4px !important;
        font-size: 13px !important;
        transition: background 0.1s, color 0.1s !important;
    }}
    .ce-btn-group .q-btn:hover {{
        background: rgba(139,92,246,0.15) !important;
    }}
    /* ── Active toolbar button (format state) ── */
    .ce-fmt-active {{
        background: rgba(139,92,246,0.3) !important;
        color: #c4b5fd !important;
        box-shadow: inset 0 0 0 1.5px rgba(139,92,246,0.5) !important;
    }}
    /* ── Selects ── */
    .ce-select {{
        background: rgba(255,255,255,0.04) !important;
        border-radius: 6px !important;
        margin: 0 2px !important;
    }}
    .ce-select .q-field__control {{
        min-height: 26px !important;
        padding: 0 6px !important;
    }}
    .ce-select .q-field__native {{
        padding: 0 !important;
        min-height: 26px !important;
        font-size: 12px !important;
    }}
    .ce-font-family {{ width: 120px !important; }}
    .ce-font-size {{ width: 52px !important; }}
    .ce-page-size {{ width: 72px !important; }}
    /* ── Divider ── */
    .ce-divider {{
        width: 1px;
        height: 18px;
        background: {BORDER};
        margin: 0 4px;
        flex-shrink: 0;
    }}
    /* ── Color grid ── */
    .ce-color-grid {{
        display: grid;
        grid-template-columns: repeat(7, 1fr);
        gap: 3px;
        padding: 8px;
    }}
    .ce-color-swatch {{
        width: 22px; height: 22px;
        border-radius: 3px;
        cursor: pointer;
        border: 2px solid transparent;
        transition: all 0.1s;
    }}
    .ce-color-swatch:hover {{ border-color: #8b5cf6; transform: scale(1.15); }}
    /* ── Custom color row ── */
    .ce-custom-color-row {{
        display: flex; align-items: center; gap: 6px;
        padding: 4px 8px 6px 8px; border-top: 1px solid {BORDER};
    }}
    .ce-custom-color-row label {{
        font-size: 11px; color: {MUTED}; white-space: nowrap;
    }}
    .ce-custom-color-input {{
        width: 28px; height: 28px; border: none; padding: 0;
        border-radius: 4px; cursor: pointer; background: transparent;
    }}
    .ce-custom-color-input::-webkit-color-swatch-wrapper {{ padding: 1px; }}
    .ce-custom-color-input::-webkit-color-swatch {{ border: 1px solid {BORDER}; border-radius: 3px; }}
    .ce-hex-input {{
        width: 72px; font-size: 11px; padding: 3px 6px;
        background: {SURFACE2}; color: {TEXT}; border: 1px solid {BORDER};
        border-radius: 4px; outline: none; font-family: monospace;
    }}
    .ce-hex-input:focus {{ border-color: #8b5cf6; }}
    .ce-apply-color-btn {{
        font-size: 10px; padding: 3px 8px;
        background: #8b5cf6; color: #fff; border: none;
        border-radius: 4px; cursor: pointer; white-space: nowrap;
    }}
    .ce-apply-color-btn:hover {{ background: #7c3aed; }}
    /* ── Page canvas — scrollable gray area ── */
    .ce-canvas {{
        flex: 1 1 0%;
        overflow-y: auto;
        overflow-x: auto;
        background: #404040;
    }}
    .ce-canvas-scroll {{
        display: flex;
        justify-content: center;
        padding: 30px 20px 60px 20px;
        min-height: 100%;
    }}
    /* ── The white page ── */
    .classic-page {{
        background: #fff;
        color: #1a1a1a;
        min-height: {page_info['height']}px;
        width: {page_info['width']}px;
        padding: 96px 72px 72px 72px;
        box-shadow: 0 0 0 1px rgba(0,0,0,0.08), 0 2px 8px rgba(0,0,0,0.12), 0 8px 32px rgba(0,0,0,0.18);
        font-family: 'Georgia', 'Times New Roman', serif;
        font-size: 12pt;
        line-height: 1.8;
        flex-shrink: 0;
        position: relative;
    }}
    .classic-page img {{
        max-width: 100%;
        height: auto;
        margin: 12px 0;
        cursor: pointer;
        transition: outline 0.15s;
    }}
    .classic-page img:hover {{ outline: 2px solid rgba(139,92,246,0.4); }}
    .classic-page img.ce-img-selected {{ outline: 2px solid #8b5cf6; }}
    /* ── Image wrappers ── */
    .ce-img-wrap {{
        position: relative;
        display: inline-block;
        margin: 12px 0;
        line-height: 0;
    }}
    .ce-img-wrap.ce-align-left {{ float: left; margin-right: 16px; }}
    .ce-img-wrap.ce-align-right {{ float: right; margin-left: 16px; }}
    .ce-img-wrap.ce-align-center {{ display: block; margin-left: auto; margin-right: auto; text-align: center; }}
    .ce-img-wrap img {{ display: block; max-width: 100%; }}
    .ce-resize-handle {{
        position: absolute;
        width: 10px; height: 10px;
        background: #8b5cf6;
        border: 1.5px solid #fff;
        border-radius: 2px;
        z-index: 10;
    }}
    .ce-resize-handle.ce-h-tl {{ top:-5px; left:-5px; cursor:nwse-resize; }}
    .ce-resize-handle.ce-h-tr {{ top:-5px; right:-5px; cursor:nesw-resize; }}
    .ce-resize-handle.ce-h-bl {{ bottom:-5px; left:-5px; cursor:nesw-resize; }}
    .ce-resize-handle.ce-h-br {{ bottom:-5px; right:-5px; cursor:nwse-resize; }}
    .ce-resize-handle.ce-h-ml {{ top:50%; left:-5px; transform:translateY(-50%); cursor:ew-resize; }}
    .ce-resize-handle.ce-h-mr {{ top:50%; right:-5px; transform:translateY(-50%); cursor:ew-resize; }}
    .ce-resize-handle.ce-h-tm {{ top:-5px; left:50%; transform:translateX(-50%); cursor:ns-resize; }}
    .ce-resize-handle.ce-h-bm {{ bottom:-5px; left:50%; transform:translateX(-50%); cursor:ns-resize; }}
    .ce-img-toolbar {{
        position: absolute;
        top: -44px; left: 50%;
        transform: translateX(-50%);
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 8px;
        padding: 3px 5px;
        display: flex; gap: 2px;
        z-index: 20;
        box-shadow: 0 4px 16px rgba(0,0,0,0.5);
        white-space: nowrap;
    }}
    .ce-img-toolbar button {{
        background: transparent; border: none; color: #bbb;
        cursor: pointer; padding: 3px 7px; border-radius: 4px;
        font-size: 11px; font-weight: 500;
        display: flex; align-items: center; gap: 3px;
        transition: all 0.1s;
    }}
    .ce-img-toolbar button:hover {{ background: rgba(139,92,246,0.2); color: #fff; }}
    .ce-img-toolbar .ce-tb-sep {{ width: 1px; background: {BORDER}; margin: 2px 3px; }}
    /* ── Page typography ── */
    .classic-page h1 {{ font-size: 22pt; margin: 0 0 12px 0; color: #1a1a1a; font-weight: 700; line-height: 1.3; }}
    .classic-page h2 {{ font-size: 16pt; margin: 20px 0 8px 0; color: #1a1a1a; font-weight: 700; line-height: 1.3; }}
    .classic-page h3 {{ font-size: 13pt; margin: 16px 0 6px 0; color: #1a1a1a; font-weight: 600; line-height: 1.3; }}
    .classic-page p {{ margin: 0 0 8px 0; }}
    .classic-page ul, .classic-page ol {{ margin: 4px 0 8px 24px; padding: 0; }}
    .classic-page li {{ margin: 2px 0; }}
    .classic-page blockquote {{ border-left: 3px solid #ccc; padding-left: 16px; margin: 12px 0; color: #555; font-style: italic; }}
    .classic-page a {{ color: #2563eb; text-decoration: underline; }}
    .classic-page hr {{ border: none; border-top: 1px solid #d0d0d0; margin: 16px 0; }}
    /* ── Editor area ── */
    .classic-editor-area {{
        min-height: {page_info['height'] - 240}px;
        outline: none;
        cursor: text;
        white-space: pre-wrap;
        word-wrap: break-word;
    }}
    .classic-editor-area:empty:before {{
        content: 'Start writing your review...';
        color: #bbb;
        font-style: italic;
        pointer-events: none;
    }}
    .classic-editor-area:focus {{ outline: none; }}
    /* ── Title input on page ── */
    .ce-title-input .q-field__control {{
        padding: 0 !important;
        background: #fff !important;
        border-radius: 4px !important;
    }}
    .ce-title-input .q-field__native {{
        font-size: 22pt !important; font-weight: 700 !important;
        color: #1a1a1a !important; font-family: Georgia, serif !important;
        line-height: 1.3 !important; padding: 4px 0 !important;
        background: transparent !important;
    }}
    .ce-title-input .q-field__control:before,
    .ce-title-input .q-field__control:after {{ display: none !important; }}
    .ce-author-input .q-field__native {{
        font-size: 10pt !important; color: #666 !important;
        font-family: Georgia, serif !important; padding: 0 !important;
    }}
    .ce-author-input .q-field__control:before,
    .ce-author-input .q-field__control:after {{ display: none !important; }}
    /* ── Status bar ── */
    .ce-statusbar {{
        background: {SURFACE};
        border-top: 1px solid {BORDER};
        padding: 2px 16px;
        display: flex;
        align-items: center;
        gap: 16px;
        height: 24px;
        flex-shrink: 0;
    }}
    .ce-statusbar span {{ font-size: 11px; color: {MUTED}; }}
    </style>
    """
    ui.add_head_html(classic_css)
    
    # Helper function for exec commands
    def run_exec_cmd(cmd: str, val: str = None):
        if val:
            ui.run_javascript(f'document.execCommand("{cmd}", false, "{val}");')
        else:
            ui.run_javascript(f'document.execCommand("{cmd}", false, null);')
    
    # Dialog functions
    def show_image_dialog():
        dlg = ui.dialog()
        url_ref = [""]

        async def on_img_upload(e):
            import uuid as _uuid
            ext = Path(e.file.name).suffix.lower() or ".png"
            fname = f"{_uuid.uuid4().hex[:12]}{ext}"
            p = GALLERY_DIR / fname
            p.write_bytes(await e.file.read())
            url_ref[0] = f"/uploads/gallery/{fname}"
            ui.notify(f"Uploaded: {e.file.name}", type="positive")

        with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[520px]"):
            with ui.row().classes("items-center gap-2 mb-4"):
                ui.icon("add_photo_alternate", size="24px").classes("text-violet-400")
                ui.label("Insert Image").classes("text-lg font-semibold")
                ui.space()
                ui.button(icon="close", on_click=dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")

            with ui.tabs().classes("w-full").props("dense active-color=purple indicator-color=purple") as tabs:
                tab_upload = ui.tab("upload", label="Upload File", icon="upload_file")
                tab_url = ui.tab("url", label="Image URL", icon="link")

            with ui.tab_panels(tabs, value="upload").classes("w-full").style("background:transparent;"):
                with ui.tab_panel("upload").classes("p-0"):
                    ui.upload(
                        label="Drop image here or click to browse",
                        on_upload=on_img_upload,
                        auto_upload=True,
                    ).props("accept='.jpg,.jpeg,.png,.webp,.gif,.svg' flat color=purple").classes("w-full").style(
                        f"border:2px dashed rgba(139,92,246,0.3);border-radius:12px;background:rgba(139,92,246,0.03);"
                    )
                with ui.tab_panel("url").classes("p-0"):
                    url_input = ui.input(placeholder="https://example.com/image.jpg").props("dense outlined").classes("w-full").style(f"background:{SURFACE2};")
                    url_input.on("update:model-value", lambda _: url_ref.__setitem__(0, (url_input.value or "").strip()))

            # Width control
            with ui.row().classes("items-center gap-3 mt-3"):
                ui.label("Width").classes(f"text-xs uppercase font-semibold text-[{MUTED}]")
                width_input = ui.input(value="100", placeholder="100").props("dense outlined suffix='%'").classes("w-24").style(f"background:{SURFACE2};")
                ui.label("(auto if empty)").classes(f"text-xs text-[{MUTED}]")

            with ui.row().classes("mt-4 justify-end gap-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")

                def do_insert():
                    url = url_ref[0]
                    if not url:
                        ui.notify("Upload a file or enter a URL", type="warning")
                        return
                    w_pct = (width_input.value or "").strip()
                    style_attr = ""
                    if w_pct and w_pct != "100":
                        style_attr = f' style="width:{w_pct}%"'
                    ui.run_javascript(f'''
                        const editor = document.querySelector('.classic-editor-area');
                        if (editor) editor.focus();
                        document.execCommand('insertHTML', false,
                            '<div class="ce-img-wrap ce-align-center"><img src="{url}"{style_attr}></div><p><br></p>'
                        );
                        if (window._ceSetupImages) window._ceSetupImages();
                    ''')
                    dlg.close()

                ui.button("Insert", icon="add_photo_alternate", on_click=do_insert).props("unelevated color=purple no-caps").classes("px-4")
        dlg.open()
    
    def show_link_dialog():
        dlg = ui.dialog()
        with dlg, ui.card().classes(f"bg-[{SURFACE}] p-6 w-96"):
            ui.label("Insert Link").classes("text-lg font-semibold mb-4")
            url_input = ui.input("URL", placeholder="https://...").classes("w-full mb-2")
            text_input = ui.input("Link Text", placeholder="Click here").classes("w-full mb-4")
            
            def do_insert():
                if url_input.value:
                    text = text_input.value or url_input.value
                    ui.run_javascript(f'''
                        const _ed = document.querySelector('.classic-editor-area'); if(_ed) _ed.focus();
                        document.execCommand('insertHTML', false, '<a href="{url_input.value}" target="_blank">{text}</a>');
                    ''')
                    dlg.close()
            
            with ui.row().classes("justify-end gap-2"):
                ui.button("Cancel", on_click=dlg.close).props("flat no-caps")
                ui.button("Insert", on_click=do_insert).props("unelevated color=purple no-caps")
        dlg.open()
    
    def change_page_size(size_key: str):
        state.classic_page_size = size_key
        render(state)
    
    with ui.element("div").classes("ce-chrome"):
        # ── Menu bar ──
        with ui.row().classes("ce-menubar"):
            ui.button(icon="home", on_click=lambda: go_home(state)).props("flat round size=xs").classes(f"text-[{MUTED}]").tooltip("Home")
            ui.button(icon="arrow_back", on_click=lambda: go_step(state, 3)).props("flat round size=xs").classes(f"text-[{MUTED}]").tooltip("Back")
            ui.element("div").classes("ce-divider")
            ui.button(icon="save", on_click=lambda: save_classic(state)).props("flat round size=xs").tooltip("Save (Ctrl+S)")
            ui.button(icon="visibility", on_click=lambda: open_preview(state)).props("flat round size=xs").tooltip("Preview")
            with ui.button(icon="download", on_click=None).props("flat round size=xs").tooltip("Export"):
                with ui.menu():
                    for fmt, _ic in [("Markdown", "description"), ("HTML", "code"), ("Plain Text", "article"), ("PDF", "picture_as_pdf")]:
                        ui.menu_item(fmt, on_click=lambda _, f=fmt: do_export(state, f)).props("dense").classes("text-sm")
            ui.space()
            ui.select(
                options={k: v["name"] for k, v in PAGE_SIZES.items()},
                value=state.classic_page_size,
                on_change=lambda e: change_page_size(e.value)
            ).props("dense borderless").classes("ce-select ce-page-size")

        # ── Formatting toolbar ──
        with ui.row().classes("ce-toolbar"):
            # Font
            with ui.element("div").classes("ce-btn-group").style("padding:2px 4px;"):
                ui.select(
                    options=["Georgia", "Arial", "Times New Roman", "Verdana", "Courier New", "Calibri"],
                    value="Georgia",
                    on_change=lambda e: run_exec_cmd("fontName", e.value)
                ).props("dense borderless").classes("ce-select ce-font-family")
                ui.select(
                    options={"1": "8", "2": "10", "3": "12", "4": "14", "5": "18", "6": "24", "7": "36"},
                    value="3",
                    on_change=lambda e: run_exec_cmd("fontSize", e.value)
                ).props("dense borderless").classes("ce-select ce-font-size")
            ui.element("div").classes("ce-divider")
            # Text style
            with ui.element("div").classes("ce-btn-group") as fmt_group_style:
                ui.button(icon="format_bold", on_click=lambda: run_exec_cmd("bold")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Bold (Ctrl+B)")
                ui.button(icon="format_italic", on_click=lambda: run_exec_cmd("italic")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Italic (Ctrl+I)")
                ui.button(icon="format_underlined", on_click=lambda: run_exec_cmd("underline")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Underline (Ctrl+U)")
                ui.button(icon="strikethrough_s", on_click=lambda: run_exec_cmd("strikethrough")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Strikethrough")
            ui.element("div").classes("ce-divider")
            # Color
            with ui.element("div").classes("ce-btn-group"):
                with ui.button(icon="format_color_text").props("flat round size=sm").tooltip("Text Color"):
                    with ui.menu().classes("p-0") as text_color_menu:
                        with ui.element("div").classes("ce-color-grid"):
                            for color in ["#000000","#434343","#666666","#999999","#ffffff","#e53935","#d81b60","#8e24aa","#5e35b1","#3949ab","#1e88e5","#039be5","#00897b","#43a047","#7cb342","#c0ca33","#fdd835","#ffb300","#fb8c00","#f4511e","#6d4c41"]:
                                swatch_style = f"background:{color};" + ("border:1px solid #ccc;" if color == "#ffffff" else "")
                                ui.element("div").classes("ce-color-swatch").style(swatch_style).on("click", lambda _, c=color: run_exec_cmd("foreColor", c))
                        with ui.element("div").classes("ce-custom-color-row"):
                            ui.label("Custom:").classes("text-xs")
                            custom_fg = ui.color_input(value="#000000").classes("ce-custom-color-input").props('dense borderless no-header-tabs').style("width:100px;")
                            ui.button("Apply", on_click=lambda: run_exec_cmd("foreColor", custom_fg.value or "#000000")).classes("ce-apply-color-btn")
                with ui.button(icon="border_color").props("flat round size=sm").tooltip("Highlight"):
                    with ui.menu().classes("p-0") as hl_color_menu:
                        with ui.element("div").classes("ce-color-grid"):
                            for color in ["transparent","#fff176","#aed581","#4fc3f7","#ce93d8","#ef9a9a","#ffcc80","#ffeb3b","#8bc34a","#03a9f4","#9c27b0","#f44336","#ff9800","#e0e0e0"]:
                                ui.element("div").classes("ce-color-swatch").style(f"background:{color};" + ("border:1px dashed #999;" if color == "transparent" else "")).on("click", lambda _, c=color: run_exec_cmd("hiliteColor", c))
                        with ui.element("div").classes("ce-custom-color-row"):
                            ui.label("Custom:").classes("text-xs")
                            custom_hl = ui.color_input(value="#ffeb3b").classes("ce-custom-color-input").props('dense borderless no-header-tabs').style("width:100px;")
                            ui.button("Apply", on_click=lambda: run_exec_cmd("hiliteColor", custom_hl.value or "#ffeb3b")).classes("ce-apply-color-btn")
            ui.element("div").classes("ce-divider")
            # Heading
            with ui.element("div").classes("ce-btn-group").style("padding:2px 4px;"):
                ui.select(
                    options={"p": "Normal", "h1": "Heading 1", "h2": "Heading 2", "h3": "Heading 3"},
                    value="p",
                    on_change=lambda e: run_exec_cmd("formatBlock", e.value)
                ).props("dense borderless").classes("ce-select").style("width:100px !important;")
            ui.element("div").classes("ce-divider")
            # Alignment
            with ui.element("div").classes("ce-btn-group"):
                ui.button(icon="format_align_left", on_click=lambda: run_exec_cmd("justifyLeft")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Left")
                ui.button(icon="format_align_center", on_click=lambda: run_exec_cmd("justifyCenter")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Center")
                ui.button(icon="format_align_right", on_click=lambda: run_exec_cmd("justifyRight")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Right")
                ui.button(icon="format_align_justify", on_click=lambda: run_exec_cmd("justifyFull")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Justify")
            ui.element("div").classes("ce-divider")
            # Lists
            with ui.element("div").classes("ce-btn-group"):
                ui.button(icon="format_list_bulleted", on_click=lambda: run_exec_cmd("insertUnorderedList")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Bullet List")
                ui.button(icon="format_list_numbered", on_click=lambda: run_exec_cmd("insertOrderedList")).props("flat round size=sm").classes("ce-fmt-btn").tooltip("Numbered List")
            ui.element("div").classes("ce-divider")
            # Insert
            with ui.element("div").classes("ce-btn-group"):
                ui.button(icon="image", on_click=show_image_dialog).props("flat round size=sm").tooltip("Image")
                ui.button(icon="link", on_click=show_link_dialog).props("flat round size=sm").tooltip("Link")
                ui.button(icon="horizontal_rule", on_click=lambda: run_exec_cmd("insertHorizontalRule")).props("flat round size=sm").tooltip("Line")
            ui.element("div").classes("ce-divider")
            # History
            with ui.element("div").classes("ce-btn-group"):
                ui.button(icon="undo", on_click=lambda: run_exec_cmd("undo")).props("flat round size=sm").tooltip("Undo")
                ui.button(icon="redo", on_click=lambda: run_exec_cmd("redo")).props("flat round size=sm").tooltip("Redo")
            ui.space()
            ui.button(icon="format_clear", on_click=lambda: run_exec_cmd("removeFormat")).props("flat round size=sm").classes(f"text-[{MUTED}]").tooltip("Clear Formatting")

        # ── Page canvas (gray scrollable area — page centered) ──
        with ui.element("div").classes("ce-canvas"):
            with ui.element("div").classes("ce-canvas-scroll"):
                with ui.element("div").classes("classic-page"):
                    ui.input(
                        value=r.title or "",
                        placeholder="Untitled Review",
                        on_change=lambda e: setattr(r, "title", e.value)
                    ).props("borderless").classes("w-full ce-title-input")
                    ui.input(
                        value=r.channel_name,
                        placeholder="Author name",
                        on_change=lambda e: setattr(r, "channel_name", e.value)
                    ).props("dense borderless").classes("w-full ce-author-input mb-6")
                    editor = ui.element("div").classes("classic-editor-area").props('contenteditable="true"')

        # ── Status bar ──
        with ui.row().classes("ce-statusbar"):
            ui.label("").bind_text_from(state.review, "body_text", backward=lambda t: f"{len(t.split()) if t else 0} words").classes(f"text-[11px] text-[{MUTED}]")
            ui.element("div").style(f"width:1px;height:12px;background:{BORDER};")
            ui.label("").bind_text_from(state.review, "body_text", backward=lambda t: f"{len(t) if t else 0} chars").classes(f"text-[11px] text-[{MUTED}]")
            ui.space()
            ui.label(f'{PAGE_SIZES[state.classic_page_size]["name"]}').classes(f"text-[11px] text-[{MUTED}]")

        # JavaScript for content sync, keyboard shortcuts, image resize, active states
        import json as _json
        _initial_html = _json.dumps(state.section_content.get("classic_editor", ""))
        ui.run_javascript('''
(function() {
    const editor = document.querySelector('.classic-editor-area');
    if (!editor) return;

    // ── Content sync ──
    function syncContent() { emitEvent('classicEditorChange', editor.innerHTML); }
    editor.addEventListener('input', syncContent);

    // ── Keyboard shortcuts ──
    document.addEventListener('keydown', function(e) {
        if (e.ctrlKey || e.metaKey) {
            switch(e.key.toLowerCase()) {
                case 's': e.preventDefault(); syncContent(); emitEvent('classicSaveRequest', editor.innerHTML); break;
                case 'b': if(document.activeElement===editor){e.preventDefault(); document.execCommand('bold'); updateToolbarState();} break;
                case 'i': if(document.activeElement===editor){e.preventDefault(); document.execCommand('italic'); updateToolbarState();} break;
                case 'u': if(document.activeElement===editor){e.preventDefault(); document.execCommand('underline'); updateToolbarState();} break;
            }
        }
        if ((e.key === 'Delete' || e.key === 'Backspace') && window._ceSelectedImg) {
            e.preventDefault();
            const wrap = window._ceSelectedImg.closest('.ce-img-wrap');
            if (wrap) wrap.remove(); else window._ceSelectedImg.remove();
            clearImgSelection();
            syncContent();
        }
    });

    // Handle image paste
    editor.addEventListener('paste', function(e) {
        const items = e.clipboardData?.items;
        if (items) {
            for (let item of items) {
                if (item.type.indexOf('image') !== -1) {
                    e.preventDefault();
                    const file = item.getAsFile();
                    const reader = new FileReader();
                    reader.onload = function(evt) {
                        document.execCommand('insertHTML', false,
                            '<div class="ce-img-wrap ce-align-center"><img src="' + evt.target.result + '"></div><p><br></p>'
                        );
                        setupImages();
                    };
                    reader.readAsDataURL(file);
                    return;
                }
            }
        }
    });

    // Handle drag & drop images
    editor.addEventListener('drop', function(e) {
        const files = e.dataTransfer?.files;
        if (files) {
            for (let file of files) {
                if (file.type.startsWith('image/')) {
                    e.preventDefault();
                    const reader = new FileReader();
                    reader.onload = function(evt) {
                        document.execCommand('insertHTML', false,
                            '<div class="ce-img-wrap ce-align-center"><img src="' + evt.target.result + '"></div><p><br></p>'
                        );
                        setupImages();
                    };
                    reader.readAsDataURL(file);
                    return;
                }
            }
        }
    });

    // ── Image Resize & Toolbar System ──
    window._ceSelectedImg = null;
    let _resizing = false;
    let _resizeData = null;

    function clearImgSelection() {
        document.querySelectorAll('.ce-img-selected').forEach(el => el.classList.remove('ce-img-selected'));
        document.querySelectorAll('.ce-resize-handle, .ce-img-toolbar').forEach(el => el.remove());
        window._ceSelectedImg = null;
    }

    function showImgControls(img) {
        clearImgSelection();
        window._ceSelectedImg = img;
        img.classList.add('ce-img-selected');
        let wrap = img.closest('.ce-img-wrap');
        if (!wrap) {
            wrap = document.createElement('div');
            wrap.className = 'ce-img-wrap ce-align-center';
            img.parentNode.insertBefore(wrap, img);
            wrap.appendChild(img);
        }
        const handles = ['tl','tr','bl','br','ml','mr','tm','bm'];
        handles.forEach(pos => {
            const h = document.createElement('div');
            h.className = 'ce-resize-handle ce-h-' + pos;
            h.setAttribute('data-handle', pos);
            h.addEventListener('mousedown', startResize);
            wrap.appendChild(h);
        });
        const tb = document.createElement('div');
        tb.className = 'ce-img-toolbar';
        tb.innerHTML = `
            <button onclick="window._ceImgAlign('left')" title="Left">◧ Left</button>
            <button onclick="window._ceImgAlign('center')" title="Center">◫ Center</button>
            <button onclick="window._ceImgAlign('right')" title="Right">◨ Right</button>
            <div class="ce-tb-sep"></div>
            <button onclick="window._ceImgSize(25)">25%</button>
            <button onclick="window._ceImgSize(50)">50%</button>
            <button onclick="window._ceImgSize(75)">75%</button>
            <button onclick="window._ceImgSize(100)">100%</button>
            <div class="ce-tb-sep"></div>
            <button onclick="window._ceImgCrop()">Crop</button>
            <button onclick="window._ceImgDelete()" style="color:#f87171">✕</button>
        `;
        wrap.appendChild(tb);
    }

    window._ceImgAlign = function(align) {
        if (!window._ceSelectedImg) return;
        const wrap = window._ceSelectedImg.closest('.ce-img-wrap');
        if (!wrap) return;
        wrap.classList.remove('ce-align-left','ce-align-center','ce-align-right');
        wrap.classList.add('ce-align-' + align);
        syncContent();
    };
    window._ceImgSize = function(pct) {
        if (!window._ceSelectedImg) return;
        window._ceSelectedImg.style.width = pct + '%';
        window._ceSelectedImg.style.height = 'auto';
        syncContent();
    };
    window._ceImgCrop = function() {
        if (!window._ceSelectedImg) return;
        const img = window._ceSelectedImg;
        const wrap = img.closest('.ce-img-wrap');
        if (!wrap) return;
        if (wrap.style.overflow === 'hidden') {
            wrap.style.overflow = '';  wrap.style.maxHeight = '';  img.style.objectFit = '';
        } else {
            const rect = img.getBoundingClientRect();
            wrap.style.overflow = 'hidden';  wrap.style.maxHeight = rect.height + 'px';  img.style.objectFit = 'cover';
        }
        syncContent();
    };
    window._ceImgDelete = function() {
        if (!window._ceSelectedImg) return;
        const wrap = window._ceSelectedImg.closest('.ce-img-wrap');
        if (wrap) wrap.remove(); else window._ceSelectedImg.remove();
        clearImgSelection();  syncContent();
    };

    function startResize(e) {
        e.preventDefault(); e.stopPropagation();
        if (!window._ceSelectedImg) return;
        _resizing = true;
        const img = window._ceSelectedImg;
        const wrap = img.closest('.ce-img-wrap');
        const rect = img.getBoundingClientRect();
        const isCrop = wrap && wrap.style.overflow === 'hidden';
        _resizeData = {
            handle: e.target.getAttribute('data-handle'),
            startX: e.clientX, startY: e.clientY,
            startW: rect.width, startH: rect.height,
            img: img, wrap: wrap, isCrop: isCrop,
            wrapH: wrap ? wrap.getBoundingClientRect().height : rect.height,
            aspect: rect.width / rect.height,
        };
        document.addEventListener('mousemove', doResize);
        document.addEventListener('mouseup', stopResize);
    }
    function doResize(e) {
        if (!_resizing || !_resizeData) return;
        const d = _resizeData;
        const dx = e.clientX - d.startX;
        const dy = e.clientY - d.startY;
        const h = d.handle;
        let newW = d.startW, newH = d.startH, wrapH = d.wrapH;
        if (h.includes('r')) newW = Math.max(40, d.startW + dx);
        if (h.includes('l')) newW = Math.max(40, d.startW - dx);
        if (h.includes('b')) { if (d.isCrop) wrapH = Math.max(20, d.wrapH + dy); else newH = Math.max(20, d.startH + dy); }
        if (h.includes('t')) { if (d.isCrop) wrapH = Math.max(20, d.wrapH - dy); else newH = Math.max(20, d.startH - dy); }
        if (h.length === 2 && !d.isCrop) newH = newW / d.aspect;
        d.img.style.width = newW + 'px';
        if (h === 'tm' || h === 'bm') {
            if (d.isCrop && d.wrap) d.wrap.style.maxHeight = wrapH + 'px';
            else d.img.style.height = newH + 'px';
        } else if (!d.isCrop || h.includes('l') || h.includes('r')) {
            d.img.style.height = 'auto';
        }
        if (d.isCrop && d.wrap && (h.includes('b') || h.includes('t'))) d.wrap.style.maxHeight = wrapH + 'px';
    }
    function stopResize() {
        _resizing = false; _resizeData = null;
        document.removeEventListener('mousemove', doResize);
        document.removeEventListener('mouseup', stopResize);
        syncContent();
    }
    function setupImages() {
        editor.querySelectorAll('img').forEach(img => {
            img.removeEventListener('click', imgClickHandler);
            img.addEventListener('click', imgClickHandler);
        });
    }
    function imgClickHandler(e) {
        e.preventDefault(); e.stopPropagation();
        showImgControls(e.target);
    }
    editor.addEventListener('click', function(e) {
        if (e.target.tagName !== 'IMG' && !e.target.classList.contains('ce-resize-handle')
            && !e.target.closest('.ce-img-toolbar')) {
            clearImgSelection();
        }
    });

    window._ceSetupImages = setupImages;
    setupImages();

    // ── Active formatting state ──
    // Map icons to execCommand names
    const iconCmdMap = {
        'format_bold': 'bold',
        'format_italic': 'italic',
        'format_underlined': 'underline',
        'strikethrough_s': 'strikethrough',
        'format_align_left': 'justifyLeft',
        'format_align_center': 'justifyCenter',
        'format_align_right': 'justifyRight',
        'format_align_justify': 'justifyFull',
        'format_list_bulleted': 'insertUnorderedList',
        'format_list_numbered': 'insertOrderedList',
    };

    function updateToolbarState() {
        document.querySelectorAll('.ce-fmt-btn').forEach(btn => {
            // Find the icon text inside the button
            const iconEl = btn.querySelector('.q-icon, .material-icons, i');
            if (!iconEl) return;
            const iconName = (iconEl.textContent || iconEl.innerText || '').trim();
            const cmd = iconCmdMap[iconName];
            if (!cmd) return;
            try {
                if (document.queryCommandState(cmd)) {
                    btn.classList.add('ce-fmt-active');
                } else {
                    btn.classList.remove('ce-fmt-active');
                }
            } catch(ex) {}
        });
    }
    document.addEventListener('selectionchange', updateToolbarState);
    editor.addEventListener('keyup', updateToolbarState);
    editor.addEventListener('mouseup', updateToolbarState);
    // Update after toolbar clicks
    document.querySelectorAll('.ce-fmt-btn').forEach(btn => {
        btn.addEventListener('click', () => { setTimeout(updateToolbarState, 30); });
    });

    editor.focus();
})();
        ''')

        # Set initial editor content via separate JS call (avoids f-string brace issues)
        ui.run_javascript(
            'var _e=document.querySelector(".classic-editor-area");if(_e)_e.innerHTML='
            + _initial_html + ';'
        )
        
        # Handle content changes from JS
        def on_content_change(e):
            content = e.args if isinstance(e.args, str) else ""
            state.section_content["classic_editor"] = content
            r.body_text = html_to_markdown(content)
        
        ui.on('classicEditorChange', on_content_change)

        def on_save_request(e):
            content = e.args if isinstance(e.args, str) else ""
            if content:
                state.section_content["classic_editor"] = content
                r.body_text = html_to_markdown(content)
            save_classic(state)

        ui.on('classicSaveRequest', on_save_request)


def save_classic(state: AppState):
    """Save classic mode review."""
    content = state.section_content.get("classic_editor", "")
    state.review.body_text = html_to_markdown(content)
    do_save(state)


def html_to_markdown(html_content: str) -> str:
    """Convert HTML to simple markdown for exports."""
    import re
    text = html_content
    # Remove resize handles and toolbar artifacts
    text = re.sub(r'<div class="ce-resize-handle[^"]*"[^>]*></div>', '', text, flags=re.IGNORECASE)
    text = re.sub(r'<div class="ce-img-toolbar"[^>]*>.*?</div>\s*</div>', '</div>', text, flags=re.IGNORECASE | re.DOTALL)
    # Convert ce-img-wrap div with img → markdown image
    text = re.sub(r'<div class="ce-img-wrap[^"]*"[^>]*>\s*<img[^>]*src="([^"]*)"[^>]*/?>.*?</div>', r'![](\1)\n', text, flags=re.IGNORECASE | re.DOTALL)
    # Convert headings
    text = re.sub(r'<h1[^>]*>(.*?)</h1>', r'# \1\n\n', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<h2[^>]*>(.*?)</h2>', r'## \1\n\n', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<h3[^>]*>(.*?)</h3>', r'### \1\n\n', text, flags=re.IGNORECASE | re.DOTALL)
    # Convert formatting
    text = re.sub(r'<strong[^>]*>(.*?)</strong>', r'**\1**', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<b[^>]*>(.*?)</b>', r'**\1**', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<em[^>]*>(.*?)</em>', r'*\1*', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<i[^>]*>(.*?)</i>', r'*\1*', text, flags=re.IGNORECASE | re.DOTALL)
    # Convert links
    text = re.sub(r'<a[^>]*href="([^"]*)"[^>]*>(.*?)</a>', r'[\2](\1)', text, flags=re.IGNORECASE | re.DOTALL)
    # Convert remaining images (bare img tags)
    text = re.sub(r'<img[^>]*src="([^"]*)"[^>]*/?\s*>', r'![](\1)\n', text, flags=re.IGNORECASE)
    # Convert lists
    text = re.sub(r'<li[^>]*>(.*?)</li>', r'- \1\n', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'</?[uo]l[^>]*>', '', text, flags=re.IGNORECASE)
    # Convert line breaks and paragraphs
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)
    text = re.sub(r'<p[^>]*>(.*?)</p>', r'\1\n\n', text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r'<hr[^>]*/?>', '\n---\n\n', text, flags=re.IGNORECASE)
    # Remove remaining HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    # Clean up whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = text.strip()
    return text


def reset_layout(state: AppState):
    """Reset all nodes to default grid positions."""
    state.section_positions = {}
    state.init_positions()
    render(state)


def remove_section(state: AppState, section_id: str):
    """Remove a section from the current review with confirmation."""
    label = SECTION_LABELS.get(section_id, section_id.title())
    content = state.section_content.get(section_id, "")
    
    # If section has content, ask for confirmation
    if content.strip():
        confirm_dlg = ui.dialog()
        with confirm_dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-5 w-80"):
            ui.label("Remove Section?").classes("text-lg font-semibold mb-2")
            ui.label(f"'{label}' has content that will be lost.").classes(f"text-sm text-[{MUTED}] mb-4")
            with ui.row().classes("justify-end gap-2"):
                ui.button("Cancel", on_click=confirm_dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
                def do_remove():
                    confirm_dlg.close()
                    state.section_order.remove(section_id)
                    ui.notify(f"Removed '{label}'", type="info")
                    render(state)
                ui.button("Remove", icon="delete", on_click=do_remove).props("unelevated color=red no-caps")
        confirm_dlg.open()
    else:
        if section_id in state.section_order:
            state.section_order.remove(section_id)
            ui.notify(f"Removed '{label}'", type="info")
            render(state)


def build_draggable_node(state: AppState, section_id: str):
    """Build a freely draggable section node."""
    label = SECTION_LABELS.get(section_id, section_id.title())
    icon_name = SECTION_ICONS.get(section_id, "edit")
    content = state.section_content.get(section_id, "")
    r = state.review
    pos = state.section_positions.get(section_id, {'x': 0, 'y': 0, 'w': 380, 'h': 200})
    node_id = f"node_{section_id}"
    
    # Get node color
    node_color_id = state.node_colors.get(section_id, "default")
    node_color = next((c for c in NODE_COLORS if c["id"] == node_color_id), NODE_COLORS[0])

    # Create draggable wrapper with custom colors
    node = ui.element("div").classes("draggable-node section-node")
    node._props['id'] = node_id
    node.style(f"""
        left: {pos['x']}px; top: {pos['y']}px; width: {pos['w']}px; min-height: {pos['h']}px;
        background: linear-gradient(160deg, {node_color['bg']} 0%, rgba(24,24,27,0.95) 100%);
        border-color: {node_color['border']};
    """)
    
    def open_color_picker():
        """Open color picker for this node."""
        picker_dlg = ui.dialog()
        with picker_dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-4 w-64"):
            ui.label("Node Color").classes("text-sm font-semibold mb-3")
            with ui.column().classes("gap-2"):
                for color in NODE_COLORS:
                    with ui.row().classes(
                        f"items-center gap-3 p-2 rounded-lg cursor-pointer hover:bg-white/5 {'bg-white/10' if color['id'] == node_color_id else ''}"
                    ).on("click", lambda _, c=color: (
                        state.node_colors.__setitem__(section_id, c["id"]),
                        picker_dlg.close(),
                        render(state)
                    )):
                        ui.element("div").style(f"width: 24px; height: 24px; border-radius: 6px; background: {color['bg']}; border: 2px solid {color['border']};")
                        ui.label(color["name"]).classes("text-sm")
        picker_dlg.open()

    with node:
        # Category color strip at top of node
        cat_color = get_section_category_color(section_id)
        ui.element("div").style(
            f"position:absolute;top:0;left:0;right:0;height:3px;border-radius:20px 20px 0 0;"
            f"background:linear-gradient(90deg, {cat_color} 0%, transparent 100%);"
        )

        # Drag header
        with ui.row().classes("drag-header items-center gap-3 mb-2 cursor-move"):
            ui.icon("drag_indicator", size="16px").classes(f"text-[{MUTED}]")
            with ui.element("div").classes("section-icon-badge").style(f"background: linear-gradient(135deg, {node_color['accent']}33 0%, {node_color['accent']}0d 100%); border-color: {node_color['accent']}33;"):
                ui.icon(icon_name, size="18px").style(f"color: {node_color['accent']};")
            ui.label(label).classes("text-sm font-semibold tracking-wide")
            # Category dot indicator
            cats = SECTION_CATEGORIES.get(section_id, ["all"])
            if "all" not in cats:
                for cat in cats[:2]:
                    ci = CATEGORY_INFO.get(cat, CATEGORY_INFO["all"])
                    ui.element("div").style(
                        f"width:8px;height:8px;border-radius:50%;background:{ci['color']};flex-shrink:0;"
                    ).tooltip(ci["label"])
            ui.space()
            # Snippet button (only for text sections, not pros_cons/image_gallery)
            if section_id not in ("pros_cons", "image_gallery"):
                ui.button(icon="text_snippet", on_click=lambda _, sid=section_id: open_snippets(state, sid)).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Insert Snippet")
            ui.button(icon="palette", on_click=open_color_picker).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Node Color")
            if section_id == "image_gallery":
                ui.button(icon="add_photo_alternate", on_click=lambda: open_add_image_dialog(state)).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Add Image")
                ui.button(icon="open_in_full", on_click=lambda: open_image_fullscreen_viewer(state)).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Gallery View")
            else:
                ui.button(icon="edit", on_click=lambda _, sid=section_id: open_fullscreen_editor(state, sid)).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Edit")
            ui.button(icon="close", on_click=lambda _, sid=section_id: remove_section(state, sid)).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-red-400").tooltip("Remove")

        # Special handling for pros/cons
        if section_id == "pros_cons":
            with ui.row().classes("gap-4 flex-grow overflow-auto"):
                with ui.column().classes("flex-1 gap-1"):
                    with ui.row().classes("items-center gap-2 mb-1"):
                        ui.element("div").classes("w-2 h-2 rounded-full bg-green-500")
                        ui.label("Pros").classes("text-xs font-semibold text-green-400")
                    for i, pro in enumerate(r.pros):
                        with ui.row().classes("items-center gap-1"):
                            ui.input(value=pro, on_change=lambda e, idx=i: r.pros.__setitem__(idx, e.value)).props("dense borderless").classes("flex-grow text-sm")
                            ui.button(icon="close", on_click=lambda _, idx=i: (r.pros.pop(idx), render(state))).props("flat round size=xs").classes(f"text-[{MUTED}]")
                    ui.button("Add", icon="add", on_click=lambda: (r.pros.append(""), render(state))).props("flat dense size=xs no-caps").classes("text-green-400")

                with ui.column().classes("flex-1 gap-1"):
                    with ui.row().classes("items-center gap-2 mb-1"):
                        ui.element("div").classes("w-2 h-2 rounded-full bg-red-500")
                        ui.label("Cons").classes("text-xs font-semibold text-red-400")
                    for i, con in enumerate(r.cons):
                        with ui.row().classes("items-center gap-1"):
                            ui.input(value=con, on_change=lambda e, idx=i: r.cons.__setitem__(idx, e.value)).props("dense borderless").classes("flex-grow text-sm")
                            ui.button(icon="close", on_click=lambda _, idx=i: (r.cons.pop(idx), render(state))).props("flat round size=xs").classes(f"text-[{MUTED}]")
                    ui.button("Add", icon="add", on_click=lambda: (r.cons.append(""), render(state))).props("flat dense size=xs no-caps").classes("text-red-400")
        elif section_id == "image_gallery":
            # Image Gallery - special grid display
            gallery_images = _get_gallery_images(state)
            with ui.element("div").classes("w-full"):
                if gallery_images:
                    with ui.element("div").classes("img-gallery-grid"):
                        for idx, img_data in enumerate(gallery_images[:8]):  # Show max 8 in node
                            with ui.element("div").classes("img-gallery-item").on(
                                "click", lambda _, i=idx: open_edit_image_dialog(state, i)
                            ):
                                if img_data.get("url"):
                                    ui.image(img_data["url"])
                                with ui.element("div").classes("img-overlay"):
                                    cap = img_data.get("caption", "")
                                    if cap:
                                        ui.label(cap).classes("img-caption")
                                with ui.element("div").classes("img-delete"):
                                    def make_del(i=idx):
                                        imgs = _get_gallery_images(state)
                                        if i < len(imgs):
                                            imgs.pop(i)
                                            _save_gallery_images(state, imgs)
                                            render(state)
                                    ui.button(icon="close", on_click=make_del).props(
                                        "flat round size=xs"
                                    ).classes("text-red-400 bg-black/60")

                        # Add button tile
                        with ui.element("div").classes("img-gallery-add").on(
                            "click", lambda: open_add_image_dialog(state)
                        ):
                            ui.icon("add_photo_alternate", size="24px").classes(f"text-[{MUTED}]")
                            ui.label("Add").classes(f"text-xs text-[{MUTED}] mt-1")

                    if len(gallery_images) > 8:
                        ui.label(f"+{len(gallery_images) - 8} more images").classes(f"text-xs text-[{MUTED}] mt-1 text-center w-full")
                else:
                    # Empty state
                    with ui.column().classes(f"items-center py-6 gap-2 w-full cursor-pointer").on(
                        "click", lambda: open_add_image_dialog(state)
                    ):
                        ui.icon("add_photo_alternate", size="32px").classes(f"text-[{MUTED}] opacity-40")
                        ui.label("Click to add images").classes(f"text-sm italic text-[{MUTED}]")
        else:
            # Regular text section - clickable content
            content_area = ui.element("div").classes("flex-grow cursor-pointer overflow-hidden").on("click", lambda _, sid=section_id: open_fullscreen_editor(state, sid))
            
            with content_area:
                if section_id == "canvas":
                    preview = r.body_text[:200] + "..." if len(r.body_text) > 200 else r.body_text
                elif section_id == "verdict":
                    preview = content[:150] + "..." if len(content) > 150 else content
                    if preview:
                        preview += f"\n\nScore: {r.final_score_display()}"
                else:
                    preview = content[:200] + "..." if len(content) > 200 else content

                if preview:
                    ui.markdown(preview).classes("node-preview")
                else:
                    with ui.row().classes(f"items-center gap-2 py-4 justify-center text-[{MUTED}]"):
                        ui.icon("edit_note", size="20px")
                        ui.label(f"Click to write {label.lower()}...").classes("text-sm italic")

        # ── Sub-Nodes Panel ──────────────────────────────────────
        if section_id not in ("pros_cons", "canvas", "classic_editor", "image_gallery"):
            current_sub_nodes = state.sub_nodes.get(section_id, [])
            has_builtins = section_id in BUILTIN_SUB_NODES
            is_collapsed = state.sub_nodes_collapsed.get(section_id, True)

            # Sub-node toggle bar
            sn_count = len(current_sub_nodes)
            filled_count = sum(
                1 for sn in current_sub_nodes
                if state.sub_node_content.get(f"{section_id}::{sn.id}", "").strip()
            )

            with ui.row().classes(f"items-center gap-2 mt-2 pt-2 w-full").style(f"border-top: 1px solid {BORDER};"):
                toggle_icon = "expand_less" if not is_collapsed else "expand_more"
                def toggle_collapse(sid=section_id):
                    state.sub_nodes_collapsed[sid] = not state.sub_nodes_collapsed.get(sid, True)
                    render(state)

                ui.button(
                    icon=toggle_icon,
                    on_click=toggle_collapse,
                ).props("flat round size=xs").classes(f"text-[{MUTED}]")
                ui.icon("account_tree", size="14px").classes(f"text-[{MUTED}]")
                ui.label(f"Sub-nodes").classes(f"text-xs font-semibold text-[{MUTED}]")
                if sn_count > 0:
                    ui.badge(f"{filled_count}/{sn_count}").props("outline").classes("text-xs").style(
                        f"color: {ACCENT}; border-color: {ACCENT}40; font-size: 10px;"
                    )
                ui.space()
                # Add sub-node button
                ui.button(
                    icon="add",
                    on_click=lambda _, sid=section_id: open_add_subnode_dialog(state, sid),
                ).props("flat round size=xs").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Add Sub-node")

            # Expanded sub-node list
            if not is_collapsed:
                with ui.column().classes("gap-1 w-full mt-1"):
                    for idx, sn in enumerate(current_sub_nodes):
                        sn_key = f"{section_id}::{sn.id}"
                        sn_text = state.sub_node_content.get(sn_key, "")
                        has_content = bool(sn_text.strip())

                        with ui.element("div").classes("sub-node-item rounded-lg px-3 py-2 cursor-pointer").style(
                            f"background: {'rgba(139,92,246,0.06)' if has_content else 'rgba(255,255,255,0.02)'};"
                            f"border: 1px solid {'rgba(139,92,246,0.15)' if has_content else BORDER};"
                            f"transition: all 0.15s ease;"
                        ).on("click", lambda _, sid=section_id, snid=sn.id, snlbl=sn.label: open_subnode_editor(state, sid, snid, snlbl)):
                            with ui.row().classes("items-center gap-2 w-full"):
                                ui.icon(sn.icon, size="14px").style(
                                    f"color: {ACCENT if has_content else MUTED};"
                                )
                                ui.label(sn.label).classes(
                                    f"text-xs font-medium flex-grow"
                                ).style(f"color: {TEXT if has_content else MUTED};")
                                if sn.is_builtin:
                                    ui.element("div").style(
                                        f"width:6px;height:6px;border-radius:50%;background:{ACCENT}40;flex-shrink:0;"
                                    ).tooltip("Built-in")
                                else:
                                    # Custom sub-node: show delete button
                                    ui.button(
                                        icon="close",
                                        on_click=lambda _, sid=section_id, snid=sn.id: remove_subnode(state, sid, snid),
                                    ).props("flat round size=xs").classes(f"text-[{MUTED}] hover:text-red-400").tooltip("Remove")
                                if has_content:
                                    ui.icon("check_circle", size="12px").classes("text-green-400 shrink-0")
                                else:
                                    ui.icon("edit_note", size="12px").classes(f"text-[{MUTED}] shrink-0")

                    # Quick-add remaining built-in sub-nodes
                    if has_builtins:
                        existing_ids = {sn.id for sn in current_sub_nodes}
                        missing = [sn for sn in BUILTIN_SUB_NODES.get(section_id, []) if sn.id not in existing_ids]
                        if missing:
                            with ui.row().classes("items-center gap-1 mt-1"):
                                ui.label(f"{len(missing)} more available").classes(f"text-xs text-[{MUTED}] italic")
                                ui.button(
                                    "Add All",
                                    on_click=lambda _, sid=section_id, m=missing: add_all_builtin_subnodes(state, sid, m),
                                ).props("flat dense size=xs no-caps").classes(f"text-[{ACCENT}]")

        # Resize handle
        with ui.element("div").classes("resize-handle"):
            ui.icon("drag_handle", size="12px").classes(f"text-[{MUTED}]")


# ─── Sub-Node Helper Functions ────────────────────────────────────────

# Writing prompts for specific section types
WRITING_PROMPTS: dict[str, list[str]] = {
    "gameplay": [
        "How does the core loop feel?",
        "Describe the controls and responsiveness",
        "What makes the gameplay unique?",
        "Any frustrating mechanics?",
    ],
    "story": [
        "Summarize the narrative arc",
        "How compelling are the characters?",
        "Any plot holes or weak points?",
        "How does the story compare to others in the genre?",
    ],
    "visuals": [
        "Describe the art style and direction",
        "How is the technical performance?",
        "Notable visual effects or scenes?",
        "Any graphical issues encountered?",
    ],
    "audio": [
        "How is the soundtrack?",
        "Voice acting quality?",
        "Sound design and effects?",
        "Does audio enhance immersion?",
    ],
    "performance": [
        "Frame rate and stability?",
        "Loading times?",
        "Any crashes or bugs?",
        "Hardware requirements reasonable?",
    ],
    "acting": [
        "Standout performances?",
        "Chemistry between actors?",
        "Any weak casting choices?",
        "How do performances serve the story?",
    ],
    "cinematography": [
        "Notable visual compositions?",
        "Use of color and lighting?",
        "Camera movement and framing?",
        "Visual storytelling techniques?",
    ],
    "writing_style": [
        "How would you describe the prose?",
        "Pacing and flow?",
        "Dialogue quality?",
        "Use of literary devices?",
    ],
    "build_quality": [
        "Materials and construction?",
        "Weight and feel in hand?",
        "Durability concerns?",
        "Manufacturing quality?",
    ],
    "value": [
        "Worth the price?",
        "Content vs cost ratio?",
        "Compared to alternatives?",
        "Long-term value proposition?",
    ],
}

DEFAULT_PROMPTS = [
    "What stands out most?",
    "Any comparisons to draw?",
    "What could be improved?",
    "Who would enjoy this?",
]

MARKDOWN_HELP = [
    ("**bold**", "Bold text"),
    ("*italic*", "Italic text"),
    ("~~strike~~", "Strikethrough"),
    ("`code`", "Inline code"),
    ("## Heading", "Section heading"),
    ("- item", "Bullet list"),
    ("1. item", "Numbered list"),
    ("> quote", "Blockquote"),
    ("---", "Horizontal rule"),
    ("[text](url)", "Link"),
    ("![alt](url)", "Image"),
]

QUICK_INSERTS = [
    ("Pros/Cons", "**Pros:**\n- \n\n**Cons:**\n- \n"),
    ("Rating Table", "| Aspect | Score |\n|--------|-------|\n| | /10 |\n| | /10 |\n"),
    ("Comparison", "**Compared to [X]:**\n- Similar: \n- Better: \n- Worse: \n"),
    ("Quote Block", '> "*quote here*"\n> \n> — Source\n'),
    ("Summary Box", "---\n**Summary:** \n\n---\n"),
    ("Spoiler Note", "**[SPOILER WARNING]**\n\n"),
]


# ─── Image Gallery Helpers ────────────────────────────────────────────

def _get_gallery_images(state: AppState) -> list[dict]:
    """Get image gallery data from section_content (stored as JSON)."""
    import json
    raw = state.section_content.get("image_gallery", "")
    if not raw:
        return []
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


def _save_gallery_images(state: AppState, images: list[dict]):
    """Save image gallery data to section_content as JSON."""
    import json
    state.section_content["image_gallery"] = json.dumps(images)
    compile_sections(state)


def open_add_image_dialog(state: AppState):
    """Open a dialog to add a new image via file upload or URL."""
    dlg = ui.dialog()
    url_ref = [""]
    caption_input = None
    alt_input = None
    preview_container_ref = [None]

    def update_preview():
        if preview_container_ref[0] and url_ref[0]:
            preview_container_ref[0].clear()
            with preview_container_ref[0]:
                ui.image(url_ref[0]).classes("w-full max-h-48 object-contain rounded-lg").style(
                    f"border: 1px solid {BORDER};"
                )

    async def on_file_upload(e):
        import uuid as _uuid
        ext = Path(e.file.name).suffix.lower() or ".png"
        fname = f"{_uuid.uuid4().hex[:12]}{ext}"
        p = GALLERY_DIR / fname
        p.write_bytes(await e.file.read())
        url_ref[0] = f"/uploads/gallery/{fname}"
        update_preview()
        ui.notify(f"Image uploaded: {e.file.name}", type="positive")

    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[600px]"):
        with ui.row().classes("items-center gap-2 mb-4"):
            ui.icon("add_photo_alternate", size="24px").classes("text-violet-400")
            ui.label("Add Image").classes("text-lg font-semibold")
            ui.space()
            ui.button(icon="close", on_click=dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")

        # Tabs for upload vs URL
        with ui.tabs().classes("w-full").props("dense active-color=purple indicator-color=purple") as tabs:
            tab_upload = ui.tab("upload", label="Upload File", icon="upload_file")
            tab_url = ui.tab("url", label="Image URL", icon="link")

        with ui.tab_panels(tabs, value="upload").classes("w-full").style("background:transparent;"):
            with ui.tab_panel("upload").classes("p-0"):
                ui.upload(
                    label="Drop image here or click to browse",
                    on_upload=on_file_upload,
                    auto_upload=True,
                ).props("accept='.jpg,.jpeg,.png,.webp,.gif,.svg' flat color=purple").classes("w-full").style(
                    f"border:2px dashed rgba(139,92,246,0.3);border-radius:12px;background:rgba(139,92,246,0.03);"
                )

            with ui.tab_panel("url").classes("p-0"):
                url_input = ui.input(placeholder="https://example.com/image.jpg").props(
                    "dense outlined"
                ).classes("w-full").style(f"background:{SURFACE2};")

                def on_url_change():
                    url_ref[0] = (url_input.value or "").strip()
                    update_preview()

                url_input.on("update:model-value", lambda _: on_url_change())

        # Preview
        preview_container_ref[0] = ui.element("div").classes("mt-3 mb-3")

        # Caption & Alt
        with ui.row().classes("gap-3 w-full"):
            with ui.column().classes("flex-1 gap-1"):
                ui.label("Caption (optional)").classes(f"text-xs uppercase font-semibold text-[{MUTED}]")
                caption_input = ui.input(placeholder="What this image shows...").props(
                    "dense outlined"
                ).classes("w-full").style(f"background:{SURFACE2};")
            with ui.column().classes("flex-1 gap-1"):
                ui.label("Alt Text (optional)").classes(f"text-xs uppercase font-semibold text-[{MUTED}]")
                alt_input = ui.input(placeholder="Accessibility description").props(
                    "dense outlined"
                ).classes("w-full").style(f"background:{SURFACE2};")

        # Actions
        with ui.row().classes("mt-4 justify-end gap-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")

            def add_image():
                url = url_ref[0]
                if not url:
                    ui.notify("Please upload a file or enter a URL", type="warning")
                    return
                images = _get_gallery_images(state)
                images.append({
                    "url": url,
                    "caption": (caption_input.value or "").strip(),
                    "alt": (alt_input.value or "").strip(),
                })
                _save_gallery_images(state, images)
                dlg.close()
                render(state)

            ui.button("Add Image", icon="add", on_click=add_image).props("unelevated color=purple no-caps").classes("px-4")

    dlg.open()


def open_edit_image_dialog(state: AppState, index: int):
    """Open a dialog to edit an existing image in the gallery."""
    images = _get_gallery_images(state)
    if index < 0 or index >= len(images):
        return
    img = images[index]
    dlg = ui.dialog()
    url_ref = [img.get("url", "")]

    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[550px]"):
        with ui.row().classes("items-center gap-2 mb-4"):
            ui.icon("edit", size="24px").classes("text-violet-400")
            ui.label("Edit Image").classes("text-lg font-semibold")
            ui.space()
            ui.button(icon="close", on_click=dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")

        # Preview
        preview_container = ui.element("div").classes("mb-3")
        if url_ref[0]:
            with preview_container:
                ui.image(url_ref[0]).classes("w-full max-h-48 object-contain rounded-lg").style(
                    f"border: 1px solid {BORDER};"
                )

        # Replace image
        ui.label("Replace Image").classes(f"text-xs uppercase font-semibold text-[{MUTED}] mb-1")

        async def on_replace_upload(e):
            import uuid as _uuid
            ext = Path(e.file.name).suffix.lower() or ".png"
            fname = f"{_uuid.uuid4().hex[:12]}{ext}"
            p = GALLERY_DIR / fname
            p.write_bytes(await e.file.read())
            url_ref[0] = f"/uploads/gallery/{fname}"
            preview_container.clear()
            with preview_container:
                ui.image(url_ref[0]).classes("w-full max-h-48 object-contain rounded-lg").style(
                    f"border: 1px solid {BORDER};"
                )
            ui.notify(f"Image replaced: {e.file.name}", type="positive")

        ui.upload(
            label="Upload new image",
            on_upload=on_replace_upload,
            auto_upload=True,
        ).props("accept='.jpg,.jpeg,.png,.webp,.gif,.svg' flat dense color=purple").classes("w-full")

        # URL
        ui.label("Or Image URL").classes(f"text-xs uppercase font-semibold text-[{MUTED}] mt-2 mb-1")
        url_input = ui.input(value=url_ref[0]).props("dense outlined").classes("w-full").style(f"background:{SURFACE2};")

        def on_url_edit_change():
            url_ref[0] = (url_input.value or "").strip()
        url_input.on("update:model-value", lambda _: on_url_edit_change())

        # Caption
        ui.label("Caption").classes(f"text-xs uppercase font-semibold text-[{MUTED}] mt-2 mb-1")
        caption_input = ui.input(value=img.get("caption", "")).props("dense outlined").classes("w-full").style(f"background:{SURFACE2};")

        # Alt
        ui.label("Alt Text").classes(f"text-xs uppercase font-semibold text-[{MUTED}] mt-2 mb-1")
        alt_input = ui.input(value=img.get("alt", "")).props("dense outlined").classes("w-full").style(f"background:{SURFACE2};")

        with ui.row().classes("mt-4 justify-end gap-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")

            def save_edit():
                url = url_ref[0] or (url_input.value or "").strip()
                images[index] = {
                    "url": url,
                    "caption": (caption_input.value or "").strip(),
                    "alt": (alt_input.value or "").strip(),
                }
                _save_gallery_images(state, images)
                dlg.close()
                render(state)

            ui.button("Save", icon="check", on_click=save_edit).props("unelevated color=purple no-caps").classes("px-4")

    dlg.open()


def open_image_fullscreen_viewer(state: AppState):
    """Open a fullscreen image gallery viewer/manager."""
    images = _get_gallery_images(state)
    dlg = ui.dialog().props("maximized persistent")

    with dlg, ui.element("div").classes("fullscreen-editor"):
        # Header
        with ui.row().classes(f"w-full h-14 items-center px-6 border-b border-[{BORDER}] shrink-0 bg-[{SURFACE}]"):
            ui.button(icon="arrow_back", on_click=dlg.close).props("flat round").classes("text-zinc-400")
            ui.icon("collections", size="22px").classes("text-violet-400 ml-2")
            ui.label("Image Gallery").classes("text-lg font-semibold ml-2")
            ui.badge(f"{len(images)} images").style(
                f"background:rgba(139,92,246,0.15);color:{ACCENT};font-size:11px;padding:2px 10px;"
            ).classes("ml-2")
            ui.space()

            def add_and_refresh():
                dlg.close()
                open_add_image_dialog(state)

            ui.button("Add Image", icon="add_photo_alternate", on_click=add_and_refresh).props(
                "unelevated color=purple no-caps size=sm"
            ).classes("px-4")

        # Gallery body
        with ui.scroll_area().classes("flex-grow w-full"):
            if not images:
                # Empty state
                with ui.column().classes("items-center justify-center py-20 gap-4"):
                    ui.icon("collections", size="64px").classes(f"text-[{MUTED}] opacity-30")
                    ui.label("No images yet").classes(f"text-xl font-semibold text-[{MUTED}]")
                    ui.label("Add images to create a visual gallery for your review").classes(f"text-sm text-[{MUTED}]")
                    ui.button("Add Your First Image", icon="add_photo_alternate", on_click=add_and_refresh).props(
                        "unelevated color=purple no-caps"
                    ).classes("mt-4 px-6")
            else:
                with ui.element("div").classes("p-8"):
                    # Grid layout
                    with ui.element("div").style(
                        "display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:16px;"
                    ):
                        for idx, img_data in enumerate(images):
                            with ui.element("div").classes("img-gallery-item").style("aspect-ratio:4/3;border-radius:12px;"):
                                if img_data.get("url"):
                                    ui.image(img_data["url"]).classes("w-full h-full object-cover")
                                # Overlay with caption
                                with ui.element("div").classes("img-overlay"):
                                    caption = img_data.get("caption", "")
                                    if caption:
                                        ui.label(caption).classes("img-caption")
                                # Action buttons
                                with ui.element("div").classes("img-delete"):
                                    with ui.row().classes("gap-1"):
                                        def make_edit(i=idx):
                                            dlg.close()
                                            open_edit_image_dialog(state, i)
                                        ui.button(icon="edit", on_click=make_edit).props(
                                            "flat round size=xs"
                                        ).classes("text-white bg-black/50")

                                        def make_move_left(i=idx):
                                            if i > 0:
                                                imgs = _get_gallery_images(state)
                                                imgs[i], imgs[i-1] = imgs[i-1], imgs[i]
                                                _save_gallery_images(state, imgs)
                                                dlg.close()
                                                open_image_fullscreen_viewer(state)
                                        if idx > 0:
                                            ui.button(icon="chevron_left", on_click=make_move_left).props(
                                                "flat round size=xs"
                                            ).classes("text-white bg-black/50")

                                        def make_move_right(i=idx):
                                            if i < len(images) - 1:
                                                imgs = _get_gallery_images(state)
                                                imgs[i], imgs[i+1] = imgs[i+1], imgs[i]
                                                _save_gallery_images(state, imgs)
                                                dlg.close()
                                                open_image_fullscreen_viewer(state)
                                        if idx < len(images) - 1:
                                            ui.button(icon="chevron_right", on_click=make_move_right).props(
                                                "flat round size=xs"
                                            ).classes("text-white bg-black/50")

                                        def make_delete(i=idx):
                                            imgs = _get_gallery_images(state)
                                            imgs.pop(i)
                                            _save_gallery_images(state, imgs)
                                            dlg.close()
                                            open_image_fullscreen_viewer(state)
                                        ui.button(icon="delete", on_click=make_delete).props(
                                            "flat round size=xs"
                                        ).classes("text-red-400 bg-black/50")

        # Footer
        with ui.row().classes(f"w-full h-12 items-center px-6 border-t border-[{BORDER}] shrink-0 bg-[{SURFACE}] gap-3"):
            ui.icon("info", size="14px").classes(f"text-[{MUTED}]")
            ui.label(f"{len(images)} image{'s' if len(images) != 1 else ''} in gallery").classes(f"text-sm text-[{MUTED}]")
            ui.space()
            ui.button("Done", icon="check", on_click=dlg.close).props("unelevated color=purple no-caps").classes("px-4")

    dlg.open()


def _build_formatting_toolbar(ta_ref, container, editor_uid=None):
    """Build a rich formatting toolbar with cursor-aware formatting via JS selection tracking."""
    import random
    if editor_uid is None:
        editor_uid = f"fsta{random.randint(10000, 99999)}"

    def setup_tracking():
        """Called after textarea is created to inject JS selection tracker."""
        if not ta_ref[0]:
            return
        # Add unique class to the inner textarea element via Quasar's input-class
        ta_ref[0].props(f'input-class="{editor_uid}"')
        # Inject JS that finds the textarea by class and tracks cursor position
        ui.run_javascript(f'''
        (() => {{
            function init() {{
                const ta = document.querySelector(".{editor_uid}");
                if (!ta) {{ setTimeout(init, 300); return; }}
                window._{editor_uid} = {{s: ta.value.length, e: ta.value.length}};
                const save = () => {{
                    window._{editor_uid}.s = ta.selectionStart;
                    window._{editor_uid}.e = ta.selectionEnd;
                }};
                ta.addEventListener("keyup", save);
                ta.addEventListener("mouseup", save);
                ta.addEventListener("click", save);
                ta.addEventListener("select", save);
                ta.addEventListener("input", save);
                ta.addEventListener("focus", save);
                setInterval(save, 150);
                save();
            }}
            init();
        }})();
        ''')
        # Setup live preview with marked.js
        ui.run_javascript(f'''
        (() => {{
            window._pvSetup_{editor_uid} = function() {{
                const ta = document.querySelector(".{editor_uid}");
                const pv = document.querySelector(".preview-{editor_uid}");
                if (!ta || !pv) return;
                function render() {{
                    pv.innerHTML = '<div class="md-body">' + marked.parse(ta.value || '') + '</div>';
                }}
                ta.addEventListener("input", render);
                render();
            }};
            if (!window.marked) {{
                const s = document.createElement("script");
                s.src = "https://cdn.jsdelivr.net/npm/marked/marked.min.js";
                s.onload = () => window._pvSetup_{editor_uid}();
                document.head.appendChild(s);
            }} else {{
                window._pvSetup_{editor_uid}();
            }}
        }})();
        ''')

    # Setup tracking after UI is mounted (textarea needs to be in DOM first)
    ui.timer(0.5, setup_tracking, once=True)

    async def wrap_selection(prefix: str, suffix: str, placeholder: str = "text"):
        """Wrap selected text or insert with placeholder at cursor position."""
        if not ta_ref[0]:
            return
        js_prefix = prefix.replace("\\", "\\\\").replace('"', '\\"').replace("'", "\\'")
        js_suffix = suffix.replace("\\", "\\\\").replace('"', '\\"').replace("'", "\\'")
        js_ph = placeholder.replace("\\", "\\\\").replace('"', '\\"').replace("'", "\\'")
        new_val = await ui.run_javascript(f'''
        (() => {{
            const state = window._{editor_uid};
            const ta = document.querySelector(".{editor_uid}");
            if (!state || !ta) return null;
            const s = state.s, e = state.e;
            const v = ta.value;
            const sel = v.substring(s, e);
            const prefix = "{js_prefix}";
            const suffix = "{js_suffix}";
            const ph = "{js_ph}";
            let nv, cs, ce;
            if (sel.length > 0) {{
                nv = v.substring(0, s) + prefix + sel + suffix + v.substring(e);
                cs = s + prefix.length + sel.length + suffix.length;
                ce = cs;
            }} else {{
                nv = v.substring(0, s) + prefix + ph + suffix + v.substring(e);
                cs = s + prefix.length;
                ce = cs + ph.length;
            }}
            ta.value = nv;
            ta.dispatchEvent(new Event("input", {{bubbles: true}}));
            setTimeout(() => {{ ta.focus(); ta.setSelectionRange(cs, ce); state.s = cs; state.e = ce; }}, 30);
            return nv;
        }})();
        ''')
        if new_val is not None:
            ta_ref[0].value = new_val

    async def insert_at_cursor(block: str):
        """Insert a block of text at the current cursor position."""
        if not ta_ref[0]:
            return
        js_block = block.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("'", "\\'")
        new_val = await ui.run_javascript(f'''
        (() => {{
            const state = window._{editor_uid};
            const ta = document.querySelector(".{editor_uid}");
            if (!state || !ta) return null;
            const s = state.s;
            const v = ta.value;
            let pre = "";
            if (s > 0 && v[s - 1] !== "\\n") pre = "\\n";
            const block = "{js_block}";
            const nv = v.substring(0, s) + pre + block + v.substring(s);
            const cp = s + pre.length + block.length;
            ta.value = nv;
            ta.dispatchEvent(new Event("input", {{bubbles: true}}));
            setTimeout(() => {{ ta.focus(); ta.setSelectionRange(cp, cp); state.s = cp; state.e = cp; }}, 30);
            return nv;
        }})();
        ''')
        if new_val is not None:
            ta_ref[0].value = new_val

    with container:
        with ui.element("div").classes("fs-toolbar"):
            # Text formatting
            ui.button(icon="format_bold", on_click=lambda: wrap_selection("**", "**", "bold text")).props("flat dense size=sm").tooltip("Bold (wrap selection)")
            ui.button(icon="format_italic", on_click=lambda: wrap_selection("*", "*", "italic text")).props("flat dense size=sm").tooltip("Italic (wrap selection)")
            ui.button(icon="strikethrough_s", on_click=lambda: wrap_selection("~~", "~~", "text")).props("flat dense size=sm").tooltip("Strikethrough")
            ui.button(icon="code", on_click=lambda: wrap_selection("`", "`", "code")).props("flat dense size=sm").tooltip("Inline code")

            ui.element("div").classes("fs-toolbar-divider")

            # Headings
            ui.button(icon="title", on_click=lambda: insert_at_cursor("## ")).props("flat dense size=sm").tooltip("Heading 2")
            ui.button(icon="text_fields", on_click=lambda: insert_at_cursor("### ")).props("flat dense size=sm").tooltip("Heading 3")

            ui.element("div").classes("fs-toolbar-divider")

            # Lists
            ui.button(icon="format_list_bulleted", on_click=lambda: insert_at_cursor("- ")).props("flat dense size=sm").tooltip("Bullet list")
            ui.button(icon="format_list_numbered", on_click=lambda: insert_at_cursor("1. ")).props("flat dense size=sm").tooltip("Numbered list")
            ui.button(icon="checklist", on_click=lambda: insert_at_cursor("- [ ] ")).props("flat dense size=sm").tooltip("Checklist")

            ui.element("div").classes("fs-toolbar-divider")

            # Block elements
            ui.button(icon="format_quote", on_click=lambda: insert_at_cursor("> ")).props("flat dense size=sm").tooltip("Blockquote")
            ui.button(icon="horizontal_rule", on_click=lambda: insert_at_cursor("---\n")).props("flat dense size=sm").tooltip("Divider")
            ui.button(icon="data_object", on_click=lambda: insert_at_cursor("```\n\n```\n")).props("flat dense size=sm").tooltip("Code block")

            ui.element("div").classes("fs-toolbar-divider")

            # Links & media
            ui.button(icon="link", on_click=lambda: wrap_selection("[", "](url)", "link text")).props("flat dense size=sm").tooltip("Link")
            ui.button(icon="image", on_click=lambda: wrap_selection("![", "](url)", "alt text")).props("flat dense size=sm").tooltip("Image (markdown)")

            # Upload image button
            def open_toolbar_image_upload():
                img_dlg = ui.dialog()
                uploaded_url = [""]
                with img_dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-5 w-[420px]"):
                    with ui.row().classes("items-center gap-2 mb-3"):
                        ui.icon("upload_file", size="20px").classes("text-violet-400")
                        ui.label("Upload Image").classes("text-sm font-semibold")
                        ui.space()
                        ui.button(icon="close", on_click=img_dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")

                    alt_input = ui.input(placeholder="Alt text (optional)").props("dense outlined").classes("w-full mb-2").style(f"background:{SURFACE2};")

                    async def on_toolbar_upload(e):
                        import uuid as _uuid
                        ext = Path(e.file.name).suffix.lower() or ".png"
                        fname = f"{_uuid.uuid4().hex[:12]}{ext}"
                        p = GALLERY_DIR / fname
                        p.write_bytes(await e.file.read())
                        uploaded_url[0] = f"/uploads/gallery/{fname}"
                        ui.notify(f"Uploaded: {e.file.name}", type="positive")

                    ui.upload(
                        label="Drop image here or click to browse",
                        on_upload=on_toolbar_upload,
                        auto_upload=True,
                    ).props("accept='.jpg,.jpeg,.png,.webp,.gif,.svg' flat dense color=purple").classes("w-full").style(
                        f"border:2px dashed rgba(139,92,246,0.3);border-radius:8px;"
                    )

                    with ui.row().classes("mt-3 justify-end gap-2"):
                        ui.button("Cancel", on_click=img_dlg.close).props("flat no-caps size=sm").classes(f"text-[{MUTED}]")

                        def insert_uploaded():
                            if not uploaded_url[0]:
                                ui.notify("Upload an image first", type="warning")
                                return
                            alt = (alt_input.value or "").strip() or "image"
                            insert_at_cursor(f"![{alt}]({uploaded_url[0]})\n")
                            img_dlg.close()

                        ui.button("Insert", icon="add_photo_alternate", on_click=insert_uploaded).props("unelevated color=purple no-caps size=sm")

                img_dlg.open()

            ui.button(icon="upload_file", on_click=open_toolbar_image_upload).props("flat dense size=sm").tooltip("Upload & insert image")

            ui.element("div").classes("fs-toolbar-divider")

            # Special
            ui.button(icon="star", on_click=lambda: insert_at_cursor("**Rating:** /10\n")).props("flat dense size=sm").tooltip("Rating")
            ui.button(icon="warning", on_click=lambda: insert_at_cursor("> **Note:** \n")).props("flat dense size=sm").tooltip("Note callout")

            ui.element("div").classes("fs-toolbar-divider")

            # Preview toggle
            async def toggle_preview():
                await ui.run_javascript(f'''
                (() => {{
                    const pv = document.querySelector(".preview-{editor_uid}");
                    if (pv) {{
                        pv.classList.toggle("active");
                        if (pv.classList.contains("active") && window._pvSetup_{editor_uid}) {{
                            window._pvSetup_{editor_uid}();
                        }}
                    }}
                }})();
                ''')
            ui.button(icon="visibility", on_click=toggle_preview).props("flat dense size=sm").tooltip("Toggle live preview")

    return editor_uid


def open_subnode_editor(state: AppState, section_id: str, subnode_id: str, subnode_label: str):
    """Open an enhanced fullscreen editor for a sub-node with toolbar, sidebar, and writing aids."""
    sn_key = f"{section_id}::{subnode_id}"
    initial = state.sub_node_content.get(sn_key, "")
    parent_label = SECTION_LABELS.get(section_id, section_id.title())

    sn_icon = "notes"
    for sn in state.sub_nodes.get(section_id, []):
        if sn.id == subnode_id:
            sn_icon = sn.icon
            break

    # Sibling sub-nodes for navigation
    siblings = state.sub_nodes.get(section_id, [])
    current_idx = next((i for i, s in enumerate(siblings) if s.id == subnode_id), 0)

    dlg = ui.dialog().props("maximized persistent")
    ta_ref = [None]
    sidebar_ref = [None]
    sidebar_visible = [True]

    def insert_text(text: str):
        if ta_ref[0]:
            cur = ta_ref[0].value or ""
            ta_ref[0].value = cur + ("\n\n" if cur else "") + text

    def open_snippet_picker():
        picker_dlg = ui.dialog()
        snippets = get_all_snippets()
        categories: dict[str, list[Snippet]] = {}
        for s in snippets:
            categories.setdefault(s.category, []).append(s)
        with picker_dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-4 w-[500px] max-h-[80vh] overflow-auto"):
            with ui.row().classes("items-center gap-2 mb-4"):
                ui.icon("text_snippet", size="24px").classes("text-violet-400")
                ui.label("Insert Snippet").classes("text-lg font-semibold")
                ui.space()
                ui.button(icon="close", on_click=picker_dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")
            for cat_name, cat_snippets in categories.items():
                ui.label(cat_name).classes(f"text-xs uppercase font-semibold text-[{MUTED}] mt-3 mb-1")
                for snip in cat_snippets:
                    with ui.row().classes("result-row items-center gap-3 w-full").on("click", lambda _, s=snip: (
                        insert_text(s.text), picker_dlg.close()
                    )):
                        ui.icon("description", size="18px").classes(f"text-[{MUTED}]")
                        with ui.column().classes("gap-0 flex-grow overflow-hidden"):
                            ui.label(snip.name).classes("text-sm font-medium")
                            ui.label(snip.text[:80] + ("..." if len(snip.text) > 80 else "")).classes(f"text-xs text-[{MUTED}] truncate")
        picker_dlg.open()

    def toggle_sidebar():
        sidebar_visible[0] = not sidebar_visible[0]
        if sidebar_ref[0]:
            if sidebar_visible[0]:
                sidebar_ref[0].classes(remove="collapsed")
            else:
                sidebar_ref[0].classes(add="collapsed")

    def save_and_close():
        state.sub_node_content[sn_key] = ta_ref[0].value or "" if ta_ref[0] else ""
        compile_sections(state)
        dlg.close()
        render(state)

    def navigate_sibling(idx: int):
        if 0 <= idx < len(siblings):
            # Save current first
            if ta_ref[0]:
                state.sub_node_content[sn_key] = ta_ref[0].value or ""
            compile_sections(state)
            dlg.close()
            sib = siblings[idx]
            open_subnode_editor(state, section_id, sib.id, sib.label)

    with dlg, ui.element("div").classes("fullscreen-editor"):
        # ── Header ──
        with ui.row().classes(f"w-full h-14 items-center px-6 border-b border-[{BORDER}] shrink-0 bg-[{SURFACE}]"):
            ui.button(icon="arrow_back", on_click=save_and_close).props("flat round").classes("text-zinc-400").tooltip("Save & go back")
            ui.icon("account_tree", size="20px").classes("text-violet-400 ml-2")
            with ui.column().classes("gap-0 ml-2"):
                ui.label(subnode_label).classes("text-lg font-semibold leading-tight")
                with ui.row().classes("items-center gap-1"):
                    ui.icon(SECTION_ICONS.get(section_id, "notes"), size="12px").classes(f"text-[{MUTED}]")
                    ui.label(parent_label).classes(f"text-xs text-[{MUTED}]")
            ui.space()

            # Sibling navigation
            if len(siblings) > 1:
                ui.button(icon="chevron_left", on_click=lambda: navigate_sibling(current_idx - 1)).props(
                    f"flat round size=sm {'disable' if current_idx == 0 else ''}"
                ).classes(f"text-[{MUTED}]").tooltip("Previous sub-section")
                ui.label(f"{current_idx + 1}/{len(siblings)}").classes(f"text-xs text-[{MUTED}]")
                ui.button(icon="chevron_right", on_click=lambda: navigate_sibling(current_idx + 1)).props(
                    f"flat round size=sm {'disable' if current_idx >= len(siblings) - 1 else ''}"
                ).classes(f"text-[{MUTED}]").tooltip("Next sub-section")

            ui.button(icon="text_snippet", on_click=open_snippet_picker).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Snippets")
            ui.button(icon="view_sidebar", on_click=toggle_sidebar).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Toggle sidebar")

        # ── Formatting Toolbar ──
        import random as _rnd
        _editor_uid = f"fsta{_rnd.randint(10000, 99999)}"
        toolbar_container = ui.element("div")
        _build_formatting_toolbar(ta_ref, toolbar_container, editor_uid=_editor_uid)

        # ── Editor Body (textarea + sidebar) ──
        with ui.element("div").classes("fs-editor-body"):
            # Writing area
            with ui.element("div").classes("fs-writing-area"):
                ta_ref[0] = ui.textarea(value=initial, placeholder=f"Write about {subnode_label.lower()}...").props(
                    "borderless autogrow"
                ).classes("flex-grow w-full").style(f"background:{BG};")

            # ── Live Preview Panel ──
            with ui.element("div").classes(f"fs-preview preview-{_editor_uid}").style("position:relative"):
                ui.label("LIVE PREVIEW").classes("fs-preview-label")

            # ── Right Sidebar ──
            sidebar_ref[0] = ui.element("div").classes("fs-sidebar")
            with sidebar_ref[0]:
                # Parent section info
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("PARENT SECTION").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    with ui.row().classes("items-center gap-2"):
                        cat_color = get_section_category_color(section_id)
                        ui.icon(SECTION_ICONS.get(section_id, "notes"), size="18px").style(f"color:{cat_color}")
                        ui.label(parent_label).classes("text-sm font-medium")

                # Sibling sub-nodes
                if len(siblings) > 1:
                    with ui.element("div").classes("fs-sidebar-section"):
                        ui.label("SUB-SECTIONS").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                        for i, sib in enumerate(siblings):
                            is_current = sib.id == subnode_id
                            sib_classes = "items-center gap-2 py-1 px-2 rounded-lg cursor-pointer"
                            if is_current:
                                sib_classes += f" bg-[{ACCENT}]/10"
                            with ui.row().classes(sib_classes).on("click", lambda _, idx=i: navigate_sibling(idx) if not siblings[idx].id == subnode_id else None):
                                ui.icon(sib.icon, size="14px").classes(f"text-[{ACCENT}]" if is_current else f"text-[{MUTED}]")
                                ui.label(sib.label).classes(f"text-xs {'font-semibold' if is_current else ''}")
                                if is_current:
                                    ui.icon("edit", size="12px").classes(f"text-[{ACCENT}] ml-auto")

                # Writing prompts
                prompts = WRITING_PROMPTS.get(section_id, DEFAULT_PROMPTS)
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("WRITING PROMPTS").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    for p in prompts:
                        ui.label(p).classes("fs-prompt-chip").on(
                            "click", lambda _, txt=p: insert_text(f"**{txt}**\n\n")
                        )

                # Quick inserts
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("QUICK INSERT").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    for qi_name, qi_text in QUICK_INSERTS:
                        with ui.row().classes("items-center gap-2 cursor-pointer py-1 px-2 rounded-lg hover:bg-white/5").on(
                            "click", lambda _, t=qi_text: insert_text(t)
                        ):
                            ui.icon("add_circle_outline", size="14px").classes(f"text-[{MUTED}]")
                            ui.label(qi_name).classes("text-xs")

                # Markdown help
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("MARKDOWN REFERENCE").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    for syntax, desc in MARKDOWN_HELP:
                        with ui.row().classes("items-center gap-2 py-0.5"):
                            ui.label(syntax).classes(f"text-xs font-mono text-[{ACCENT}] min-w-[100px]")
                            ui.label(desc).classes(f"text-xs text-[{MUTED}]")

        # ── Footer ──
        with ui.row().classes(f"w-full h-12 items-center px-6 border-t border-[{BORDER}] shrink-0 bg-[{SURFACE}] gap-3"):
            stats_label = ui.label("").classes(f"text-sm text-[{MUTED}]")

            def update_stats():
                text = ta_ref[0].value or "" if ta_ref[0] else ""
                words = len(text.split()) if text.strip() else 0
                chars = len(text)
                lines = text.count("\n") + 1 if text else 0
                stats_label.text = f"{words} words \u00b7 {chars} chars \u00b7 {lines} lines"

            update_stats()
            if ta_ref[0]:
                ta_ref[0].on("update:model-value", lambda _: update_stats())

            ui.space()
            ui.button("Save & Close", icon="check", on_click=save_and_close).props("unelevated color=purple no-caps").classes("px-6")

    dlg.open()


def open_add_subnode_dialog(state: AppState, section_id: str):
    """Dialog to add a new sub-node (pick from built-in or create custom)."""
    dlg = ui.dialog()
    parent_label = SECTION_LABELS.get(section_id, section_id.title())
    existing_ids = {sn.id for sn in state.sub_nodes.get(section_id, [])}

    # Available built-in sub-nodes not yet added
    available_builtins = [
        sn for sn in BUILTIN_SUB_NODES.get(section_id, [])
        if sn.id not in existing_ids
    ]

    def add_builtin(sndef: SubNodeDef):
        if section_id not in state.sub_nodes:
            state.sub_nodes[section_id] = []
        state.sub_nodes[section_id].append(SubNodeDef(sndef.id, sndef.label, sndef.icon, True))
        dlg.close()
        ui.notify(f"Added '{sndef.label}'", type="positive")
        render(state)

    custom_name_ref = {"val": ""}
    custom_icon_ref = {"val": "notes"}

    def add_custom():
        name = custom_name_ref["val"].strip()
        if not name:
            ui.notify("Enter a name", type="warning")
            return
        new_id = f"custom_{uuid.uuid4().hex[:8]}"
        if section_id not in state.sub_nodes:
            state.sub_nodes[section_id] = []
        state.sub_nodes[section_id].append(SubNodeDef(new_id, name, custom_icon_ref["val"] or "notes", False))
        dlg.close()
        ui.notify(f"Added custom sub-node '{name}'", type="positive")
        render(state)

    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl w-[440px] max-h-[80vh]"):
        with ui.row().classes("items-center gap-3 p-5 pb-0"):
            ui.icon("add_box", size="24px").classes("text-violet-400")
            with ui.column().classes("gap-0"):
                ui.label("Add Sub-node").classes("text-lg font-semibold")
                ui.label(f"to {parent_label}").classes(f"text-xs text-[{MUTED}]")
            ui.space()
            ui.button(icon="close", on_click=dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")

        with ui.scroll_area().classes("max-h-[40vh] px-5 pt-3"):
            # Built-in sub-nodes
            if available_builtins:
                with ui.row().classes("items-center gap-2 mb-2"):
                    ui.icon("auto_awesome", size="14px").style(f"color: {ACCENT};")
                    ui.label("Built-in").classes(f"text-xs uppercase font-semibold text-[{MUTED}]")
                with ui.column().classes("gap-1 w-full"):
                    for sndef in available_builtins:
                        with ui.row().classes(
                            "result-row items-center gap-3 w-full py-2 px-3 cursor-pointer rounded-lg"
                        ).on("click", lambda _, s=sndef: add_builtin(s)):
                            ui.icon(sndef.icon, size="18px").style(f"color: {ACCENT};")
                            ui.label(sndef.label).classes("text-sm font-medium flex-grow")
                            ui.icon("add_circle_outline", size="16px").classes(f"text-[{MUTED}]")
            elif section_id in BUILTIN_SUB_NODES:
                with ui.row().classes(f"items-center gap-2 py-2"):
                    ui.icon("check_circle", size="16px").classes("text-green-400")
                    ui.label("All built-in sub-nodes added").classes(f"text-xs text-[{MUTED}]")

            # Custom sub-node creation
            ui.separator().classes(f"my-3 bg-[{BORDER}]")
            with ui.row().classes("items-center gap-2 mb-2"):
                ui.icon("edit_note", size="14px").style(f"color: {GREEN};")
                ui.label("Create Custom").classes(f"text-xs uppercase font-semibold text-[{MUTED}]")

            with ui.column().classes("gap-2 w-full"):
                ui.input(
                    label="Sub-node name",
                    placeholder="e.g., Battery Drain Test",
                    on_change=lambda e: custom_name_ref.__setitem__("val", e.value),
                ).props("dense outlined").classes("w-full")

                # Icon picker (compact)
                SUBNODE_ICON_OPTIONS = [
                    ("notes", "Notes"), ("checklist", "Checklist"), ("science", "Science"),
                    ("bar_chart", "Chart"), ("star", "Star"), ("bolt", "Bolt"),
                    ("lightbulb", "Idea"), ("bug_report", "Bug"), ("favorite", "Heart"),
                    ("build", "Build"), ("timer", "Timer"), ("photo", "Photo"),
                ]
                with ui.row().classes("gap-1 flex-wrap"):
                    for ico, ico_label in SUBNODE_ICON_OPTIONS:
                        is_sel = custom_icon_ref["val"] == ico
                        ui.button(
                            icon=ico,
                            on_click=lambda _, i=ico: custom_icon_ref.__setitem__("val", i),
                        ).props(
                            f"{'unelevated color=purple' if is_sel else 'flat'} round size=xs"
                        ).tooltip(ico_label)

                ui.button(
                    "Create Sub-node",
                    icon="add",
                    on_click=add_custom,
                ).props("unelevated color=purple no-caps").classes("w-full mt-1")

    dlg.open()


def remove_subnode(state: AppState, section_id: str, subnode_id: str):
    """Remove a custom sub-node from a section."""
    subs = state.sub_nodes.get(section_id, [])
    state.sub_nodes[section_id] = [sn for sn in subs if sn.id != subnode_id]
    # Clear content
    sn_key = f"{section_id}::{subnode_id}"
    state.sub_node_content.pop(sn_key, None)
    ui.notify("Sub-node removed", type="info")
    render(state)


def add_all_builtin_subnodes(state: AppState, section_id: str, missing: list[SubNodeDef]):
    """Add all remaining built-in sub-nodes to a section."""
    if section_id not in state.sub_nodes:
        state.sub_nodes[section_id] = []
    for sn in missing:
        state.sub_nodes[section_id].append(SubNodeDef(sn.id, sn.label, sn.icon, True))
    ui.notify(f"Added {len(missing)} sub-nodes", type="positive")
    render(state)


def open_fullscreen_editor(state: AppState, section_id: str):
    """Open an enhanced fullscreen modal for editing a section with toolbar, sidebar, and writing aids."""
    # Redirect image_gallery to its own viewer
    if section_id == "image_gallery":
        open_image_fullscreen_viewer(state)
        return
    dlg = ui.dialog().props("maximized persistent")
    label = SECTION_LABELS.get(section_id, section_id.title())
    r = state.review

    # Determine initial value
    if section_id == "canvas":
        initial = r.body_text
    else:
        initial = state.section_content.get(section_id, "")

    ta_ref = [None]
    sidebar_ref = [None]
    sidebar_visible = [True]

    # Category info for this section
    cat_color = get_section_category_color(section_id)
    section_cats = SECTION_CATEGORIES.get(section_id, ["all"])
    primary_cat = section_cats[0]
    cat_info = CATEGORY_INFO.get(primary_cat, CATEGORY_INFO.get("all", {}))

    # Sub-nodes for this section
    section_subnodes = state.sub_nodes.get(section_id, [])

    def insert_text(text: str):
        if ta_ref[0]:
            cur = ta_ref[0].value or ""
            ta_ref[0].value = cur + ("\n\n" if cur else "") + text

    def open_snippet_picker():
        picker_dlg = ui.dialog()
        snippets = get_all_snippets()
        categories: dict[str, list[Snippet]] = {}
        for s in snippets:
            categories.setdefault(s.category, []).append(s)
        with picker_dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-4 w-[500px] max-h-[80vh] overflow-auto"):
            with ui.row().classes("items-center gap-2 mb-4"):
                ui.icon("text_snippet", size="24px").classes("text-violet-400")
                ui.label("Insert Snippet").classes("text-lg font-semibold")
                ui.space()
                ui.button(icon="close", on_click=picker_dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")
            for cat_name, cat_snippets in categories.items():
                ui.label(cat_name).classes(f"text-xs uppercase font-semibold text-[{MUTED}] mt-3 mb-1")
                for snip in cat_snippets:
                    with ui.row().classes("result-row items-center gap-3 w-full").on("click", lambda _, s=snip: (
                        insert_text(s.text), picker_dlg.close()
                    )):
                        ui.icon("description", size="18px").classes(f"text-[{MUTED}]")
                        with ui.column().classes("gap-0 flex-grow overflow-hidden"):
                            ui.label(snip.name).classes("text-sm font-medium")
                            ui.label(snip.text[:80] + ("..." if len(snip.text) > 80 else "")).classes(f"text-xs text-[{MUTED}] truncate")
        picker_dlg.open()

    def toggle_sidebar():
        sidebar_visible[0] = not sidebar_visible[0]
        if sidebar_ref[0]:
            if sidebar_visible[0]:
                sidebar_ref[0].classes(remove="collapsed")
            else:
                sidebar_ref[0].classes(add="collapsed")

    def save_and_close():
        if ta_ref[0]:
            val = ta_ref[0].value
            if section_id == "canvas":
                r.body_text = val
            else:
                state.section_content[section_id] = val
                compile_sections(state)
        dlg.close()
        render(state)

    def open_subnode_from_sidebar(sn):
        """Save current, close, open sub-node editor."""
        if ta_ref[0]:
            if section_id == "canvas":
                r.body_text = ta_ref[0].value
            else:
                state.section_content[section_id] = ta_ref[0].value or ""
                compile_sections(state)
        dlg.close()
        open_subnode_editor(state, section_id, sn.id, sn.label)

    with dlg, ui.element("div").classes("fullscreen-editor"):
        # ── Header ──
        with ui.row().classes(f"w-full h-14 items-center px-6 border-b border-[{BORDER}] shrink-0 bg-[{SURFACE}]"):
            ui.button(icon="arrow_back", on_click=save_and_close).props("flat round").classes("text-zinc-400").tooltip("Save & go back")
            ui.icon(SECTION_ICONS.get(section_id, "notes"), size="22px").style(f"color:{cat_color}").classes("ml-2")
            ui.label(label).classes("text-lg font-semibold ml-2")

            # Category badge
            if cat_info.get("label"):
                ui.badge(cat_info["label"]).style(
                    f"background:{cat_color}20;color:{cat_color};border:1px solid {cat_color}40;font-size:10px;padding:2px 8px"
                ).classes("ml-2")

            ui.space()
            ui.button(icon="text_snippet", on_click=open_snippet_picker).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Snippets")
            ui.button(icon="view_sidebar", on_click=toggle_sidebar).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400").tooltip("Toggle sidebar")

        # ── Formatting Toolbar ──
        import random as _rnd
        _editor_uid = f"fsta{_rnd.randint(10000, 99999)}"
        toolbar_container = ui.element("div")
        _build_formatting_toolbar(ta_ref, toolbar_container, editor_uid=_editor_uid)

        # ── Editor Body (textarea + sidebar) ──
        with ui.element("div").classes("fs-editor-body"):
            # Writing area
            with ui.element("div").classes("fs-writing-area"):
                ta_ref[0] = ui.textarea(value=initial, placeholder=f"Write your {label.lower()} here...").props(
                    "borderless autogrow"
                ).classes("flex-grow w-full").style(f"background:{BG};")

            # ── Live Preview Panel ──
            with ui.element("div").classes(f"fs-preview preview-{_editor_uid}").style("position:relative"):
                ui.label("LIVE PREVIEW").classes("fs-preview-label")

            # ── Right Sidebar ──
            sidebar_ref[0] = ui.element("div").classes("fs-sidebar")
            with sidebar_ref[0]:
                # Section info card
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("SECTION INFO").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    with ui.row().classes("items-center gap-2 mb-1"):
                        ui.icon(SECTION_ICONS.get(section_id, "notes"), size="18px").style(f"color:{cat_color}")
                        ui.label(label).classes("text-sm font-semibold")
                    if section_id != "canvas":
                        cats_text = ", ".join(SECTION_CATEGORIES.get(section_id, ["all"]))
                        ui.label(f"Categories: {cats_text}").classes(f"text-xs text-[{MUTED}]")
                    # Word count inside section
                    content_words = len((initial or "").split()) if (initial or "").strip() else 0
                    ui.label(f"Current length: {content_words} words").classes(f"text-xs text-[{MUTED}]")

                # Sub-nodes for this section
                if section_subnodes:
                    with ui.element("div").classes("fs-sidebar-section"):
                        ui.label("SUB-SECTIONS").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                        for sn in section_subnodes:
                            sn_key = f"{section_id}::{sn.id}"
                            sn_words = len(state.sub_node_content.get(sn_key, "").split()) if state.sub_node_content.get(sn_key, "").strip() else 0
                            with ui.row().classes("items-center gap-2 py-1 px-2 rounded-lg cursor-pointer hover:bg-white/5").on(
                                "click", lambda _, s=sn: open_subnode_from_sidebar(s)
                            ):
                                ui.icon(sn.icon, size="14px").classes(f"text-[{ACCENT}]")
                                with ui.column().classes("gap-0 flex-grow"):
                                    ui.label(sn.label).classes("text-xs font-medium")
                                    ui.label(f"{sn_words} words").classes(f"text-[10px] text-[{MUTED}]")
                                ui.icon("open_in_new", size="12px").classes(f"text-[{MUTED}]")

                # Writing prompts (section-specific)
                prompts = WRITING_PROMPTS.get(section_id, DEFAULT_PROMPTS)
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("WRITING PROMPTS").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    for p in prompts:
                        ui.label(p).classes("fs-prompt-chip").on(
                            "click", lambda _, txt=p: insert_text(f"**{txt}**\n\n")
                        )

                # Quick inserts
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("QUICK INSERT").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    for qi_name, qi_text in QUICK_INSERTS:
                        with ui.row().classes("items-center gap-2 cursor-pointer py-1 px-2 rounded-lg hover:bg-white/5").on(
                            "click", lambda _, t=qi_text: insert_text(t)
                        ):
                            ui.icon("add_circle_outline", size="14px").classes(f"text-[{MUTED}]")
                            ui.label(qi_name).classes("text-xs")

                # Markdown reference
                with ui.element("div").classes("fs-sidebar-section"):
                    ui.label("MARKDOWN REFERENCE").classes(f"fs-sidebar-section-title text-[{MUTED}]")
                    for syntax, desc in MARKDOWN_HELP:
                        with ui.row().classes("items-center gap-2 py-0.5"):
                            ui.label(syntax).classes(f"text-xs font-mono text-[{ACCENT}] min-w-[100px]")
                            ui.label(desc).classes(f"text-xs text-[{MUTED}]")

        # ── Footer ──
        with ui.row().classes(f"w-full h-12 items-center px-6 border-t border-[{BORDER}] shrink-0 bg-[{SURFACE}] gap-3"):
            stats_label = ui.label("").classes(f"text-sm text-[{MUTED}]")

            def update_stats():
                text = ta_ref[0].value or "" if ta_ref[0] else ""
                words = len(text.split()) if text.strip() else 0
                chars = len(text)
                lines = text.count("\n") + 1 if text else 0
                stats_label.text = f"{words} words \u00b7 {chars} chars \u00b7 {lines} lines"

            update_stats()
            if ta_ref[0]:
                ta_ref[0].on("update:model-value", lambda _: update_stats())

            ui.space()
            ui.button("Save & Close", icon="check", on_click=save_and_close).props("unelevated color=purple no-caps").classes("px-6")

    dlg.open()


def compile_sections(state: AppState):
    """Compile all section content into the review body_text, including sub-nodes."""
    # If the only section is canvas, body_text is managed directly — don't overwrite
    if state.section_order == ["canvas"]:
        return
    parts = []
    for sid in state.section_order:
        if sid in ("pros_cons", "canvas", "image_gallery"):
            continue
        content = state.section_content.get(sid, "").strip()
        lbl = SECTION_LABELS.get(sid, sid.title())

        # Gather sub-node content
        sub_parts = []
        for sn in state.sub_nodes.get(sid, []):
            sn_key = f"{sid}::{sn.id}"
            sn_text = state.sub_node_content.get(sn_key, "").strip()
            if sn_text:
                sub_parts.append(f"### {sn.label}\n\n{sn_text}")

        if content or sub_parts:
            section_text = f"## {lbl}"
            if content:
                section_text += f"\n\n{content}"
            if sub_parts:
                section_text += "\n\n" + "\n\n".join(sub_parts)
            parts.append(section_text)

    # Image gallery → markdown images
    gallery_images = _get_gallery_images(state)
    if gallery_images:
        img_lines = ["## Image Gallery\n"]
        for img in gallery_images:
            alt = img.get("alt", "") or img.get("caption", "")
            caption = img.get("caption", "")
            img_lines.append(f"![{alt}]({img.get('url', '')})")
            if caption:
                img_lines.append(f"*{caption}*")
            img_lines.append("")
        parts.append("\n".join(img_lines))

    state.review.body_text = "\n\n".join(parts)


# ─── Helpers ─────────────────────────────────────────────────────────
def step_indicator(current: int, state: AppState = None):
    steps = ["Domain", "Product", "Template", "Write"]
    with ui.row().classes("items-center gap-1"):
        for i, lbl in enumerate(steps, 1):
            active = i <= current
            is_current = i == current
            clickable = i < current and state is not None
            with ui.row().classes("items-center gap-1" + (" cursor-pointer" if clickable else "")):
                bg = "bg-violet-500" if is_current else (f"bg-[{BORDER}]" if not active else "bg-violet-800")
                step_el = ui.element("div").classes(f"w-7 h-7 rounded-full {bg} flex items-center justify-center" + (" hover:ring-2 hover:ring-violet-400" if clickable else ""))
                if clickable:
                    step_el.on("click", lambda _, s=i: go_step(state, s))
                with step_el:
                    ui.label(str(i)).classes(f"text-xs font-semibold {'text-white' if active else f'text-[{MUTED}]'}")
                step_lbl = ui.label(lbl).classes(f"text-xs {'text-violet-400' if active else f'text-[{MUTED}]'} mr-2")
                if clickable:
                    step_lbl.on("click", lambda _, s=i: go_step(state, s))
                if i < 4:
                    line_color = "bg-violet-700" if i < current else f"bg-[{BORDER}]"
                    ui.element("div").classes(f"w-6 h-0.5 {line_color}")


def go_step(state: AppState, s: int):
    state.step = s
    render(state)


def go_home(state: AppState):
    """Navigate home with a save prompt if user has unsaved work."""
    has_content = (
        (state.review.title or "").strip()
        or (state.review.body_text or "").strip()
        or any(v.strip() for v in state.section_content.values() if v)
    )
    if not has_content:
        state.step = 1
        render(state)
        return

    dlg = ui.dialog()
    with dlg, ui.card().classes(f"bg-[{SURFACE}] p-6 w-96"):
        with ui.row().classes("items-center gap-3 mb-4"):
            ui.icon("warning", size="28px").classes("text-amber-400")
            ui.label("Unsaved Changes").classes("text-lg font-semibold")
        ui.label("Do you want to save your work before going home?").classes(f"text-sm text-[{MUTED}] mb-6")
        with ui.row().classes("justify-end gap-2 w-full"):
            def discard():
                dlg.close()
                state.step = 1
                render(state)
            def save_and_go():
                dlg.close()
                is_classic = "classic_editor" in state.section_order
                if is_classic:
                    save_classic(state)
                else:
                    do_save(state)
                state.step = 1
                render(state)
            ui.button("Discard", on_click=discard).props("flat no-caps").classes("text-red-400")
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
            ui.button("Save & Go", icon="save", on_click=save_and_go).props("unelevated color=purple no-caps")
    dlg.open()


def switch_score(r: Review, val: str, state: AppState):
    r.scoring_mode = ScoringMode(val)
    render(state)


# set_ss is no longer used - slider handlers are inline with rebuild


def do_save(state: AppState):
    try:
        compile_sections(state)
        # Save editor state to review
        state.review.editor_section_order = state.section_order.copy()
        state.review.editor_section_content = state.section_content.copy()
        state.review.editor_section_positions = state.section_positions.copy()
        state.review.editor_node_colors = state.node_colors.copy()
        state.review.editor_template_id = state.selected_template.id if state.selected_template else ""
        # Save sub-node state
        state.review.editor_sub_nodes = {
            sid: [sn.to_dict() for sn in subs]
            for sid, subs in state.sub_nodes.items()
        }
        state.review.editor_sub_node_content = state.sub_node_content.copy()
        p = save_review(state.review)
        ui.notify(f"Saved: {p.name}", type="positive")
    except Exception as ex:
        ui.notify(f"Save failed: {ex}", type="negative")


def do_export(state: AppState, fmt: str):
    try:
        compile_sections(state)
        r = state.review
        safe = (r.title or "review").replace(" ", "_")[:40]
        if fmt == "md":
            dl(export_markdown(r), f"{safe}.md", "text/markdown")
        elif fmt == "html":
            dl(export_html(r), f"{safe}.html", "text/html")
        elif fmt == "txt":
            dl(export_plain_text(r), f"{safe}.txt", "text/plain")
        elif fmt == "pdf":
            pdf_bytes = export_pdf(r, UPLOADS)
            ui.download(f"data:application/pdf;base64,{base64.b64encode(pdf_bytes).decode()}", f"{safe}.pdf")
            ui.notify("PDF exported!", type="positive")
        elif fmt == "png":
            b = generate_social_card(r)
            ui.download(f"data:image/png;base64,{base64.b64encode(b).decode()}", f"{safe}_card.png")
            ui.notify("Social card exported!", type="positive")
    except Exception as ex:
        ui.notify(f"Export failed: {ex}", type="negative")


def dl(content: str, name: str, mime: str):
    ui.download(f"data:{mime};base64,{base64.b64encode(content.encode()).decode()}", name)
    ui.notify(f"Exported {name}", type="positive")


def open_scoring_systems(state: AppState):
    """Dialog to manage custom scoring systems."""
    dlg = ui.dialog()
    
    def refresh_content():
        content_container.clear()
        with content_container:
            all_systems = get_all_scoring_systems()
            builtin_ids = {s.id for s in BUILTIN_SCORING_SYSTEMS}
            
            # Built-in systems
            ui.label("Built-in Systems").classes(f"text-sm uppercase tracking-wider text-[{MUTED}] font-semibold mb-2")
            for sys in BUILTIN_SCORING_SYSTEMS:
                with ui.row().classes(f"w-full items-center gap-3 p-3 rounded-lg bg-[{BG}] mb-2"):
                    ui.icon("tune", size="20px").classes("text-violet-400")
                    with ui.column().classes("flex-grow gap-0"):
                        ui.label(sys.name).classes("text-sm font-medium")
                        ui.label(f"{len(sys.categories)} categories • {sys.description}").classes(f"text-xs text-[{MUTED}]")
                    # Show weights
                    with ui.row().classes("gap-1 shrink-0"):
                        for cat in sys.categories[:3]:
                            ui.badge(f"{cat.name[:8]}:{int(cat.weight*100)}%").props("outline").classes("text-xs")
                        if len(sys.categories) > 3:
                            ui.badge(f"+{len(sys.categories)-3}").props("outline").classes("text-xs")
            
            # Custom systems
            custom_systems = load_custom_scoring_systems()
            if custom_systems:
                ui.label("Your Custom Systems").classes(f"text-sm uppercase tracking-wider text-[{MUTED}] font-semibold mt-4 mb-2")
                for sys in custom_systems:
                    with ui.row().classes(f"w-full items-center gap-3 p-3 rounded-lg bg-[{BG}] mb-2"):
                        ui.icon("analytics", size="20px").classes("text-green-400")
                        with ui.column().classes("flex-grow gap-0"):
                            ui.label(sys.name).classes("text-sm font-medium")
                            ui.label(f"{len(sys.categories)} categories • {sys.description or 'Custom scoring'}").classes(f"text-xs text-[{MUTED}]")
                        with ui.row().classes("gap-1 shrink-0"):
                            for cat in sys.categories[:3]:
                                ui.badge(f"{cat.name[:8]}:{int(cat.weight*100)}%").props("outline").classes("text-xs")
                            if len(sys.categories) > 3:
                                ui.badge(f"+{len(sys.categories)-3}").props("outline").classes("text-xs")
                        ui.button(icon="edit", on_click=lambda _, s=sys: open_edit_scoring_system(s, dlg, refresh_content)).props("flat round size=sm").classes(f"text-[{MUTED}]")
                        ui.button(icon="delete", on_click=lambda _, s=sys: (delete_custom_scoring_system(s.id), refresh_content())).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-red-400")
    
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[640px] max-h-[80vh]"):
        with ui.row().classes("items-center gap-3 mb-4"):
            ui.icon("leaderboard", size="28px").classes("text-violet-400")
            ui.label("Scoring Systems").classes("text-xl font-semibold")
            ui.space()
            ui.button("Create New", icon="add", on_click=lambda: open_create_scoring_system(dlg, refresh_content)).props("unelevated color=purple size=sm no-caps")
        
        ui.label("Define custom scoring categories and weights for your reviews.").classes(f"text-sm text-[{MUTED}] mb-4")
        
        with ui.scroll_area().classes("h-96 w-full"):
            content_container = ui.column().classes("gap-0 w-full pr-2")
        
        refresh_content()
        
        with ui.row().classes("justify-end mt-4"):
            ui.button("Close", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
    
    dlg.open()


def open_create_scoring_system(parent_dlg, refresh_callback):
    """Dialog to create a new custom scoring system."""
    dlg = ui.dialog()
    
    categories: list[dict] = [{"name": "Category 1", "weight": 0.50}, {"name": "Category 2", "weight": 0.50}]
    
    def refresh_categories():
        cat_container.clear()
        with cat_container:
            total_weight = sum(c["weight"] for c in categories)
            for i, cat in enumerate(categories):
                with ui.row().classes("w-full items-center gap-2 mb-2"):
                    ui.input(value=cat["name"], on_change=lambda e, idx=i: categories.__setitem__(idx, {**categories[idx], "name": e.value})).props("dense outlined").classes("flex-grow")
                    
                    def make_weight_handler(idx):
                        def handler(e):
                            categories[idx]["weight"] = float(e.value) / 100
                            refresh_categories()
                        return handler
                    
                    ui.number(value=int(cat["weight"] * 100), min=1, max=100, suffix="%", on_change=make_weight_handler(i)).props("dense outlined").classes("w-24")
                    ui.button(icon="close", on_click=lambda _, idx=i: (categories.pop(idx), refresh_categories())).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-red-400")
            
            # Show total
            total_pct = sum(c["weight"] for c in categories) * 100
            color = "text-green-400" if abs(total_pct - 100) < 1 else "text-yellow-400"
            ui.label(f"Total: {total_pct:.0f}%").classes(f"text-sm font-semibold {color} mt-2")
    
    def add_category():
        remaining = 1.0 - sum(c["weight"] for c in categories)
        categories.append({"name": f"Category {len(categories) + 1}", "weight": max(0.05, remaining)})
        refresh_categories()
    
    def save_system():
        name = name_input.value.strip()
        if not name:
            ui.notify("Please enter a name", type="warning")
            return
        if len(categories) < 1:
            ui.notify("Add at least one category", type="warning")
            return
        
        # Normalize weights to sum to 1.0
        total = sum(c["weight"] for c in categories)
        normalized_cats = [ScoringCategory(c["name"], c["weight"] / total) for c in categories]
        
        new_system = ScoringSystem(
            id=str(uuid.uuid4()),
            name=name,
            description=desc_input.value.strip(),
            categories=normalized_cats
        )
        
        systems = load_custom_scoring_systems()
        systems.append(new_system)
        save_custom_scoring_systems(systems)
        
        dlg.close()
        ui.notify(f"Scoring system '{name}' created!", type="positive")
        refresh_callback()
    
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[520px]"):
        ui.label("Create Scoring System").classes("text-xl font-semibold mb-4")
        
        with ui.row().classes("gap-3 w-full mb-3"):
            name_input = ui.input(label="Name", placeholder="My Scoring System").classes("flex-1")
            desc_input = ui.input(label="Description", placeholder="Optional description").classes("flex-1")
        
        ui.label("Categories & Weights").classes(f"text-sm text-[{MUTED}] mb-2")
        
        cat_container = ui.column().classes("w-full")
        refresh_categories()
        
        ui.button("Add Category", icon="add", on_click=add_category).props("flat size=sm no-caps color=purple").classes("mt-2")
        
        with ui.row().classes("justify-end gap-3 mt-5"):
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
            ui.button("Create", icon="check", on_click=save_system).props("unelevated color=purple no-caps")
    
    dlg.open()


def open_edit_scoring_system(system: ScoringSystem, parent_dlg, refresh_callback):
    """Dialog to edit an existing custom scoring system."""
    dlg = ui.dialog()
    
    categories: list[dict] = [{"name": c.name, "weight": c.weight} for c in system.categories]
    
    def refresh_categories():
        cat_container.clear()
        with cat_container:
            for i, cat in enumerate(categories):
                with ui.row().classes("w-full items-center gap-2 mb-2"):
                    ui.input(value=cat["name"], on_change=lambda e, idx=i: categories.__setitem__(idx, {**categories[idx], "name": e.value})).props("dense outlined").classes("flex-grow")
                    
                    def make_weight_handler(idx):
                        def handler(e):
                            categories[idx]["weight"] = float(e.value) / 100
                            refresh_categories()
                        return handler
                    
                    ui.number(value=int(cat["weight"] * 100), min=1, max=100, suffix="%", on_change=make_weight_handler(i)).props("dense outlined").classes("w-24")
                    ui.button(icon="close", on_click=lambda _, idx=i: (categories.pop(idx), refresh_categories())).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-red-400")
            
            total_pct = sum(c["weight"] for c in categories) * 100
            color = "text-green-400" if abs(total_pct - 100) < 1 else "text-yellow-400"
            ui.label(f"Total: {total_pct:.0f}%").classes(f"text-sm font-semibold {color} mt-2")
    
    def add_category():
        remaining = 1.0 - sum(c["weight"] for c in categories)
        categories.append({"name": f"Category {len(categories) + 1}", "weight": max(0.05, remaining)})
        refresh_categories()
    
    def save_system():
        name = name_input.value.strip()
        if not name:
            ui.notify("Please enter a name", type="warning")
            return
        if len(categories) < 1:
            ui.notify("Add at least one category", type="warning")
            return
        
        total = sum(c["weight"] for c in categories)
        normalized_cats = [ScoringCategory(c["name"], c["weight"] / total) for c in categories]
        
        updated_system = ScoringSystem(
            id=system.id,
            name=name,
            description=desc_input.value.strip(),
            categories=normalized_cats
        )
        
        systems = load_custom_scoring_systems()
        systems = [s for s in systems if s.id != system.id]
        systems.append(updated_system)
        save_custom_scoring_systems(systems)
        
        dlg.close()
        ui.notify(f"Scoring system '{name}' updated!", type="positive")
        refresh_callback()
    
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[520px]"):
        ui.label("Edit Scoring System").classes("text-xl font-semibold mb-4")
        
        with ui.row().classes("gap-3 w-full mb-3"):
            name_input = ui.input(label="Name", value=system.name).classes("flex-1")
            desc_input = ui.input(label="Description", value=system.description).classes("flex-1")
        
        ui.label("Categories & Weights").classes(f"text-sm text-[{MUTED}] mb-2")
        
        cat_container = ui.column().classes("w-full")
        refresh_categories()
        
        ui.button("Add Category", icon="add", on_click=add_category).props("flat size=sm no-caps color=purple").classes("mt-2")
        
        with ui.row().classes("justify-end gap-3 mt-5"):
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
            ui.button("Save", icon="check", on_click=save_system).props("unelevated color=purple no-caps")
    
    dlg.open()


def open_theme_selector(state: AppState):
    """Open theme selector dialog."""
    dlg = ui.dialog()
    current_theme = state.get_theme()
    
    def apply_theme(theme: AppTheme):
        state.set_theme(theme.id)
        dlg.close()
        # Apply theme immediately via JavaScript
        ui.run_javascript(apply_theme_js(theme))
        ui.notify(f"Theme changed to {theme.name}", type="positive")
    
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-96"):
        ui.label("Choose Theme").classes("text-xl font-semibold mb-1")
        ui.label("Select a color theme for the app").classes(f"text-sm text-[{MUTED}] mb-4")
        
        with ui.column().classes("gap-2 w-full"):
            for theme in THEMES:
                is_current = theme.id == current_theme.id
                with ui.row().classes(
                    f"items-center gap-4 p-3 rounded-xl cursor-pointer transition-all {'bg-white/10 ring-1 ring-violet-500' if is_current else 'hover:bg-white/5'}"
                ).on("click", lambda _, t=theme: apply_theme(t)):
                    # Color preview squares
                    with ui.row().classes("gap-1"):
                        ui.element("div").style(f"width: 20px; height: 20px; border-radius: 4px; background: {theme.bg};")
                        ui.element("div").style(f"width: 20px; height: 20px; border-radius: 4px; background: {theme.surface};")
                        ui.element("div").style(f"width: 20px; height: 20px; border-radius: 4px; background: {theme.accent};")
                    ui.label(theme.name).classes(f"text-sm font-medium {'text-violet-400' if is_current else ''}")
                    ui.space()
                    if is_current:
                        ui.icon("check_circle", size="20px").classes("text-violet-400")
        
        with ui.row().classes("justify-end mt-4"):
            ui.button("Close", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
    
    dlg.open()


def open_settings(state: AppState):
    dlg = ui.dialog()

    cfg = load_config()
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[480px]"):
        ui.label("API Settings").classes("text-xl font-semibold mb-1")
        ui.label("These keys are saved globally and work for all domains.").classes(f"text-sm text-[{MUTED}] mb-4")

        with ui.column().classes("gap-3 w-full"):
            ui.label("IGDB (Video Games)").classes(f"text-xs uppercase text-[{MUTED}] font-semibold")
            igdb_id = ui.input("Client ID", value=cfg.get("igdb_client_id", "")).props("dense outlined").classes("w-full")
            igdb_sec = ui.input("Client Secret", value=cfg.get("igdb_client_secret", ""), password=True, password_toggle_button=True).props("dense outlined").classes("w-full")

            ui.label("Rawg.io (Fallback)").classes(f"text-xs uppercase text-[{MUTED}] font-semibold mt-2")
            rawg = ui.input("API Key", value=cfg.get("rawg_key", "")).props("dense outlined").classes("w-full")

            ui.label("TMDB (Movies)").classes(f"text-xs uppercase text-[{MUTED}] font-semibold mt-2")
            tmdb = ui.input("API Key", value=cfg.get("tmdb_key", "")).props("dense outlined").classes("w-full")

        def save():
            cfg = load_config()  # preserve existing keys (e.g. theme_id)
            cfg.update({
                "igdb_client_id": igdb_id.value,
                "igdb_client_secret": igdb_sec.value,
                "rawg_key": rawg.value,
                "tmdb_key": tmdb.value,
            })
            save_config(cfg)
            # Update state
            state.igdb_client_id = igdb_id.value
            state.igdb_client_secret = igdb_sec.value
            state.rawg_key = rawg.value
            state.tmdb_key = tmdb.value
            dlg.close()
            ui.notify("API keys saved globally", type="positive")

        with ui.row().classes("justify-end gap-3 mt-5"):
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
            ui.button("Save", icon="save", on_click=save).props("unelevated color=purple no-caps")

    dlg.open()


def open_template_creator(state: AppState):
    """Dialog to create a new custom template from scratch."""
    dlg = ui.dialog()
    
    name_input = None
    icon_input = None
    selected_sections: list[str] = []
    section_container = None
    
    def toggle_section(section_key: str, checkbox):
        if checkbox.value:
            if section_key not in selected_sections:
                selected_sections.append(section_key)
        else:
            if section_key in selected_sections:
                selected_sections.remove(section_key)
    
    def save_template():
        name = name_input.value.strip() if name_input.value else ""
        if not name:
            ui.notify("Please enter a template name", type="warning")
            return
        if len(selected_sections) == 0:
            ui.notify("Please select at least one section", type="warning")
            return
        
        icon = icon_input.value.strip() if icon_input.value else "📝"
        
        # Load existing custom templates
        templates = load_custom_templates()
        
        # Check for duplicate name
        if any(t.name == name for t in templates):
            ui.notify("A template with this name already exists", type="warning")
            return
        
        # Create new template
        new_template = ReviewTemplate(
            id=str(uuid.uuid4()),
            name=name,
            description=f"{len(selected_sections)} sections",
            icon=icon,
            sections=selected_sections.copy()
        )
        templates.append(new_template)
        save_custom_templates(templates)
        
        dlg.close()
        ui.notify(f"Template '{name}' created!", type="positive")
        render(state)
    
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[600px] max-h-[80vh]"):
        ui.label("Create Custom Template").classes("text-xl font-semibold mb-4")
        
        with ui.row().classes("gap-4 w-full mb-4"):
            name_input = ui.input(label="Template Name", placeholder="My Custom Template").classes("flex-1")
            icon_input = ui.input(label="Icon", placeholder="📝").classes("w-20")
        
        ui.label("Select Sections").classes(f"text-sm text-[{MUTED}] mb-2")
        
        with ui.scroll_area().classes(f"h-64 w-full border border-[{BORDER}] rounded-lg p-2"):
            section_container = ui.column().classes("gap-1 w-full")
            with section_container:
                # Group by domain category for better organization
                for cat_key in ["all", "Video Game", "Movie", "Book", "Tech Hardware", "Other"]:
                    ci = CATEGORY_INFO[cat_key]
                    cat_sections = [
                        sid for sid, cats in SECTION_CATEGORIES.items()
                        if cats[0] == cat_key and sid not in ("canvas", "classic_editor")
                    ]
                    if not cat_sections:
                        continue
                    with ui.row().classes("items-center gap-2 mt-2 mb-1"):
                        ui.element("div").style(f"width:8px;height:8px;border-radius:50%;background:{ci['color']};")
                        ui.label(ci["label"]).classes(f"text-xs uppercase font-semibold").style(f"color:{ci['color']};")
                    for key in cat_sections:
                        label = SECTION_LABELS.get(key, key.title())
                        icon = SECTION_ICONS.get(key, "notes")
                        with ui.row().classes("items-center gap-3 w-full py-1"):
                            cb = ui.checkbox(on_change=lambda e, k=key: toggle_section(k, e.sender))
                            ui.icon(icon, size="18px").classes(f"text-[{MUTED}]")
                            ui.label(label).classes("text-sm")
        
        with ui.row().classes("justify-end gap-3 mt-5"):
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
            ui.button("Create Template", icon="add", on_click=save_template).props("unelevated color=purple no-caps")

    dlg.open()


def open_add_section_dialog(state: AppState):
    """Dialog to add a new section, organized by domain category."""
    dlg = ui.dialog()
    current_sections = set(state.section_order)
    domain_value = state.review.domain.value
    grouped = get_sections_for_domain(domain_value)
    current_tab = {"value": "recommended"}
    search_query = {"value": ""}
    content_area = None

    def add_section(section_key: str):
        if section_key not in state.section_order:
            state.section_order.append(section_key)
            if section_key not in state.section_content:
                state.section_content[section_key] = ""
            if section_key not in state.section_positions:
                max_y = 0
                for pos in state.section_positions.values():
                    max_y = max(max_y, pos.get('y', 0) + pos.get('h', 200))
                state.section_positions[section_key] = {'x': 20, 'y': max_y + 20, 'w': 380, 'h': 200}
            # Initialize built-in sub-nodes for the new section
            defaults = get_default_sub_nodes(section_key)
            if defaults and section_key not in state.sub_nodes:
                state.sub_nodes[section_key] = defaults
            dlg.close()
            ui.notify(f"Added '{SECTION_LABELS.get(section_key, section_key)}'", type="positive")
            render(state)

    def render_section_row(key: str):
        """Render a single section row with category badges."""
        if key in current_sections:
            return  # already in review
        label = SECTION_LABELS.get(key, key.title())
        # Filter by search query
        q = search_query["value"].lower().strip()
        if q and q not in label.lower() and q not in key.lower():
            return
        icon = SECTION_ICONS.get(key, "notes")
        cats = SECTION_CATEGORIES.get(key, ["all"])
        cat_color = get_section_category_color(key)

        with ui.row().classes("result-row items-center gap-3 w-full py-2 px-3 cursor-pointer rounded-lg").on(
            "click", lambda _, k=key: add_section(k)
        ):
            ui.icon(icon, size="20px").style(f"color: {cat_color};")
            ui.label(label).classes("text-sm font-medium flex-grow")
            # Show category badges for cross-domain sections
            if "all" not in cats and len(cats) > 1:
                for cat in cats[:3]:
                    ci = CATEGORY_INFO.get(cat, CATEGORY_INFO["all"])
                    ui.element("div").style(
                        f"width:8px;height:8px;border-radius:50%;background:{ci['color']};flex-shrink:0;"
                    ).tooltip(ci["label"])
            ui.icon("add_circle_outline", size="18px").classes(f"text-[{MUTED}] shrink-0")

    def render_section_group(title: str, section_ids: list[str], group_color: str, group_icon: str):
        """Render a labeled group of sections."""
        available = [s for s in section_ids if s not in current_sections]
        if not available:
            return
        with ui.row().classes("items-center gap-2 mt-3 mb-1"):
            ui.icon(group_icon, size="16px").style(f"color: {group_color};")
            ui.label(title).classes(f"text-xs uppercase font-semibold tracking-wider").style(f"color: {group_color};")
            ui.badge(str(len(available))).props("outline").classes("text-xs").style(f"color: {group_color}; border-color: {group_color};")
        for key in available:
            render_section_row(key)

    def refresh_content():
        if not content_area:
            return
        content_area.clear()
        with content_area:
            tab = current_tab["value"]
            domain_info = CATEGORY_INFO.get(domain_value, CATEGORY_INFO["all"])
            q = search_query["value"].lower().strip()

            # When searching, show all matching sections regardless of tab
            if q:
                all_section_keys = list(SECTION_LABELS.keys())
                matching = [
                    k for k in all_section_keys
                    if k not in current_sections
                    and k not in ("canvas", "classic_editor")
                    and (q in SECTION_LABELS.get(k, k).lower() or q in k.lower())
                ]
                if matching:
                    render_section_group("Search Results", matching, ACCENT, "search")
                else:
                    with ui.column().classes("items-center py-8"):
                        ui.icon("search_off", size="40px").classes(f"text-[{MUTED}] opacity-50")
                        ui.label(f'No sections matching "{search_query["value"]}"').classes(f"text-sm text-[{MUTED}]")
                return

            if tab == "recommended":
                # Show recommended + universal for this domain
                render_section_group(
                    f"{domain_info['label']} Sections",
                    grouped["recommended"],
                    domain_info["color"],
                    domain_info["icon"]
                )
                render_section_group(
                    "Universal Sections",
                    grouped["universal"],
                    CATEGORY_INFO["all"]["color"],
                    "apps"
                )
                if grouped["shared"]:
                    render_section_group(
                        "Also Available",
                        grouped["shared"],
                        MUTED,
                        "add_box"
                    )
            elif tab == "all":
                # Show everything by domain
                for cat_key in ["all", "Video Game", "Movie", "Book", "Tech Hardware", "Other"]:
                    ci = CATEGORY_INFO[cat_key]
                    cat_sections = [
                        sid for sid, cats in SECTION_CATEGORIES.items()
                        if cat_key in cats and sid not in ("canvas", "classic_editor")
                    ]
                    render_section_group(ci["label"], cat_sections, ci["color"], ci["icon"])
            elif tab == "tech":
                tech_sections = [
                    sid for sid, cats in SECTION_CATEGORIES.items()
                    if "Tech Hardware" in cats and sid not in ("canvas", "classic_editor")
                ]
                render_section_group(
                    "Tech Hardware Sections",
                    tech_sections,
                    CATEGORY_INFO["Tech Hardware"]["color"],
                    "memory"
                )

            # Check if truly nothing available
            any_available = any(
                s not in current_sections
                for group in grouped.values()
                for s in group
            )
            if not any_available:
                with ui.column().classes("items-center py-8"):
                    ui.icon("check_circle", size="40px").classes("text-green-400")
                    ui.label("All relevant sections added!").classes(f"text-sm text-[{MUTED}]")

    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl w-[540px] max-h-[80vh]"):
        # Header
        with ui.row().classes("items-center gap-3 p-5 pb-0"):
            ui.icon("add_box", size="28px").classes("text-violet-400")
            ui.label("Add Section").classes("text-xl font-semibold")
            ui.space()
            ui.button(icon="close", on_click=dlg.close).props("flat round size=sm").classes(f"text-[{MUTED}]")

        # Domain indicator
        di = CATEGORY_INFO.get(domain_value, CATEGORY_INFO["all"])
        with ui.row().classes("items-center gap-2 px-5 mt-2"):
            ui.icon(di["icon"], size="16px").style(f"color: {di['color']};")
            ui.label(f"Reviewing: {domain_value}").classes(f"text-sm text-[{MUTED}]")

        # Search bar
        def on_search(e):
            search_query["value"] = e.value or ""
            refresh_content()

        with ui.row().classes(f"px-5 pt-3 w-full"):
            ui.input(placeholder="Search sections...", on_change=on_search).props(
                'dense outlined clearable'
            ).classes("w-full").style(
                f"border-radius: 10px;"
            ).props('icon="search"')

        # Tabs
        with ui.row().classes(f"gap-1 px-5 pt-3"):
            def switch_tab(t: str):
                current_tab["value"] = t
                rebuild_tabs()
                refresh_content()

            tab_container = ui.row().classes("gap-1")

            def rebuild_tabs():
                tab_container.clear()
                with tab_container:
                    for tid, tlbl, ticon in [
                        ("recommended", "For You", "recommend"),
                        ("all", "All Sections", "apps"),
                        ("tech", "Tech", "memory"),
                    ]:
                        is_active = current_tab["value"] == tid
                        ui.button(tlbl, icon=ticon, on_click=lambda _, t=tid: switch_tab(t)).props(
                            f"{'unelevated color=purple' if is_active else 'flat'} no-caps dense"
                        ).classes("rounded-md")

            rebuild_tabs()

        # Scrollable content
        with ui.scroll_area().classes("h-[50vh] px-5 pb-4"):
            content_area = ui.column().classes("gap-0 w-full")

        refresh_content()

    dlg.open()


def open_save_template_dialog(state: AppState):
    """Dialog to save the current section order as a new template."""
    dlg = ui.dialog()
    
    name_input = None
    icon_input = None
    
    def save_template():
        name = name_input.value.strip() if name_input.value else ""
        if not name:
            ui.notify("Please enter a template name", type="warning")
            return
        if len(state.section_order) == 0:
            ui.notify("No sections to save", type="warning")
            return
        
        icon = icon_input.value.strip() if icon_input.value else "📝"
        
        # Load existing custom templates
        templates = load_custom_templates()
        
        # Check for duplicate name
        if any(t.name == name for t in templates):
            ui.notify("A template with this name already exists", type="warning")
            return
        
        # Create new template from current section order
        new_template = ReviewTemplate(
            id=str(uuid.uuid4()),
            name=name,
            description=f"{len(state.section_order)} sections",
            icon=icon,
            sections=state.section_order.copy()
        )
        templates.append(new_template)
        save_custom_templates(templates)
        
        dlg.close()
        ui.notify(f"Template '{name}' saved!", type="positive")
    
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-6 w-[480px]"):
        ui.label("Save as Template").classes("text-xl font-semibold mb-4")
        
        ui.label(f"This will save your current {len(state.section_order)} sections as a reusable template.").classes(f"text-sm text-[{MUTED}] mb-4")
        
        # Show preview of sections
        with ui.row().classes("flex-wrap gap-2 mb-4"):
            for key in state.section_order:
                label = SECTION_LABELS.get(key, key.title())
                ui.badge(label).props("outline").classes(f"text-[{MUTED}]")
        
        with ui.row().classes("gap-4 w-full mb-4"):
            name_input = ui.input(label="Template Name", placeholder="My Review Style").classes("flex-1")
            icon_input = ui.input(label="Icon", placeholder="📝").classes("w-20")
        
        with ui.row().classes("justify-end gap-3 mt-2"):
            ui.button("Cancel", on_click=dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
            ui.button("Save Template", icon="bookmark_add", on_click=save_template).props("unelevated color=purple no-caps")

    dlg.open()


def open_preview(state: AppState):
    """Show a structured preview of the review with section ordering."""
    compile_sections(state)
    r = state.review
    dlg = ui.dialog().props("maximized")
    
    # Local copy of section order for preview reordering
    preview_order = state.section_order.copy()
    content_container = None
    current_tab = {"value": "sections"}
    
    def refresh_preview():
        """Refresh the preview content with current order."""
        if not content_container:
            return
        content_container.clear()
        with content_container:
            if current_tab["value"] == "sections":
                render_sections_view()
            else:
                render_full_text_view()
    
    def move_section(section_id: str, direction: int):
        """Move a section up or down in the preview order."""
        if section_id not in preview_order:
            return
        idx = preview_order.index(section_id)
        new_idx = idx + direction
        if 0 <= new_idx < len(preview_order):
            preview_order[idx], preview_order[new_idx] = preview_order[new_idx], preview_order[idx]
            refresh_preview()
    
    def apply_order():
        """Apply the preview order to the main state."""
        state.section_order = preview_order.copy()
        ui.notify("Section order applied", type="positive")
    
    def render_sections_view():
        """Render the sections view with reordering controls."""
        # Cover and title section
        with ui.row().classes("gap-6 items-start"):
            if r.cover_image_path:
                ui.image(r.cover_image_path).classes("w-48 h-64 object-cover rounded-xl shrink-0")
            with ui.column().classes("gap-2"):
                ui.label(r.title or "Untitled Review").classes("text-3xl font-bold")
                if r.release_date:
                    ui.label(f"Released: {r.release_date}").classes(f"text-sm text-[{MUTED}]")
                if r.channel_name:
                    ui.label(f"By {r.channel_name}").classes(f"text-sm text-[{ACCENT}]")
                
                # Domain-specific fields
                with ui.row().classes("flex-wrap gap-2 mt-2"):
                    for k, v in r.domain_fields.items():
                        if v:
                            ui.badge(f"{k}: {v}").props("outline").classes(f"text-[{MUTED}]")
        
        ui.separator().classes(f"bg-[{BORDER}]")
        
        # Reorder hint
        with ui.row().classes("items-center gap-2 mb-2"):
            ui.icon("swap_vert", size="18px").classes(f"text-[{MUTED}]")
            ui.label("Drag sections or use arrows to reorder").classes(f"text-sm text-[{MUTED}]")
            ui.space()
            ui.button("Apply Order", icon="check", on_click=apply_order).props("flat dense no-caps").classes("text-violet-400")
        
        # Sections content with reorder controls
        for i, section_id in enumerate(preview_order):
            # Canvas section uses r.body_text instead of section_content
            if section_id == "canvas":
                canvas_text = r.body_text.strip()
                if not canvas_text:
                    continue
                label = SECTION_LABELS.get(section_id, section_id.title())
                icon = SECTION_ICONS.get(section_id, "notes")
                with ui.element("div").classes(f"bg-[{SURFACE}] rounded-xl p-6 preview-section"):
                    with ui.row().classes("items-center gap-2 mb-3"):
                        ui.icon(icon, size="20px").classes("text-violet-400")
                        ui.label(label).classes("text-lg font-semibold")
                        ui.space()
                        ui.badge(f"#{i+1}").props("outline").classes(f"text-[{MUTED}]")
                    ui.markdown(canvas_text).classes("max-w-none").style(f"color: {TEXT};")
                continue
            
            content = state.section_content.get(section_id, "").strip()
            # Check if section has sub-node content even if main content is empty
            has_subnode_content = any(
                state.sub_node_content.get(f"{section_id}::{sn.id}", "").strip()
                for sn in state.sub_nodes.get(section_id, [])
            )
            if section_id != "pros_cons" and section_id != "image_gallery" and not content and not has_subnode_content:
                continue
            # For image_gallery, check if there are any images
            if section_id == "image_gallery":
                gallery_imgs = _get_gallery_images(state)
                if not gallery_imgs:
                    continue
            
            label = SECTION_LABELS.get(section_id, section_id.title())
            icon = SECTION_ICONS.get(section_id, "notes")
            
            with ui.element("div").classes(f"bg-[{SURFACE}] rounded-xl p-6 preview-section"):
                # Section header with reorder buttons
                with ui.row().classes("items-center gap-2 mb-3"):
                    with ui.column().classes("gap-0"):
                        ui.button(icon="keyboard_arrow_up", on_click=lambda _, sid=section_id: move_section(sid, -1)).props("flat round dense size=xs").classes(f"text-[{MUTED}]")
                        ui.button(icon="keyboard_arrow_down", on_click=lambda _, sid=section_id: move_section(sid, 1)).props("flat round dense size=xs").classes(f"text-[{MUTED}]")
                    ui.icon(icon, size="20px").classes("text-violet-400")
                    ui.label(label).classes("text-lg font-semibold")
                    ui.space()
                    ui.badge(f"#{i+1}").props("outline").classes(f"text-[{MUTED}]")
                
                # Section content
                if section_id == "pros_cons":
                    with ui.row().classes("gap-8"):
                        with ui.column().classes("flex-1 gap-2"):
                            ui.label("✓ Pros").classes("text-green-400 font-semibold mb-2")
                            for pro in r.pros:
                                if pro:
                                    ui.label(f"• {pro}").classes("text-sm")
                        with ui.column().classes("flex-1 gap-2"):
                            ui.label("✗ Cons").classes("text-red-400 font-semibold mb-2")
                            for con in r.cons:
                                if con:
                                    ui.label(f"• {con}").classes("text-sm")
                elif section_id == "image_gallery":
                    # Image gallery preview
                    gallery_imgs = _get_gallery_images(state)
                    with ui.element("div").style(
                        "display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px;"
                    ):
                        for img_data in gallery_imgs:
                            with ui.element("div").style(
                                f"border-radius:12px;overflow:hidden;border:1px solid {BORDER};background:rgba(0,0,0,0.3);"
                            ):
                                if img_data.get("url"):
                                    ui.image(img_data["url"]).classes("w-full").style("aspect-ratio:16/10;object-fit:cover;")
                                cap = img_data.get("caption", "")
                                if cap:
                                    ui.label(cap).classes(f"text-xs text-[{MUTED}] px-3 py-2")
                else:
                    if content:
                        ui.markdown(content).classes("max-w-none").style(f"color: {TEXT};")

                # Sub-nodes rendered as sub-titles
                section_subnodes = state.sub_nodes.get(section_id, [])
                rendered_any_subnode = False
                for sn in section_subnodes:
                    sn_key = f"{section_id}::{sn.id}"
                    sn_text = state.sub_node_content.get(sn_key, "").strip()
                    if sn_text:
                        if not rendered_any_subnode:
                            ui.separator().classes(f"my-3 bg-[{BORDER}]")
                            rendered_any_subnode = True
                        with ui.row().classes("items-center gap-2 mt-3 mb-1"):
                            ui.icon(sn.icon, size="16px").classes("text-violet-400")
                            ui.label(sn.label).classes(f"text-base font-semibold")
                        ui.markdown(sn_text).classes("max-w-none ml-6").style(f"color: {TEXT};")
        
        ui.separator().classes(f"bg-[{BORDER}]")
        
        # Score section
        with ui.element("div").classes(f"bg-[{SURFACE}] rounded-xl p-6"):
            ui.label("Final Score").classes("text-lg font-semibold mb-4")
            with ui.row().classes("items-center gap-6"):
                score_display = r.final_score_display()
                ui.label(score_display).classes("text-5xl font-bold text-green-400")
                
                if r.scoring_mode == ScoringMode.SMART and r.sub_scores:
                    with ui.column().classes("gap-2 flex-grow"):
                        for ss in r.sub_scores:
                            with ui.row().classes("items-center gap-2 w-full"):
                                ui.label(ss.name).classes(f"text-sm w-32 text-[{MUTED}]")
                                ui.linear_progress(value=ss.value / 10).props("color=purple").classes("flex-grow h-2 rounded")
                                ui.label(f"{ss.value:.1f}").classes("text-sm w-10 text-right text-violet-400")
    
    def render_full_text_view():
        """Render the full compiled text view."""
        # Build the full article text
        full_text = f"# {r.title or 'Untitled Review'}\n\n"
        
        if r.channel_name:
            full_text += f"*By {r.channel_name}*\n\n"
        
        if r.release_date:
            full_text += f"**Release Date:** {r.release_date}\n\n"
        
        # Domain fields
        field_parts = [f"**{k}:** {v}" for k, v in r.domain_fields.items() if v]
        if field_parts:
            full_text += " | ".join(field_parts) + "\n\n"
        
        full_text += "---\n\n"
        
        # Compile sections in order
        for section_id in preview_order:
            if section_id == "canvas":
                canvas_text = r.body_text.strip()
                if canvas_text:
                    full_text += f"## {SECTION_LABELS.get(section_id, 'Your Review')}\n\n{canvas_text}\n\n"
                continue
            
            label = SECTION_LABELS.get(section_id, section_id.title())
            content = state.section_content.get(section_id, "").strip()
            
            if section_id == "pros_cons":
                full_text += f"## {label}\n\n"
                if r.pros:
                    full_text += "**Pros:**\n"
                    for pro in r.pros:
                        if pro:
                            full_text += f"- {pro}\n"
                    full_text += "\n"
                if r.cons:
                    full_text += "**Cons:**\n"
                    for con in r.cons:
                        if con:
                            full_text += f"- {con}\n"
                    full_text += "\n"
            elif content:
                full_text += f"## {label}\n\n{content}\n\n"
            elif section_id == "image_gallery":
                gallery_imgs = _get_gallery_images(state)
                if gallery_imgs:
                    full_text += f"## {label}\n\n"
                    for img_data in gallery_imgs:
                        alt = img_data.get("alt", "") or img_data.get("caption", "")
                        caption = img_data.get("caption", "")
                        full_text += f"![{alt}]({img_data.get('url', '')})\n"
                        if caption:
                            full_text += f"*{caption}*\n"
                        full_text += "\n"

            # Sub-node content in full text view
            section_subnodes = state.sub_nodes.get(section_id, [])
            for sn in section_subnodes:
                sn_key = f"{section_id}::{sn.id}"
                sn_text = state.sub_node_content.get(sn_key, "").strip()
                if sn_text:
                    full_text += f"### {sn.label}\n\n{sn_text}\n\n"
        
        # Score
        full_text += "---\n\n"
        full_text += f"## Final Score: {r.final_score_display()}\n\n"
        
        if r.scoring_mode == ScoringMode.SMART and r.sub_scores:
            for ss in r.sub_scores:
                full_text += f"- **{ss.name}:** {ss.value:.1f}/10\n"
        
        # Display
        with ui.element("div").classes(f"bg-[{SURFACE}] rounded-xl p-8"):
            with ui.row().classes("items-center gap-2 mb-4"):
                ui.icon("article", size="24px").classes("text-violet-400")
                ui.label("Full Article View").classes("text-lg font-semibold")
                ui.space()
                
                def copy_text():
                    ui.run_javascript(f"navigator.clipboard.writeText({json.dumps(full_text)})")
                    ui.notify("Copied to clipboard", type="positive")
                
                ui.button("Copy", icon="content_copy", on_click=copy_text).props("flat dense no-caps").classes("text-violet-400")
            
            ui.markdown(full_text).classes("max-w-none").style(f"color: {TEXT};")
    
    with dlg, ui.card().classes(f"bg-[{BG}] w-full h-full overflow-auto"):
        # Header
        header_container = ui.row().classes(f"w-full p-4 bg-[{SURFACE}] border-b border-[{BORDER}] items-center gap-4 sticky top-0 z-10")
        
        def rebuild_header():
            header_container.clear()
            with header_container:
                ui.button(icon="close", on_click=dlg.close).props("flat round").classes(f"text-[{MUTED}]")
                ui.label("Review Preview").classes("text-xl font-semibold")
                ui.space()
                
                # Tab buttons
                def switch_tab(tab: str):
                    current_tab["value"] = tab
                    rebuild_header()
                    refresh_preview()
                
                with ui.row().classes(f"gap-1 bg-[{SURFACE2}] p-1 rounded-lg"):
                    ui.button("Sections", icon="view_list", on_click=lambda: switch_tab("sections")).props(
                        f"{'unelevated color=purple' if current_tab['value'] == 'sections' else 'flat'} no-caps dense"
                    ).classes("rounded-md")
                    ui.button("Full Text", icon="article", on_click=lambda: switch_tab("full_text")).props(
                        f"{'unelevated color=purple' if current_tab['value'] == 'full_text' else 'flat'} no-caps dense"
                    ).classes("rounded-md")
                
                ui.space()
                ui.badge(r.domain.value).props("color=purple outline")
        
        rebuild_header()
        
        # Content container
        content_container = ui.column().classes("max-w-4xl mx-auto p-8 gap-6")
        with content_container:
            render_sections_view()
    
    dlg.open()


def open_snippets(state: AppState, target_section: str = None):
    """
    Open the snippet manager dialog.
    If target_section is provided, snippets are inserted into that section.
    Otherwise, user chooses the target section.
    """
    dlg = ui.dialog()
    content_container = None
    current_tab = {"value": "browse"}
    
    def refresh_content():
        if not content_container:
            return
        content_container.clear()
        with content_container:
            if current_tab["value"] == "browse":
                render_browse_tab()
            elif current_tab["value"] == "manage":
                render_manage_tab()
            else:
                render_create_tab()
    
    def insert_to_section(snippet_text: str, section_id: str):
        """Insert snippet into a specific section."""
        if section_id == "canvas":
            state.review.body_text = (state.review.body_text + "\n\n" + snippet_text) if state.review.body_text else snippet_text
        else:
            current = state.section_content.get(section_id, "")
            state.section_content[section_id] = (current + "\n\n" + snippet_text) if current else snippet_text
        compile_sections(state)
        dlg.close()
        ui.notify(f"Snippet inserted into {SECTION_LABELS.get(section_id, section_id)}", type="positive")
        render(state)
    
    def render_browse_tab():
        """Render the browse/insert snippets tab."""
        snippets = get_all_snippets()
        
        # Group by category
        categories: dict[str, list[Snippet]] = {}
        for s in snippets:
            if s.category not in categories:
                categories[s.category] = []
            categories[s.category].append(s)
        
        # Section selector if no target specified
        selected_section = {"value": target_section or (state.section_order[0] if state.section_order else "canvas")}
        
        if not target_section:
            ui.label("Insert into section:").classes(f"text-sm text-[{MUTED}] mb-2")
            section_options = {sid: SECTION_LABELS.get(sid, sid.title()) for sid in state.section_order if sid != "pros_cons"}
            if not section_options:
                section_options = {"canvas": "Canvas"}
            ui.select(
                section_options,
                value=selected_section["value"],
                on_change=lambda e: selected_section.__setitem__("value", e.value)
            ).props("dense outlined").classes("w-full mb-4")
        
        # Snippets list
        for cat_name in sorted(categories.keys()):
            cat_snippets = categories[cat_name]
            with ui.expansion(cat_name, icon="folder").classes("w-full"):
                for snip in cat_snippets:
                    is_custom = not snip.id.startswith("builtin_")
                    with ui.row().classes("result-row items-center gap-3 w-full"):
                        ui.icon("description", size="18px").classes(f"text-[{MUTED}]")
                        with ui.column().classes("gap-0 flex-grow overflow-hidden").on("click", lambda _, s=snip: insert_to_section(s.text, selected_section["value"])):
                            ui.label(snip.name).classes("text-sm font-medium cursor-pointer")
                            ui.label(snip.text[:60] + ("..." if len(snip.text) > 60 else "")).classes(f"text-xs text-[{MUTED}] truncate cursor-pointer")
                        if is_custom:
                            ui.badge("Custom").props("outline").classes(f"text-xs text-[{MUTED}]")
        
        if not snippets:
            with ui.column().classes("items-center py-8"):
                ui.icon("text_snippet", size="40px").classes(f"text-[{MUTED}]")
                ui.label("No snippets yet").classes(f"text-[{MUTED}]")
    
    def render_manage_tab():
        """Render the manage snippets tab (view/edit/delete)."""
        custom_snippets = load_custom_snippets()
        
        ui.label("Your Custom Snippets").classes("text-sm font-semibold mb-3")
        
        if not custom_snippets:
            with ui.column().classes("items-center py-6"):
                ui.icon("add_circle", size="40px").classes(f"text-[{MUTED}]")
                ui.label("No custom snippets yet").classes(f"text-[{MUTED}]")
                ui.button("Create One", icon="add", on_click=lambda: (current_tab.__setitem__("value", "create"), refresh_content())).props("flat no-caps").classes("text-violet-400 mt-2")
        else:
            for snip in custom_snippets:
                with ui.row().classes(f"items-center gap-3 p-3 rounded-lg bg-[{SURFACE2}] mb-2 w-full"):
                    with ui.column().classes("gap-0 flex-grow overflow-hidden"):
                        ui.label(snip.name).classes("text-sm font-medium")
                        ui.label(snip.text[:50] + ("..." if len(snip.text) > 50 else "")).classes(f"text-xs text-[{MUTED}] truncate")
                        ui.label(f"Category: {snip.category}").classes(f"text-xs text-[{MUTED}]")
                    ui.button(icon="edit", on_click=lambda _, s=snip: open_edit_snippet_dialog(s)).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-violet-400")
                    ui.button(icon="delete", on_click=lambda _, s=snip: confirm_delete_snippet(s)).props("flat round size=sm").classes(f"text-[{MUTED}] hover:text-red-400")
        
        ui.separator().classes(f"bg-[{BORDER}] my-4")
        
        ui.label("Built-in Snippets").classes(f"text-sm font-semibold text-[{MUTED}] mb-3")
        for snip in BUILTIN_SNIPPETS:
            with ui.row().classes(f"items-center gap-3 p-2 rounded-lg w-full"):
                ui.icon("lock", size="16px").classes(f"text-[{MUTED}]")
                with ui.column().classes("gap-0 flex-grow overflow-hidden"):
                    ui.label(snip.name).classes(f"text-sm text-[{MUTED}]")
    
    def open_edit_snippet_dialog(snippet: Snippet):
        """Open dialog to edit a custom snippet."""
        edit_dlg = ui.dialog()
        
        with edit_dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-5 w-96"):
            ui.label("Edit Snippet").classes("text-lg font-semibold mb-3")
            
            name_input = ui.input("Name", value=snippet.name).props("dense outlined").classes("w-full mb-2")
            category_input = ui.input("Category", value=snippet.category).props("dense outlined").classes("w-full mb-2")
            text_input = ui.textarea("Snippet Text", value=snippet.text).props("outlined autogrow").classes("w-full mb-3")
            
            def save_changes():
                if not name_input.value.strip():
                    ui.notify("Name is required", type="warning")
                    return
                if not text_input.value.strip():
                    ui.notify("Snippet text is required", type="warning")
                    return
                update_custom_snippet(
                    snippet.id,
                    name_input.value.strip(),
                    text_input.value.strip(),
                    category_input.value.strip() or "Custom"
                )
                edit_dlg.close()
                ui.notify("Snippet updated", type="positive")
                refresh_content()
            
            with ui.row().classes("justify-end gap-2"):
                ui.button("Cancel", on_click=edit_dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
                ui.button("Save", icon="check", on_click=save_changes).props("unelevated color=purple no-caps")
        
        edit_dlg.open()
    
    def confirm_delete_snippet(snippet: Snippet):
        """Confirm deletion of a custom snippet."""
        confirm_dlg = ui.dialog()
        
        with confirm_dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl p-5 w-80"):
            ui.label("Delete Snippet?").classes("text-lg font-semibold mb-2")
            ui.label(f'Are you sure you want to delete "{snippet.name}"?').classes(f"text-sm text-[{MUTED}] mb-4")
            
            with ui.row().classes("justify-end gap-2"):
                ui.button("Cancel", on_click=confirm_dlg.close).props("flat no-caps").classes(f"text-[{MUTED}]")
                def do_delete():
                    delete_custom_snippet(snippet.id)
                    confirm_dlg.close()
                    ui.notify("Snippet deleted", type="info")
                    refresh_content()
                ui.button("Delete", icon="delete", on_click=do_delete).props("unelevated color=red no-caps")
        
        confirm_dlg.open()
    
    def render_create_tab():
        """Render the create new snippet tab."""
        ui.label("Create New Snippet").classes("text-sm font-semibold mb-3")
        
        name_input = ui.input("Snippet Name", placeholder="e.g., My Custom Disclosure").props("dense outlined").classes("w-full mb-2")
        category_input = ui.input("Category", value="Custom", placeholder="e.g., Disclosures, Notes, etc.").props("dense outlined").classes("w-full mb-2")
        text_input = ui.textarea("Snippet Text", placeholder="Enter the snippet content here...").props("outlined autogrow").classes("w-full mb-3")
        
        # Quick templates
        ui.label("Quick Templates:").classes(f"text-xs text-[{MUTED}] mb-2")
        with ui.row().classes("gap-2 flex-wrap mb-4"):
            templates = [
                ("Italic Note", "*[Note: ]*"),
                ("Bold Header", "**Header:**"),
                ("Disclaimer", "*Disclaimer: *"),
                ("Editor's Note", "*[Editor's Note: ]*"),
            ]
            for tpl_name, tpl_text in templates:
                ui.button(tpl_name, on_click=lambda _, t=tpl_text: text_input.__setattr__("value", t)).props("flat dense no-caps size=sm").classes(f"text-[{MUTED}]")
        
        def create_snippet():
            name = name_input.value.strip() if name_input.value else ""
            text = text_input.value.strip() if text_input.value else ""
            category = category_input.value.strip() if category_input.value else "Custom"
            
            if not name:
                ui.notify("Please enter a snippet name", type="warning")
                return
            if not text:
                ui.notify("Please enter snippet text", type="warning")
                return
            
            add_custom_snippet(name, text, category)
            ui.notify(f"Snippet '{name}' created!", type="positive")
            # Switch to browse tab
            current_tab["value"] = "browse"
            refresh_content()
        
        with ui.row().classes("justify-end gap-2"):
            ui.button("Cancel", on_click=lambda: (current_tab.__setitem__("value", "browse"), refresh_content())).props("flat no-caps").classes(f"text-[{MUTED}]")
            ui.button("Create Snippet", icon="add", on_click=create_snippet).props("unelevated color=purple no-caps")
    
    with dlg, ui.card().classes(f"bg-[{SURFACE}] border border-[{BORDER}] rounded-2xl w-[560px] max-h-[85vh]"):
        # Header
        with ui.row().classes("items-center gap-3 p-4 border-b border-[{BORDER}]"):
            ui.icon("text_snippet", size="28px").classes("text-violet-400")
            ui.label("Snippet Manager").classes("text-xl font-semibold")
            ui.space()
            ui.button(icon="close", on_click=dlg.close).props("flat round").classes(f"text-[{MUTED}]")
        
        # Tabs
        with ui.row().classes(f"gap-1 px-4 pt-3"):
            def switch_tab(tab: str):
                current_tab["value"] = tab
                refresh_content()
            
            ui.button("Browse", icon="search", on_click=lambda: switch_tab("browse")).props(
                f"{'unelevated color=purple' if current_tab['value'] == 'browse' else 'flat'} no-caps dense"
            )
            ui.button("Manage", icon="settings", on_click=lambda: switch_tab("manage")).props(
                f"{'unelevated color=purple' if current_tab['value'] == 'manage' else 'flat'} no-caps dense"
            )
            ui.button("Create New", icon="add", on_click=lambda: switch_tab("create")).props(
                f"{'unelevated color=purple' if current_tab['value'] == 'create' else 'flat'} no-caps dense"
            )
        
        # Content
        content_container = ui.column().classes("p-4 overflow-auto max-h-[60vh]")
        with content_container:
            render_browse_tab()
    
    dlg.open()


# ─── Entry ───────────────────────────────────────────────────────────
if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="ReviewCraft", port=8080, dark=True, reload=False, favicon="📝")
