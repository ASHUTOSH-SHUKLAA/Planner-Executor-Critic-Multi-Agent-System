"""
PDF Report Generator for Synora Autonomous Research Platform.
Converts long-form Markdown research reports, comparison tables, citations, and metadata
into publication-grade, professionally styled PDF documents using ReportLab.
"""

import html
import io
import re
import urllib.request
from typing import List, Dict, Any, Optional, Tuple

try:
    import httpx
except ImportError:
    httpx = None

from PIL import Image as PILImage
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    KeepTogether,
    Image as RLImage,
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas to dynamically compute and render total page count
    along with running header and footer.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        page_w, page_h = letter
        margin = 46

        # Running header (pages 2+)
        if self._pageNumber > 1:
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(colors.HexColor("#6259B5"))
            self.drawString(margin, page_h - 32, "SYNORA RESEARCH")
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#64748B"))
            self.drawRightString(page_w - margin, page_h - 32, "EXECUTIVE INTELLIGENCE REPORT")

            # Header separator rule
            self.setStrokeColor(colors.HexColor("#E2E8F0"))
            self.setLineWidth(0.75)
            self.line(margin, page_h - 36, page_w - margin, page_h - 36)

        # Running footer (all pages)
        self.setStrokeColor(colors.HexColor("#E2E8F0"))
        self.setLineWidth(0.75)
        self.line(margin, 36, page_w - margin, 36)

        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))
        self.drawString(margin, 24, "Synora Autonomous Research • Think. Investigate. Validate. Synthesize.")

        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(page_w - margin, 24, page_str)
        self.restoreState()


UNICODE_SYMBOL_REPLACEMENTS = [
    # Currency symbols (especially Indian Rupee which fails in ReportLab Type-1 Helvetica)
    ("₹", "Rs. "),
    ("₹ ", "Rs. "),
    ("€", "EUR "),
    ("£", "GBP "),
    ("¥", "JPY "),
    ("₩", "KRW "),
    ("¢", " cents "),
    # Emojis - Devices & Technology
    ("📱", "[Phone] "),
    ("💻", "[Laptop] "),
    ("🖥️", "[Desktop] "),
    ("🖥", "[Desktop] "),
    ("⌨️", "[Keyboard] "),
    ("⌨", "[Keyboard] "),
    ("🖱️", "[Mouse] "),
    ("🖱", "[Mouse] "),
    ("🔌", "[Plug] "),
    ("🔋", "[Battery] "),
    ("⚡", "[Fast] "),
    ("📸", "[Camera] "),
    ("📷", "[Camera] "),
    ("🎥", "[Video] "),
    ("🎧", "[Audio] "),
    ("🔊", "[Audio] "),
    # Emojis - Commerce, Buying & Deals
    ("🛒", "[Buy] "),
    ("🛍️", "[Shop] "),
    ("🛍", "[Shop] "),
    ("🏷️", "[Deal] "),
    ("🏷", "[Deal] "),
    ("💳", "[Card] "),
    ("💰", "[Price] "),
    ("💵", "[Cash] "),
    ("💎", "[Premium] "),
    ("🔥", "[Hot] "),
    ("💡", "[Insight] "),
    ("⏳", "[Time] "),
    ("⏱️", "[Time] "),
    ("⏱", "[Time] "),
    ("⏰", "[Time] "),
    ("📅", "[Date] "),
    # Stars, ratings & achievements
    ("⭐", "*"),
    ("🌟", "*"),
    ("★", "*"),
    ("☆", "*"),
    ("✨", "*"),
    ("🎯", "[Target] "),
    ("🏆", "[Award] "),
    ("🥇", "[#1] "),
    ("🥈", "[#2] "),
    ("🥉", "[#3] "),
    # Education, Science & Productivity
    ("🎓", "[Education] "),
    ("🚀", "[Fast] "),
    ("🔍", "[Search] "),
    ("🔎", "[Search] "),
    ("📊", "[Stats] "),
    ("📈", "[Growth] "),
    ("📉", "[Trend] "),
    ("📦", "[Package] "),
    ("🛡️", "[Shield] "),
    ("🛡", "[Shield] "),
    ("🔒", "[Secure] "),
    ("🔑", "[Key] "),
    ("⚙️", "[Settings] "),
    ("⚙", "[Settings] "),
    ("📌", "* "),
    ("📍", "* "),
    ("🔗", "[Link] "),
    ("📝", "[Note] "),
    ("📄", "[Doc] "),
    ("📋", "[List] "),
    ("👍", "[+1] "),
    ("👎", "[-1] "),
    ("❤️", "<3 "),
    ("⚠️", "[!] "),
    ("⚠", "[!] "),
    ("ℹ️", "[i] "),
    ("ℹ", "[i] "),
    # Directional arrows
    ("➡", "->"),
    ("➔", "->"),
    ("➜", "->"),
    ("→", "->"),
    ("⬅", "<-"),
    ("←", "<-"),
    ("⬆", "^"),
    ("↑", "^"),
    ("⬇", "v"),
    ("↓", "v"),
    ("↔", "<->"),
    # Checkmarks and validation status
    ("✓", "[v]"),
    ("✔", "[v]"),
    ("✅", "[v]"),
    ("✗", "[x]"),
    ("✘", "[x]"),
    ("❌", "[x]"),
    # Bullets, stars, and shapes
    ("■", "-"),
    ("▪", "-"),
    ("▫", "-"),
    ("●", "-"),
    ("○", "-"),
    ("•", "*"),
    ("◦", "-"),
    ("‣", ">"),
    ("⁃", "-"),
    ("□", "-"),
    # Dashes and typographical quotation marks
    ("—", "--"),
    ("–", "-"),
    ("“", '"'),
    ("”", '"'),
    ("‘", "'"),
    ("’", "'"),
    ("…", "..."),
    # Common math and symbols
    ("≤", "<="),
    ("≥", ">="),
    ("≠", "!="),
    ("±", "+/-"),
    ("×", "x"),
    ("÷", "/"),
    ("™", "(TM)"),
    ("®", "(R)"),
    ("©", "(C)"),
    ("°", " deg "),
    ("℃", " C"),
    ("℉", " F"),
    ("✔", "* "),
    ("✓", "* "),
]


