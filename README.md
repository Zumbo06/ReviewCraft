# 📝 ReviewCraft

A powerful, modern review editor built with Python and NiceGUI. Write professional reviews for games, movies, books, tech hardware, and more — with a node-based canvas, classic word processor mode, smart scoring, and rich export options.

---

## ✨ Features

### Multi-Domain Reviews
Create reviews for five different content types, each with tailored fields and section suggestions:

| Domain | Specific Fields |
|--------|----------------|
| 🎮 Video Game | Developer, Platform, Playtime, Performance |
| 🎬 Movie | Director, Cast, Cinematography, Runtime |
| 📚 Book | Author, Genre, Pacing, Page Count |
| 💻 Tech Hardware | Manufacturer, Category, Price, Specs |
| 📦 Other | Creator, Category, Release Year, Notes |

### Review Templates
Choose from **6 built-in templates** or create your own:

- **Standard Review** — Intro, body, pros/cons, verdict
- **Quick Take** — Short and concise format
- **Deep Dive** — Comprehensive multi-section analysis
- **Comparison** — Side-by-side comparison layout
- **Freeform Canvas** — Blank canvas, total freedom
- **Classic Mode** — Traditional word processor style

---

## 🖊️ Two Editor Modes

### Canvas Editor
A node-based editor where each section is a **draggable card** on a free-position canvas.

- Drag-and-drop section nodes with free positioning
- 8 node color presets (Purple, Blue, Green, Orange, Pink, Cyan, Red)
- Sub-node system for organizing content hierarchically
- Rich formatting toolbar with live preview
- Snippets library for quick text insertion
- Sidebar with cover image, scoring, word count, and more

### Classic Editor
A traditional word processor experience with a paginated page layout.

- White page canvas with configurable dimensions
- Rich text formatting: bold, italic, headings, blockquotes, lists, links
- Custom font color picker with hex input
- Inline image support with resize handles and alignment options
- Typography optimized for readability (Georgia, 12pt, 1.8 line-height)

---

## 📊 Smart Scoring System

Two scoring modes to fit your style:

- **Manual** — Enter any score format you want (e.g. "8.5/10", "A+", "★★★★")
- **Smart** — Weighted sub-score sliders (0–10) that auto-calculate a final score

**4 built-in scoring presets:**

| Preset | Categories |
|--------|-----------|
| Standard Game Score | Gameplay 30%, Visuals 20%, Story 20%, Audio 15%, Value 15% |
| Standard Movie Score | Acting 25%, Direction 25%, Cinematography 20%, Script 15%, Soundtrack 15% |
| Simple 3-Point | Quality 40%, Entertainment 35%, Value 25% |
| Detailed 10-Point | 10 weighted categories covering all aspects |

Create, edit, and save your own custom scoring systems.

---

## 🔍 Product Search & API Integration

Search for products directly within the app. ReviewCraft integrates with multiple APIs:

| Provider | Domain | Source |
|----------|--------|--------|
| IGDB | Video Games | Twitch/IGDB API |
| RAWG | Video Games (fallback) | RAWG API |
| TMDB | Movies | The Movie Database |
| Google Books | Books | Google Books API |
| Open Library | Books (fallback) | Open Library |

Search results auto-fill title, cover image, release date, and domain-specific fields.

---

## 📤 Export Options

Export your finished review in multiple formats:

| Format | Description |
|--------|-------------|
| 📄 Markdown (`.md`) | Structured markdown with full formatting |
| 🌐 HTML (`.html`) | Styled HTML document ready to publish |
| 📝 Plain Text (`.txt`) | Clean, readable text |
| 📑 PDF (`.pdf`) | Professional PDF with images and layout |
| 🖼️ Social Card (`.png`) | Auto-generated shareable image card |

---

## 🎨 Themes

6 built-in dark themes to match your style:

- 🟣 **Midnight Purple** — Default dark theme
- 🔵 **Ocean Blue** — Deep blue tones
- 🟢 **Forest Green** — Natural green palette
- 🟠 **Sunset Orange** — Warm orange accents
- 🩷 **Rose Pink** — Soft pink highlights
- ⚪ **Classic Slate** — Neutral gray tones

---

## 🖼️ Image Gallery

- Upload and manage review images
- Fullscreen image viewer with captions
- Drag to reorder images
- Edit captions and alt text
- Images included in exports

---

## 📋 Additional Features

- **40+ section types** organized by domain category with search
- **Pros & Cons editor** with dedicated UI
- **Sub-node system** for organizing content within sections
- **Snippet library** for reusable text blocks
- **In-app preview** with section reordering
- **Auto-save protection** — prompted before leaving unsaved work
- **Home button** on every page for quick navigation
- **Word count & section stats** in the editor sidebar
- **Save & load reviews** as JSON files with full editor state
- **Custom templates** — save and reuse your own section layouts

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.10+** — [Download](https://www.python.org/downloads/)

### Quick Setup (Windows)

1. **Clone or download** the project
2. **Run setup:**
   ```
   setup.bat
   ```
3. **Start the app:**
   ```
   run.bat
   ```
4. Open your browser at **http://localhost:8080**

### Manual Setup

```bash
# Create virtual environment
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the app
python main.py
```

The app will open at **http://localhost:8080**.

---

## ⚙️ Configuration

### API Keys (Optional)

To enable product search, add your API keys in the in-app **API Settings** dialog or edit `config.json`:

```json
{
  "tmdb_api_key": "your-tmdb-key",
  "igdb_client_id": "your-igdb-client-id",
  "igdb_client_secret": "your-igdb-secret",
  "rawg_api_key": "your-rawg-key",
  "google_books_api_key": "your-google-books-key"
}
```

- **TMDB** — Get a free key at [themoviedb.org](https://www.themoviedb.org/settings/api)
- **IGDB** — Register at [Twitch Dev](https://dev.twitch.tv/console/apps)
- **RAWG** — Get a key at [rawg.io](https://rawg.io/apidocs)
- **Google Books** — [Google Cloud Console](https://console.cloud.google.com/)

Product search works without API keys using fallback providers (Open Library for books, RAWG for games).

---

## 📁 Project Structure

```
ReviewCraft/
├── main.py              # Main application (UI, editors, preview)
├── models.py            # Data models (Review, domains, scoring)
├── api_services.py      # API integrations (IGDB, TMDB, etc.)
├── export_engine.py     # Export formats (MD, HTML, PDF, etc.)
├── requirements.txt     # Python dependencies
├── config.json          # API keys configuration
├── setup.bat            # Windows setup script
├── run.bat              # Windows run script
├── uploads/             # Uploaded images
│   └── gallery/         # Image gallery files
├── reviews/             # Saved review files
└── screenshots/         # App screenshots (for README)
```

---

## 🛠️ Tech Stack

- **[NiceGUI](https://nicegui.io/)** — Python-based web UI framework
- **[Pillow](https://pillow.readthedocs.io/)** — Image processing & social card generation
- **[httpx](https://www.python-httpx.org/)** — Async HTTP client for API calls
- **Tailwind CSS** — Utility-first styling
- **Quasar** — Material Design components

---


## 📄 License

This project is for personal use.

---

**Made with ❤️ and Python**
