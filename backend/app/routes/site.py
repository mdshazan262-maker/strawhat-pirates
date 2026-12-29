from __future__ import annotations

from html import escape
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from flask import Blueprint, Response, current_app, jsonify, send_from_directory
from PIL import Image, ImageDraw, ImageFont

from app import serializers as S
from app.db import fetch_all, fetch_one, get_db, pj

site_bp = Blueprint("site", __name__)


def ensure_default_og_image(config: dict) -> Path:
    target_dir = Path(config["UPLOAD_DIR"]) / "_system"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "og-default.png"
    if target.is_file():
        return target
    width, height = 1200, 630
    img = Image.new("RGB", (width, height), "#05060a")
    draw = ImageDraw.Draw(img)
    # Aurora-like glow bands drawn as soft translucent ellipses.
    glow = Image.new("RGB", (width, height), "#05060a")
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-260, -220, 720, 420), fill="#3b1d8f")
    gd.ellipse((520, -180, 1500, 500), fill="#0b3b68")
    gd.ellipse((260, 300, 1100, 900), fill="#0e4f61")
    from PIL import ImageFilter

    glow = glow.filter(ImageFilter.GaussianBlur(130))
    img = Image.blend(img, glow, 0.55)
    draw = ImageDraw.Draw(img, "RGBA")
    # Subtle grid
    for x in range(0, width, 60):
        draw.line([(x, 0), (x, height)], fill=(255, 255, 255, 14), width=1)
    for y in range(0, height, 60):
        draw.line([(0, y), (width, y)], fill=(255, 255, 255, 14), width=1)
    # Orbital emblem
    cx, cy = 978, 300
    draw.ellipse((cx - 118, cy - 118, cx + 118, cy + 118), outline=(124, 108, 255, 210), width=3)
    draw.ellipse((cx - 78, cy - 78, cx + 78, cy + 78), outline=(34, 211, 238, 190), width=3)
    draw.ellipse((cx - 28, cy - 28, cx + 28, cy + 28), fill=(139, 92, 246, 255))
    draw.line([(cx - 170, cy + 70), (cx + 160, cy - 92)], fill=(34, 211, 238, 160), width=3)
    draw.ellipse((cx + 146, cy - 102, cx + 166, cy - 82), fill=(34, 211, 238, 255))

    def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
        candidates = [
            "/system/fonts/Roboto-Bold.ttf" if bold else "/system/fonts/Roboto-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
        for candidate in candidates:
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
        return ImageFont.load_default()

    draw.text((72, 112), "STRAWHAT PIRATES", font=font(82, True), fill=(248, 250, 255))
    draw.text((76, 222), "WE BUILD. WE AUTOMATE. WE CREATE.", font=font(30), fill=(165, 231, 255))
    draw.text((76, 396), "Software Development  ·  AI & Automation", font=font(28), fill=(220, 226, 255))
    draw.text((76, 440), "Creative & Visual Production", font=font(28), fill=(220, 226, 255))
    draw.rounded_rectangle((76, 520, 460, 572), radius=26, fill=(139, 92, 246, 210))
    draw.text((106, 534), "TWO DEVELOPERS. ONE SHARED VISION.", font=font(18, True), fill=(255, 255, 255))
    img.save(target, "PNG", optimize=True)
    return target


def absolute_public_url(path_or_url: str, config: dict) -> str:
    if not path_or_url:
        return ""
    if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
        return path_or_url
    base = config["PUBLIC_API_URL"].rstrip("/")
    if path_or_url.startswith("/uploads/") or path_or_url.startswith("/og-"):
        return f"{base}{path_or_url}"
    return f"{config['PUBLIC_SITE_URL'].rstrip('/')}{path_or_url}"


@site_bp.get("/uploads/<path:filename>")
def uploaded_file(filename: str):
    directory = str(Path(current_app.config["UPLOAD_DIR"]).resolve())
    response = send_from_directory(directory, filename, conditional=True)
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@site_bp.get("/og-default.png")
def default_og_image():
    path = ensure_default_og_image(current_app.config)
    response = send_from_directory(str(path.parent), path.name, mimetype="image/png", conditional=True)
    response.headers["Cache-Control"] = "public, max-age=86400"
    return response


@site_bp.get("/share/projects/<slug>")
def share_project(slug: str):
    db = get_db()
    row = fetch_one(
        db,
        """
        SELECT p.* FROM projects p JOIN project_categories c ON c.id = p.category_id
        WHERE p.slug = ? AND p.publication_state = 'published' AND c.is_published = 1 AND c.is_archived = 0
        """,
        (slug,),
    )
    if not row:
        return Response("<!doctype html><html><head><meta charset='utf-8'><title>Project not found</title></head><body><p>Project not found.</p></body></html>", status=404, mimetype="text/html")
    cfg = current_app.config
    project = S.serialize_project_detail(db, row, public_only=True)
    site = S.serialize_settings(fetch_one(db, "SELECT * FROM site_settings WHERE id = 1"))
    site_url = cfg["PUBLIC_SITE_URL"].rstrip("/")
    target_url = f"{site_url}/projects/{row['slug']}"
    title = f"{project['title']} — {site['team_name']}"
    description = project.get("short_description") or site["meta_description"]
    cover = project.get("cover")
    image_url = ""
    if cover:
        image_url = absolute_public_url(cover.get("url", ""), cfg)
    if not image_url and site.get("og_image_url"):
        image_url = absolute_public_url(site["og_image_url"], cfg)
    if not image_url:
        image_url = f"{cfg['PUBLIC_API_URL'].rstrip('/')}/og-default.png"
    status_line = f"{project['category']['name'] if project.get('category') else 'Project'} · {project['status'].replace('_', ' ').title()}"
    html_doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{escape(target_url)}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="{escape(site['team_name'])}">
  <meta property="og:title" content="{escape(title)}">
  <meta property="og:description" content="{escape(description)}">
  <meta property="og:url" content="{escape(target_url)}">
  <meta property="og:image" content="{escape(image_url)}">
  <meta property="og:image:alt" content="{escape(project['title'])}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{escape(title)}">
  <meta name="twitter:description" content="{escape(description)}">
  <meta name="twitter:image" content="{escape(image_url)}">
  <meta http-equiv="refresh" content="0;url={escape(target_url)}">
  <style>
    body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#05060a;color:#f4f6ff;font-family:system-ui,sans-serif;text-align:center;padding:24px}}
    .card{{max-width:560px;padding:32px;border:1px solid rgba(255,255,255,.14);border-radius:24px;background:rgba(255,255,255,.05)}}
    a{{color:#7dd3fc}}
    .k{{font-size:12px;letter-spacing:.18em;color:#8ea0c0;text-transform:uppercase}}
  </style>
</head>
<body>
  <main class="card">
    <p class="k">{escape(status_line)}</p>
    <h1>{escape(project['title'])}</h1>
    <p>{escape(description)}</p>
    <p><a href="{escape(target_url)}">Open this project on {escape(site['team_name'])}</a></p>
  </main>
  <script>window.location.replace({target_url!r});</script>
</body>
</html>"""
    response = Response(html_doc, mimetype="text/html")
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src * data:; base-uri 'none'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@site_bp.get("/sitemap.xml")
def sitemap():
    db = get_db()
    cfg = current_app.config
    base = cfg["PUBLIC_SITE_URL"].rstrip("/")
    urls: list[tuple[str, str, str]] = [
        (f"{base}/", "1.0", "weekly"),
        (f"{base}/about-team", "0.8", "monthly"),
        (f"{base}/about-services", "0.9", "weekly"),
        (f"{base}/portfolio", "0.9", "weekly"),
        (f"{base}/contact", "0.7", "monthly"),
    ]
    for row in fetch_all(db, "SELECT slug, updated_at FROM service_categories WHERE is_published=1 AND is_archived=0"):
        urls.append((f"{base}/services/category/{row['slug']}", "0.7", "monthly"))
    for row in fetch_all(
        db,
        """SELECT s.slug, s.updated_at FROM services s JOIN service_categories c ON c.id = s.category_id
           WHERE s.is_published=1 AND s.is_archived=0 AND c.is_published=1 AND c.is_archived=0""",
    ):
        urls.append((f"{base}/services/{row['slug']}", "0.8", "monthly"))
    for row in fetch_all(
        db,
        """SELECT p.slug, p.updated_at FROM projects p JOIN project_categories c ON c.id = p.category_id
           WHERE p.publication_state='published' AND c.is_published=1 AND c.is_archived=0""",
    ):
        urls.append((f"{base}/projects/{row['slug']}", "0.8", "monthly"))
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, priority, freq in urls:
        parts.append(f"  <url><loc>{xml_escape(loc)}</loc><changefreq>{freq}</changefreq><priority>{priority}</priority></url>")
    parts.append("</urlset>")
    return Response("\n".join(parts), mimetype="application/xml")


@site_bp.get("/robots.txt")
def robots():
    base = current_app.config["PUBLIC_SITE_URL"].rstrip("/")
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /api/\n"
        "Disallow: /share/\n"
        f"Sitemap: {base}/sitemap.xml\n"
    )
    return Response(body, mimetype="text/plain")
