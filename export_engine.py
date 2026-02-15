"""Export engine – Markdown, HTML, Plain Text, PDF, and Social Card (PNG) generation."""

from __future__ import annotations

import html
import re
import textwrap
from io import BytesIO
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from models import Review


# ====================================================================
# Text exports
# ====================================================================

def _pros_cons_md(review: Review) -> str:
    lines: list[str] = []
    if review.pros:
        lines.append("### ✅ Pros")
        for p in review.pros:
            lines.append(f"- {p}")
        lines.append("")
    if review.cons:
        lines.append("### ❌ Cons")
        for c in review.cons:
            lines.append(f"- {c}")
        lines.append("")
    return "\n".join(lines)


def export_markdown(review: Review) -> str:
    md: list[str] = []
    md.append(f"# {review.title or 'Untitled Review'}")
    md.append("")

    # Domain fields
    for key, val in review.domain_fields.items():
        if val:
            md.append(f"**{key}:** {val}  ")
    if review.release_date:
        md.append(f"**Release Date:** {review.release_date}  ")
    md.append("")

    # Body
    if review.body_text:
        md.append(review.body_text)
        md.append("")

    # Pros / Cons
    md.append(_pros_cons_md(review))

    # Score
    md.append(f"## Final Verdict: {review.final_score_display()}")
    md.append("")

    if review.channel_name:
        md.append(f"*— {review.channel_name}*")

    return "\n".join(md)


def export_html(review: Review) -> str:
    title = html.escape(review.title or "Untitled Review")
    lines: list[str] = [
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f"<title>{title}</title>",
        "<style>",
        "*{box-sizing:border-box;margin:0;padding:0;}",
        "body{font-family:'Segoe UI',system-ui,-apple-system,sans-serif;max-width:760px;margin:0 auto;padding:2rem 1.5rem;color:#e2e8f0;background:#0f172a;line-height:1.7;}",
        "h1{font-size:2.25rem;margin-bottom:.5rem;color:#f1f5f9;letter-spacing:-0.02em;}",
        "h2{font-size:1.4rem;color:#a78bfa;margin:2rem 0 1rem 0;padding-bottom:.5rem;border-bottom:1px solid #1e293b;}",
        "h3{font-size:1.1rem;color:#c4b5fd;margin:1.5rem 0 .75rem 0;}",
        "p{margin:0.75rem 0;color:#cbd5e1;}",
        "strong{color:#f1f5f9;}",
        "em{color:#94a3b8;}",
        "a{color:#818cf8;text-decoration:none;}a:hover{text-decoration:underline;}",
        "hr{border:none;border-top:1px solid #1e293b;margin:2rem 0;}",
        ".meta{color:#64748b;font-size:.9rem;margin-bottom:1.5rem;padding:1rem;background:#1e293b;border-radius:8px;}",
        ".meta strong{color:#94a3b8;}",
        ".pros-cons{display:flex;gap:2rem;margin:1rem 0;}",
        ".pros-cons > div{flex:1;padding:1rem;border-radius:8px;}",
        ".pros-col{background:rgba(34,197,94,0.08);border:1px solid rgba(34,197,94,0.2);}",
        ".cons-col{background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.2);}",
        ".pros-col h3{color:#4ade80;}.cons-col h3{color:#f87171;}",
        "ul{padding-left:1.25rem;margin:.5rem 0;}",
        "li{margin:.35rem 0;color:#cbd5e1;}",
        ".verdict{text-align:center;padding:2rem;background:linear-gradient(135deg,#1e1b4b 0%,#0f172a 100%);border-radius:12px;border:1px solid #312e81;margin-top:2rem;}",
        ".verdict .score{font-size:3rem;font-weight:800;color:#4ade80;letter-spacing:-0.03em;}",
        ".verdict .label{font-size:.9rem;color:#64748b;text-transform:uppercase;letter-spacing:0.1em;}",
        ".brand{font-style:italic;color:#475569;margin-top:2rem;text-align:center;padding-top:1rem;border-top:1px solid #1e293b;}",
        "</style></head><body>",
        f"<h1>{title}</h1>",
        '<div class="meta">',
    ]
    for key, val in review.domain_fields.items():
        if val:
            lines.append(f"<strong>{html.escape(key)}:</strong> {html.escape(val)}<br>")
    if review.release_date:
        lines.append(f"<strong>Release Date:</strong> {html.escape(review.release_date)}")
    lines.append("</div>")

    if review.body_text:
        # Convert markdown-style headers and formatting
        import re
        for para in review.body_text.split("\n\n"):
            para = para.strip()
            if not para:
                continue
            if para.startswith("## "):
                lines.append(f"<h2>{html.escape(para[3:])}</h2>")
            elif para.startswith("### "):
                lines.append(f"<h3>{html.escape(para[4:])}</h3>")
            elif para.startswith("# "):
                lines.append(f"<h2>{html.escape(para[2:])}</h2>")
            elif para.startswith("---"):
                lines.append("<hr>")
            else:
                # Handle bold/italic inline
                escaped = html.escape(para)
                escaped = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', escaped)
                escaped = re.sub(r'\*(.+?)\*', r'<em>\1</em>', escaped)
                lines.append(f"<p>{escaped}</p>")

    if review.pros or review.cons:
        lines.append('<div class="pros-cons">')
        if review.pros:
            lines.append('<div class="pros-col"><h3>✓ Pros</h3><ul>')
            for p in review.pros:
                if p:
                    lines.append(f"  <li>{html.escape(p)}</li>")
            lines.append("</ul></div>")
        if review.cons:
            lines.append('<div class="cons-col"><h3>✗ Cons</h3><ul>')
            for c in review.cons:
                if c:
                    lines.append(f"  <li>{html.escape(c)}</li>")
            lines.append("</ul></div>")
        lines.append("</div>")

    lines.append(f'<div class="verdict"><div class="label">Final Verdict</div><div class="score">{html.escape(review.final_score_display())}</div></div>')

    if review.channel_name:
        lines.append(f'<div class="brand">— {html.escape(review.channel_name)}</div>')

    lines.append("</body></html>")
    return "\n".join(lines)