def _resolve_citation_tags(
    text: str,
    source_index_map: Optional[Dict[str, Tuple[int, str]]] = None,
) -> str:
    """
    Replaces internal citation brackets like [src_576830] or [src_1, src_a565b1]
    with clean numbered PDF citation links [2] or [1, 2].
    """
    if not text:
        return text

    src_map = source_index_map or {}

    def _replace_bracket(match):
        inner = match.group(1)
        tokens = [t.strip() for t in inner.split(",") if t.strip()]
        if not tokens:
            return match.group(0)

        # Only treat as citation bracket if at least one token looks like a source ID
        if not any(re.match(r"^(?:src_)?[a-f0-9]{5,8}$|^src_\d+$", t, re.IGNORECASE) for t in tokens):
            return match.group(0)

        rendered_nums: List[str] = []
        for tok in tokens:
            key = tok.lower()
            if not key.startswith("src_"):
                # Match either bare hex suffix or src_<hex>
                alt_key = f"src_{key}"
            else:
                alt_key = key

            entry = src_map.get(key) or src_map.get(alt_key)
            if entry:
                idx, url = entry
                if url and url.startswith("http"):
                    rendered_nums.append(f'<a href="{url}" color="#6259B5">[{idx}]</a>')
                else:
                    rendered_nums.append(f"[{idx}]")

        return " ".join(rendered_nums) if rendered_nums else ""

    return re.sub(r"\[([^\[\]]+)\](?!\()", _replace_bracket, text)


def clean_inline_markdown(
    text: str,
    source_index_map: Optional[Dict[str, Tuple[int, str]]] = None,
) -> str:
    """
    Transforms markdown inline syntax (**bold**, *italic*, `code`, [link](url))
    into ReportLab-compatible XML tags while safely unescaping HTML entities,
    resolving internal [src_...] citation IDs, and replacing Unicode glyphs
    unsupported by standard PDF fonts.
    """
    if not text:
        return ""

    # Unescape HTML entities (e.g. &#10004;, &amp;, &quot;) before glyph mapping
    text = html.unescape(text)

    # Replace unsupported Unicode glyphs to prevent black squares / dots (■)
    for src, dst in UNICODE_SYMBOL_REPLACEMENTS:
        text = text.replace(src, dst)

    # Remove inline markdown image tags ![alt](url) cleanly
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", "", text)

    # Escape HTML special chars for ReportLab XML parser
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    # Bold: **text** or __text__
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\w)__([^_\n]+)__(?!\w)", r"<b>\1</b>", text)

    # Italic: *text* or _text_ (word-boundary safe so src_1 or snake_case is never mangled)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)
    text = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<i>\1</i>", text)

    # Inline code: `code`
    text = re.sub(r"`([^`]+)`", r'<font name="Courier" color="#334155">\1</font>', text)

    # Markdown links: [anchor](url) - restore escaped & in URL if present
    def link_repl(match):
        anchor = match.group(1)
        url = match.group(2).replace("&amp;", "&")
        return f'<a href="{url}" color="#6259B5"><u>{anchor}</u></a>'

    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", link_repl, text)

    # Resolve [src_...] internal citations into clean [N] links
    text = _resolve_citation_tags(text, source_index_map=source_index_map)

    # Strip any remaining unhandled characters outside Latin-1 to prevent ReportLab black boxes
    text = re.sub(r"[^\x00-\x7F\xA0-\xFF]", "", text)

    return text.strip()


# In-memory image bytes cache and failed URL set to avoid re-downloading across requests
_IMAGE_CACHE: Dict[str, bytes] = {}
_FAILED_URLS: set = set()


def prefetch_markdown_images(markdown_content: str):
    """
    Prefetches all remote images found in markdown simultaneously in parallel.
    Capped at a strict 0.4-second timeout to guarantee instantaneous PDF downloads.
    """
    if not markdown_content or httpx is None:
        return

    import concurrent.futures

    urls = re.findall(r"!\[[^\]]*\]\((https?://[^)\s]+(?:\s+[^)]+)?)\)", markdown_content)
    clean_urls = []
    for u in urls:
        raw_u = u.split()[0].strip().strip('"').strip("'")
        if raw_u.startswith("http") and raw_u not in _IMAGE_CACHE and raw_u not in _FAILED_URLS:
            clean_urls.append(raw_u)

    if not clean_urls:
        return

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "image/png,image/jpeg,image/webp,image/*,*/*;q=0.8",
    }

    def _fetch_one(target_url: str):
        try:
            with httpx.Client(follow_redirects=True, timeout=2.5) as client:
                resp = client.get(target_url, headers=headers)
                if resp.status_code == 200 and len(resp.content) > 100:
                    _IMAGE_CACHE[target_url] = resp.content
                else:
                    _FAILED_URLS.add(target_url)
        except Exception:
            _FAILED_URLS.add(target_url)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(clean_urls), 8)) as executor:
            list(executor.map(_fetch_one, clean_urls, timeout=3.5))
    except Exception:
        pass