def export_plain_text(review: Review) -> str:
    lines: list[str] = []
    lines.append(review.title or "Untitled Review")
    lines.append("=" * len(lines[0]))
    lines.append("")

    for key, val in review.domain_fields.items():
        if val:
            lines.append(f"{key}: {val}")
    if review.release_date:
        lines.append(f"Release Date: {review.release_date}")
    lines.append("")

    if review.body_text:
        lines.append(review.body_text)
        lines.append("")

    if review.pros:
        lines.append("PROS")
        for p in review.pros:
            lines.append(f"  + {p}")
        lines.append("")

    if review.cons:
        lines.append("CONS")
        for c in review.cons:
            lines.append(f"  - {c}")
        lines.append("")

    lines.append(f"Final Verdict: {review.final_score_display()}")

    if review.channel_name:
        lines.append(f"\n-- {review.channel_name}")

    return "\n".join(lines)


# ====================================================================
# PDF export
# ====================================================================

def _resolve_image_path(url: str, uploads_dir: Path | None) -> Path | None:
    """Resolve an image URL (like /uploads/gallery/xxx.jpg) to a local file path."""
    if not url:
        return None
    # Local server URL like /uploads/...
    if url.startswith("/uploads/") and uploads_dir:
        rel = url[len("/uploads/"):]
        p = uploads_dir / rel
        if p.is_file():
            return p
    # Absolute local path
    p = Path(url)
    if p.is_file():
        return p
    return None