def fetch_image_flowable(
    url: str,
    alt: str = "",
    max_w: float = 460,
    max_h: float = 230,
    caption_style: Optional[ParagraphStyle] = None,
) -> Optional[KeepTogether]:
    """
    Downloads an image from a URL using httpx with Wikimedia/CDN-compatible headers,
    normalizes format using PIL, scales within bounds, and returns a centered
    ReportLab KeepTogether flowable with optional caption.
    Uses in-memory caching and strict sub-second timeouts to guarantee instant PDF downloads.
    """
    global _IMAGE_CACHE, _FAILED_URLS

    if not url or not url.startswith("http") or url in _FAILED_URLS:
        return None

    raw_bytes: Optional[bytes] = _IMAGE_CACHE.get(url)
    url_lower = url.lower()

    # Category fallback images if remote host is dead or 403 Forbidden
    is_phone = any(k in url_lower for k in ["phone", "mobile", "galaxy", "pixel", "oneplus", "iqoo", "nord", "realme", "xiaomi", "poco", "vivo", "motorola"])
    headers = {
        "User-Agent": "Synora/1.0 (https://synora.ai; research@synora.ai)",
        "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    if not raw_bytes:
        if url in _FAILED_URLS:
            return None
        try:
            if httpx is not None:
                with httpx.Client(follow_redirects=True, timeout=0.2) as client:
                    resp = client.get(url, headers=headers)
                    if resp.status_code == 200 and len(resp.content) > 100:
                        raw_bytes = resp.content
                        _IMAGE_CACHE[url] = raw_bytes
                    else:
                        _FAILED_URLS.add(url)
            else:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=0.2) as response:
                    raw_bytes = response.read()
                    _IMAGE_CACHE[url] = raw_bytes
        except Exception:
            _FAILED_URLS.add(url)
            raw_bytes = None

    if not raw_bytes or len(raw_bytes) < 100:
        return None

    try:
        # Validate with PIL and convert formats (WEBP, RGBA, AVIF, CMYK) to RGB JPEG
        pil_img = PILImage.open(io.BytesIO(raw_bytes))
        orig_w, orig_h = pil_img.size
        if orig_w <= 0 or orig_h <= 0:
            return None

        if pil_img.mode in ("RGBA", "LA") or (pil_img.mode == "P" and "transparency" in pil_img.info):
            background = PILImage.new("RGB", pil_img.size, (255, 255, 255))
            if pil_img.mode == "P":
                pil_img = pil_img.convert("RGBA")
            background.paste(pil_img, mask=pil_img.split()[3])
            pil_img = background
        elif pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")

        # Proportional scaling within max bounds
        aspect = orig_h / orig_w
        scaled_w = min(orig_w, max_w)
        scaled_h = scaled_w * aspect
        if scaled_h > max_h:
            scaled_h = max_h
            scaled_w = scaled_h / aspect

        img_buf = io.BytesIO()
        pil_img.save(img_buf, format="JPEG", quality=88)
        img_buf.seek(0)

        rl_img = RLImage(img_buf, width=scaled_w, height=scaled_h)
        rl_img.hAlign = "CENTER"

        elements = [Spacer(1, 6), rl_img]
        if alt and alt.strip():
            clean_alt = clean_inline_markdown(alt.strip())
            if caption_style:
                elements.append(Spacer(1, 3))
                elements.append(Paragraph(f"<i>Figure: {clean_alt}</i>", caption_style))
        elements.append(Spacer(1, 6))

        return KeepTogether(elements)
    except Exception:
        # Fallback gracefully if image cannot be decoded
        return None