def export_pdf(review: Review, uploads_dir: Path | None = None) -> bytes:
    """Generate a PDF document with images properly embedded. Returns PDF bytes."""
    from fpdf import FPDF

    def _safe(text: str) -> str:
        """Strip non-latin1 characters for built-in fonts."""
        return text.encode("latin-1", errors="replace").decode("latin-1")

    class ReviewPDF(FPDF):
        def header(self):
            self.set_font("Helvetica", "B", 8)
            self.set_text_color(120, 120, 120)
            self.cell(0, 6, "ReviewCraft", align="R")
            self.ln(8)

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(120, 120, 120)
            self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

    pdf = ReviewPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    page_w = pdf.w - pdf.l_margin - pdf.r_margin

    # ── Cover image ──
    cover_path = _resolve_image_path(review.cover_image_path, uploads_dir)
    if cover_path:
        try:
            img_w = min(page_w, 120)
            pdf.image(str(cover_path), x=(pdf.w - img_w) / 2, w=img_w)
            pdf.ln(6)
        except Exception:
            pass

    # ── Title ──
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(30, 30, 30)
    pdf.multi_cell(0, 12, _safe(review.title or "Untitled Review"), align="C")
    pdf.ln(2)

    # ── Author & meta ──
    if review.channel_name:
        pdf.set_font("Helvetica", "I", 11)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 7, _safe(f"By {review.channel_name}"), align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    if review.release_date:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 6, _safe(f"Release Date: {review.release_date}"), align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    # Domain fields
    field_parts = [f"{k}: {v}" for k, v in review.domain_fields.items() if v]
    if field_parts:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 6, _safe(" | ".join(field_parts)), align="C", new_x="LMARGIN", new_y="NEXT")

    # Divider
    pdf.ln(4)
    pdf.set_draw_color(200, 200, 200)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)

    # ── Body text with images ──
    def _add_markdown_text(text: str):
        """Parse markdown text and render with basic formatting, embedding images."""
        if not text:
            return
        lines = text.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            # Heading ##
            if stripped.startswith("### "):
                pdf.ln(3)
                pdf.set_font("Helvetica", "B", 13)
                pdf.set_text_color(80, 60, 160)
                pdf.multi_cell(0, 7, _safe(stripped[4:]))
                pdf.ln(2)
            elif stripped.startswith("## "):
                pdf.ln(4)
                pdf.set_font("Helvetica", "B", 15)
                pdf.set_text_color(60, 40, 140)
                pdf.multi_cell(0, 8, _safe(stripped[3:]))
                pdf.ln(2)
            elif stripped.startswith("# "):
                pdf.ln(4)
                pdf.set_font("Helvetica", "B", 18)
                pdf.set_text_color(30, 30, 30)
                pdf.multi_cell(0, 10, _safe(stripped[2:]))
                pdf.ln(3)
            elif stripped.startswith("---"):
                pdf.ln(3)
                pdf.set_draw_color(200, 200, 200)
                pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
                pdf.ln(3)
            elif stripped.startswith("!["):
                # Image: ![alt](url)
                m = re.match(r'!\[([^\]]*)\]\(([^)]+)\)', stripped)
                if m:
                    alt_text = m.group(1)
                    img_url = m.group(2)
                    img_path = _resolve_image_path(img_url, uploads_dir)
                    if img_path:
                        try:
                            img_w = min(page_w * 0.8, 140)
                            x_pos = (pdf.w - img_w) / 2
                            pdf.image(str(img_path), x=x_pos, w=img_w)
                            pdf.ln(2)
                            if alt_text:
                                pdf.set_font("Helvetica", "I", 9)
                                pdf.set_text_color(120, 120, 120)
                                pdf.cell(0, 5, _safe(alt_text), align="C", new_x="LMARGIN", new_y="NEXT")
                                pdf.ln(3)
                        except Exception:
                            pdf.set_font("Helvetica", "I", 9)
                            pdf.set_text_color(150, 150, 150)
                            pdf.cell(0, 5, _safe(f"[Image: {alt_text or img_url}]"), new_x="LMARGIN", new_y="NEXT")
                    else:
                        pdf.set_font("Helvetica", "I", 9)
                        pdf.set_text_color(150, 150, 150)
                        pdf.cell(0, 5, _safe(f"[Image: {alt_text or img_url}]"), new_x="LMARGIN", new_y="NEXT")
                        pdf.ln(1)
            elif stripped.startswith("*") and stripped.endswith("*") and not stripped.startswith("**"):
                # Caption / italic line
                pdf.set_font("Helvetica", "I", 10)
                pdf.set_text_color(120, 120, 120)
                caption_text = stripped.strip("*").strip()
                pdf.cell(0, 5, _safe(caption_text), align="C", new_x="LMARGIN", new_y="NEXT")
                pdf.ln(2)
            elif stripped.startswith("- ") or stripped.startswith("+ "):
                # Bullet
                pdf.set_font("Helvetica", "", 11)
                pdf.set_text_color(50, 50, 50)
                bullet_text = stripped[2:]
                # Strip bold markers
                bullet_text = re.sub(r'\*\*(.+?)\*\*', r'\1', bullet_text)
                pdf.cell(6, 6, "-")
                pdf.multi_cell(page_w - 6, 6, _safe(f" {bullet_text}"))
                pdf.ln(1)
            elif stripped.startswith("> "):
                # Blockquote
                pdf.set_font("Helvetica", "I", 11)
                pdf.set_text_color(100, 100, 100)
                x_save = pdf.get_x()
                pdf.set_x(pdf.l_margin + 8)
                pdf.set_draw_color(139, 92, 246)
                pdf.line(pdf.l_margin + 4, pdf.get_y(), pdf.l_margin + 4, pdf.get_y() + 6)
                pdf.multi_cell(page_w - 12, 6, _safe(stripped[2:]))
                pdf.set_x(x_save)
                pdf.ln(2)
            elif stripped == "":
                pdf.ln(3)
            else:
                # Regular paragraph - handle inline bold/italic
                pdf.set_font("Helvetica", "", 11)
                pdf.set_text_color(50, 50, 50)
                clean = re.sub(r'\*\*(.+?)\*\*', r'\1', stripped)
                clean = re.sub(r'\*(.+?)\*', r'\1', clean)
                clean = re.sub(r'`(.+?)`', r'\1', clean)
                pdf.multi_cell(0, 6, _safe(clean))
                pdf.ln(1)

            i += 1

    body = review.body_text or ""
    _add_markdown_text(body)

    # ── Pros & Cons ──
    if review.pros or review.cons:
        pdf.ln(4)
        pdf.set_draw_color(200, 200, 200)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(4)

        half_w = page_w / 2 - 4
        y_start = pdf.get_y()

        if review.pros:
            pdf.set_font("Helvetica", "B", 13)
            pdf.set_text_color(34, 197, 94)
            pdf.cell(half_w, 8, "Pros")
            pdf.ln(8)
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(50, 50, 50)
            for p in review.pros:
                if p:
                    pdf.cell(6, 5, "+")
                    pdf.cell(half_w - 6, 5, _safe(f" {p}"), new_x="LMARGIN", new_y="NEXT")
                    pdf.ln(1)

        y_after_pros = pdf.get_y()

        if review.cons:
            pdf.set_y(y_start)
            pdf.set_x(pdf.l_margin + half_w + 8)
            pdf.set_font("Helvetica", "B", 13)
            pdf.set_text_color(239, 68, 68)
            pdf.cell(half_w, 8, "Cons")
            pdf.set_y(y_start + 8)

            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(50, 50, 50)
            for c in review.cons:
                if c:
                    pdf.set_x(pdf.l_margin + half_w + 8)
                    pdf.cell(6, 5, "-")
                    pdf.cell(half_w - 6, 5, _safe(f" {c}"), new_x="LMARGIN", new_y="NEXT")
                    pdf.ln(1)

        pdf.set_y(max(y_after_pros, pdf.get_y()))

    # ── Final Score ──
    pdf.ln(6)
    pdf.set_draw_color(200, 200, 200)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(6)

    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(60, 40, 140)
    pdf.cell(0, 8, "Final Score", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "B", 28)
    pdf.set_text_color(34, 197, 94)
    pdf.cell(0, 14, _safe(review.final_score_display()), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Sub-scores
    if review.scoring_mode.value == "smart" and review.sub_scores:
        pdf.set_font("Helvetica", "", 10)
        for ss in review.sub_scores:
            pdf.set_text_color(100, 100, 100)
            pdf.cell(50, 6, _safe(ss.name))
            # Simple score bar
            bar_w = 80
            bar_h = 4
            x = pdf.get_x()
            y = pdf.get_y() + 1
            pdf.set_fill_color(230, 230, 230)
            pdf.rect(x, y, bar_w, bar_h, "F")
            pdf.set_fill_color(139, 92, 246)
            pdf.rect(x, y, bar_w * (ss.value / 10), bar_h, "F")
            pdf.set_x(x + bar_w + 4)
            pdf.set_text_color(139, 92, 246)
            pdf.cell(20, 6, f"{ss.value:.1f}/10")
            pdf.ln(7)

    # Output
    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()


# ====================================================================
# Social Card (PNG) generation
# ====================================================================

CARD_W, CARD_H = 1200, 675  # 16:9-ish


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    """Try to load a system sans-serif font; fall back to default."""
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def generate_social_card(review: Review, output_path: Path | str | None = None) -> bytes:
    """Return PNG bytes of the social card. Optionally saves to *output_path*."""

    # --- Background --------------------------------------------------
    bg: Image.Image
    if review.cover_image_path and Path(review.cover_image_path).is_file():
        bg = Image.open(review.cover_image_path).convert("RGB")
        bg = bg.resize((CARD_W, CARD_H), Image.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=22))
        # Dim overlay with gradient
        overlay = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
        overlay_draw = ImageDraw.Draw(overlay)
        for y_pos in range(CARD_H):
            alpha = int(120 + 80 * (y_pos / CARD_H))  # darker toward bottom
            overlay_draw.line([(0, y_pos), (CARD_W, y_pos)], fill=(15, 23, 42, alpha))
        bg = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")
    else:
        bg = Image.new("RGB", (CARD_W, CARD_H), (15, 23, 42))
        draw_bg = ImageDraw.Draw(bg)
        # Subtle gradient
        for y_pos in range(CARD_H):
            r = int(15 + 10 * (y_pos / CARD_H))
            g = int(23 + 5 * (y_pos / CARD_H))
            b = int(42 + 20 * (y_pos / CARD_H))
            draw_bg.line([(0, y_pos), (CARD_W, y_pos)], fill=(r, g, b))

    draw = ImageDraw.Draw(bg)

    font_title = _load_font(48)
    font_score = _load_font(80)
    font_score_label = _load_font(18)
    font_body = _load_font(22)
    font_brand = _load_font(20)
    font_domain = _load_font(16)

    # --- Accent line at top -------------------------------------------
    draw.rectangle([(0, 0), (CARD_W, 4)], fill="#8b5cf6")

    # --- Domain badge -------------------------------------------------
    domain_text = review.domain.value.upper()
    draw.text((60, 30), domain_text, font=font_domain, fill="#8b5cf6")

    # --- Title -------------------------------------------------------
    y = 58
    title_text = review.title or "Untitled"
    # Wrap long titles
    max_title_width = CARD_W - 320  # leave room for score on the right
    wrapped_title = textwrap.fill(title_text, width=35)
    for line in wrapped_title.split('\n')[:2]:  # max 2 lines
        draw.text((60, y), line, font=font_title, fill="#f1f5f9")
        y += 60

    # --- Score (right side) ------------------------------------------
    score_text = review.final_score_display()
    score_bbox = draw.textbbox((0, 0), score_text, font=font_score)
    score_w = score_bbox[2] - score_bbox[0]
    score_x = CARD_W - score_w - 60
    # Score background circle/pill
    pill_x1 = score_x - 24
    pill_y1 = 40
    pill_x2 = CARD_W - 36
    pill_y2 = 140
    draw.rounded_rectangle([(pill_x1, pill_y1), (pill_x2, pill_y2)], radius=16, fill=(34, 197, 94, 40), outline="#22c55e")
    draw.text((score_x, 45), score_text, font=font_score, fill="#4ade80")

    # --- Separator line -----------------------------------------------
    y += 10
    draw.line([(60, y), (CARD_W - 60, y)], fill="#1e293b", width=1)
    y += 20

    # --- Pros & Cons side by side ------------------------------------
    pros_x, cons_x = 60, CARD_W // 2 + 20
    
    if review.pros:
        draw.text((pros_x, y), "PROS", font=font_domain, fill="#4ade80")
        pros_y = y + 28
        for pro in review.pros[:4]:
            if pro:
                draw.text((pros_x, pros_y), f"  +  {pro[:40]}", font=font_body, fill="#a7f3d0")
                pros_y += 32

    if review.cons:
        draw.text((cons_x, y), "CONS", font=font_domain, fill="#f87171")
        cons_y = y + 28
        for con in review.cons[:4]:
            if con:
                draw.text((cons_x, cons_y), f"  −  {con[:40]}", font=font_body, fill="#fca5a5")
                cons_y += 32

    # --- Branding (bottom) -------------------------------------------
    # Bottom bar
    draw.rectangle([(0, CARD_H - 52), (CARD_W, CARD_H)], fill=(15, 23, 42, 200))
    draw.line([(60, CARD_H - 52), (CARD_W - 60, CARD_H - 52)], fill="#1e293b", width=1)
    
    if review.channel_name:
        draw.text((60, CARD_H - 40), review.channel_name, font=font_brand, fill="#64748b")
    
    # ReviewCraft watermark (right)
    watermark = "ReviewCraft"
    wm_bbox = draw.textbbox((0, 0), watermark, font=font_domain)
    wm_w = wm_bbox[2] - wm_bbox[0]
    draw.text((CARD_W - wm_w - 60, CARD_H - 38), watermark, font=font_domain, fill="#475569")

    # --- Save / return bytes ----------------------------------------
    buf = BytesIO()
    bg.save(buf, format="PNG", optimize=True)
    png_bytes = buf.getvalue()

    if output_path:
        Path(output_path).write_bytes(png_bytes)

    return png_bytes