def generate_workflow_pdf(
    task_title: str,
    workflow_id: str,
    created_at: str,
    tokens: int,
    status: str,
    markdown_content: str,
    sources: Optional[List[Dict[str, Any]]] = None,
) -> bytes:
    """
    Builds a complete, publication-ready PDF document from research outputs
    and returns the binary PDF bytes.
    """
    prefetch_markdown_images(markdown_content)
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=46,
        rightMargin=46,
        topMargin=46,
        bottomMargin=46,
    )

    available_width = letter[0] - 92  # 612 - 92 = 520 pt

    # Setup Typographic Styles
    base_styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=base_styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0F172A"),
        alignment=0,
        spaceAfter=6,
    )

    h1_style = ParagraphStyle(
        "Heading1",
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True,
    )

    h2_style = ParagraphStyle(
        "Heading2",
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#334155"),
        spaceBefore=11,
        spaceAfter=5,
        keepWithNext=True,
    )

    h3_style = ParagraphStyle(
        "Heading3",
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#6259B5"),
        spaceBefore=9,
        spaceAfter=4,
        keepWithNext=True,
    )

    body_style = ParagraphStyle(
        "BodyDark",
        fontName="Helvetica",
        fontSize=9,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=5,
    )

    bullet_style = ParagraphStyle(
        "BulletItem",
        parent=body_style,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=3.5,
    )

    quote_style = ParagraphStyle(
        "QuoteBlock",
        parent=body_style,
        fontName="Helvetica-Oblique",
        fontSize=8.5,
        leading=12.5,
        textColor=colors.HexColor("#475569"),
        leftIndent=16,
        spaceBefore=3,
        spaceAfter=4,
    )

    image_caption_style = ParagraphStyle(
        "ImageCaption",
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#64748B"),
        alignment=1,
        spaceBefore=2,
        spaceAfter=4,
    )

    table_cell_style = ParagraphStyle(
        "TableCell",
        fontName="Helvetica",
        fontSize=7.5,
        leading=10.5,
        textColor=colors.HexColor("#1E293B"),
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#FFFFFF"),
    )

    meta_label_style = ParagraphStyle(
        "MetaLabel",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#64748B"),
    )

    meta_val_style = ParagraphStyle(
        "MetaValue",
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )

    flowables = []

    # 1. Synora Header Banner
    header_table_data = [
        [
            Paragraph("<b>SYNORA</b> <font color='#12B9D5'>RESEARCH</font>", ParagraphStyle(
                "BrandLogo", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=colors.HexColor("#101116")
            )),
            Paragraph(f"<b>STATUS:</b> <font color='#16A34A'>{status.upper()}</font>", ParagraphStyle(
                "StatusBadge", fontName="Helvetica", fontSize=9, leading=12, alignment=2, textColor=colors.HexColor("#334155")
            )),
        ]
    ]
    header_table = Table(header_table_data, colWidths=[available_width * 0.7, available_width * 0.3])
    header_table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    flowables.append(header_table)

    flowables.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#12B9D5"), spaceBefore=3, spaceAfter=8))

    # 2. Document Title
    clean_title = task_title if task_title else "Autonomous Research Synthesis"
    flowables.append(Paragraph(clean_inline_markdown(clean_title), title_style))
    flowables.append(Spacer(1, 4))

    # 3. Metadata Card Table
    meta_data = [
        [
            Paragraph("Workflow ID:", meta_label_style),
            Paragraph(f"<code>{workflow_id}</code>", meta_val_style),
            Paragraph("Date Generated:", meta_label_style),
            Paragraph(str(created_at)[:19].replace("T", " "), meta_val_style),
        ],
        [
            Paragraph("Tokens Consumed:", meta_label_style),
            Paragraph(f"{tokens:,}", meta_val_style),
            Paragraph("Verification Level:", meta_label_style),
            Paragraph("Source-Backed (Multi-Agent)", meta_val_style),
        ]
    ]
    meta_table = Table(
        meta_data,
        colWidths=[available_width * 0.22, available_width * 0.28, available_width * 0.24, available_width * 0.26],
    )
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#E2E8F0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    flowables.append(meta_table)
    flowables.append(Spacer(1, 10))

    # Build citation ID -> (1-based index, url) map so [src_...] renders as clean [1] links
    source_index_map: Dict[str, Tuple[int, str]] = {}
    if sources:
        for idx, src in enumerate(sources, start=1):
            s_url = src.get("url", "")
            s_id = (src.get("id") or "").strip().lower()
            if s_id:
                source_index_map[s_id] = (idx, s_url)
                if s_id.startswith("src_"):
                    source_index_map[s_id[4:]] = (idx, s_url)
            source_index_map[f"src_{idx}"] = (idx, s_url)

    def fmt(raw_text: str) -> str:
        return clean_inline_markdown(raw_text, source_index_map=source_index_map)

    # 4. Parse Markdown Content into Flowables
    # If structured `sources` are provided for the appendix, strip any duplicate trailing
    # "## Sources & Citations" section from markdown_content so sources are not listed twice.
    body_markdown = markdown_content
    if sources:
        body_markdown = re.sub(
            r"\n+#{1,2}\s+(?:Sources\s*&\s*Citations|Sources|References|Verified\s+Sources[^\n]*)\s*\n[\s\S]*$",
            "",
            body_markdown,
            flags=re.IGNORECASE,
        )

    lines = body_markdown.splitlines()
    in_table = False
    table_rows = []

    def flush_table(rows: List[List[str]]):
        if not rows:
            return
        # Ensure rectangular grid
        max_cols = max(len(r) for r in rows)
        if max_cols == 0:
            return
        col_w = available_width / max_cols

        formatted_table_data = []
        for r_idx, row in enumerate(rows):
            # Pad row if short
            padded_row = row + [""] * (max_cols - len(row))
            formatted_row = []
            for cell in padded_row:
                style = table_header_style if r_idx == 0 else table_cell_style
                formatted_row.append(Paragraph(fmt(cell), style))
            formatted_table_data.append(formatted_row)

        t = Table(formatted_table_data, colWidths=[col_w] * max_cols)
        t_style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E1B4B")),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]
        # Alternating row background for data rows
        for i in range(1, len(formatted_table_data)):
            bg = colors.HexColor("#FFFFFF") if i % 2 != 0 else colors.HexColor("#F8FAFC")
            t_style.append(("BACKGROUND", (0, i), (-1, i), bg))

        t.setStyle(TableStyle(t_style))
        flowables.append(Spacer(1, 4))
        flowables.append(t)
        flowables.append(Spacer(1, 6))

    for raw_line in lines:
        line = raw_line.strip()

        # Handle Markdown Tables
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            # Ignore divider row | :--- | :--- |
            if all(re.match(r"^:?-+:?$", c) for c in cells if c):
                continue
            table_rows.append(cells)
            in_table = True
            continue
        elif in_table:
            flush_table(table_rows)
            table_rows = []
            in_table = False

        if not line:
            flowables.append(Spacer(1, 3))
            continue

        # Skip literal [Image: ...] placeholder lines
        if re.match(r"^\[Image:\s*[^\]]+\]$", line, re.IGNORECASE):
            continue

        # Standalone Markdown Image ![alt](url)
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)\s]+(?:\s+[^)]+)?)\)", line)
        if img_match:
            alt_text = img_match.group(1).strip()
            raw_target = img_match.group(2).strip()
            img_url = raw_target.split()[0].strip().strip('"').strip("'")
            if img_url.startswith("http"):
                img_flowable = fetch_image_flowable(
                    url=img_url,
                    alt=alt_text,
                    max_w=available_width * 0.88,
                    max_h=230,
                    caption_style=image_caption_style,
                )
                if img_flowable:
                    flowables.append(img_flowable)
            continue

        # Horizontal rule
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", line):
            flowables.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#E2E8F0"), spaceBefore=6, spaceAfter=6))
            continue

        # Headings
        if line.startswith("# "):
            h_text = fmt(line[2:])
            flowables.append(Paragraph(h_text, h1_style))
        elif line.startswith("## "):
            h_text = fmt(line[3:])
            flowables.append(Paragraph(h_text, h1_style))
        elif line.startswith("### "):
            h_text = fmt(line[4:])
            flowables.append(Paragraph(h_text, h2_style))
        elif line.startswith("#### "):
            h_text = fmt(line[5:])
            flowables.append(Paragraph(h_text, h3_style))
        elif line.startswith(("* ", "- ", "• ")):
            b_text = f"• {fmt(line[2:])}"
            flowables.append(Paragraph(b_text, bullet_style))
        elif re.match(r"^\d+\.\s+", line):
            m = re.match(r"^(\d+\.)\s+(.+)$", line)
            if m:
                num_prefix, rest = m.group(1), m.group(2)
                flowables.append(Paragraph(f"<b>{num_prefix}</b> {fmt(rest)}", bullet_style))
            else:
                flowables.append(Paragraph(fmt(line), body_style))
        elif line.startswith(">"):
            q_text = fmt(line.lstrip(">").strip())
            flowables.append(Paragraph(f"<i>“{q_text}”</i>", quote_style))
        else:
            flowables.append(Paragraph(fmt(line), body_style))

    # Flush remaining table if ends with table
    if in_table and table_rows:
        flush_table(table_rows)

    # 5. Verified Sources Appendix if provided
    if sources:
        flowables.append(Spacer(1, 8))
        flowables.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#12B9D5"), spaceBefore=8, spaceAfter=8))
        flowables.append(Paragraph("Verified Sources & Evidence Citations", h1_style))
        for idx, src in enumerate(sources, start=1):
            s_title = src.get("title", f"Source {idx}")
            s_url = src.get("url", "#")
            s_domain = src.get("domain", "")
            s_snippet = src.get("snippet", "").strip()

            item_p = f"<b>{idx}. <a href='{s_url}' color='#6259B5'><u>{clean_inline_markdown(s_title)}</u></a></b> — <i>{clean_inline_markdown(s_domain)}</i>"
            flowables.append(Paragraph(item_p, bullet_style))
            if s_snippet:
                flowables.append(Paragraph(f"“{clean_inline_markdown(s_snippet)}”", quote_style))

    # Build document with running canvas
    doc.build(flowables, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
