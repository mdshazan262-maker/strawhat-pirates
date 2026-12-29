from __future__ import annotations

from conftest import first_project_category_id, login, sample_project_payload


def test_public_site_services_packages_seed(client):
    site = client.get("/api/v1/public/site")
    assert site.status_code == 200
    data = site.get_json()
    assert data["settings"]["team_name"] == "Strawhat Pirates"
    assert "Two Developers" in data["team"]["who_title"]
    assert len(data["team"]["how_we_work"]) >= 1
    assert data["socials"] == []

    services = client.get("/api/v1/public/services").get_json()
    assert [c["slug"] for c in services["categories"]] == [
        "software-development",
        "ai-automation",
        "creative-production",
    ]
    counts = [len(c["services"]) for c in services["categories"]]
    assert counts == [2, 4, 4]
    slugs = [s["slug"] for c in services["categories"] for s in c["services"]]
    assert "web-development" in slugs and "ai-chatbot-development" in slugs and "video-editing" in slugs

    category = client.get("/api/v1/public/services/categories/ai-automation")
    assert category.status_code == 200
    assert category.get_json()["category"]["service_count"] == 4
    assert len(category.get_json()["other_categories"]) == 2

    detail = client.get("/api/v1/public/services/web-development")
    assert detail.status_code == 200
    service = detail.get_json()["service"]
    assert service["category"]["slug"] == "software-development"
    assert len(service["faqs"]) >= 1
    assert service["related_services"]
    assert service["related_projects"] == []

    packages = client.get("/api/v1/public/packages").get_json()["packages"]
    assert len(packages) == 5
    assert packages[0]["title"] == "Business Digital Presence"
    assert any(p.get("is_optional") for p in packages[0]["services"])
    assert packages[0]["cta_url"].startswith("/contact")

    portfolio = client.get("/api/v1/public/portfolio").get_json()
    assert portfolio["total"] == 0
    assert portfolio["projects"] == []
    assert len(portfolio["categories"]) == 9
    assert client.get("/api/v1/public/testimonials").get_json() == {"testimonials": []}
    assert client.get("/api/v1/public/services/nope").status_code == 404
    assert client.get("/api/v1/public/services/categories/nope").status_code == 404
    assert client.get("/api/v1/public/projects/nope").status_code == 404


def test_contact_form_validation_storage_and_honeypot(client, admin_headers):
    bad = client.post("/api/v1/public/contact", json={"name": "A", "email": "nope", "project_description": "short"})
    assert bad.status_code == 422
    fields = {e["field"] for e in bad.get_json()["errors"]}
    assert {"name", "email", "project_description"} <= fields

    trap = client.post(
        "/api/v1/public/contact",
        json={
            "name": "Spammer",
            "email": "spam@example.com",
            "project_description": "This should be rejected by the honeypot field check.",
            "website": "http://spam.example",
        },
    )
    assert trap.status_code == 400

    good = client.post(
        "/api/v1/public/contact",
        json={
            "name": "Asha Verma",
            "email": "Asha@Example.com",
            "company": "Example Co",
            "service_interest": "web-development",
            "project_description": "We need a new marketing website with a contact workflow and clear service pages.",
            "preferred_contact_method": "Email",
            "source_page": "/contact",
        },
    )
    assert good.status_code == 201
    body = good.get_json()
    assert body["reference"]
    assert "received" in body["message"].lower()

    listing = client.get("/api/v1/admin/inquiries", headers=admin_headers).get_json()
    assert listing["total"] == 1
    inquiry = listing["inquiries"][0]
    assert inquiry["email"] == "asha@example.com"
    assert inquiry["status"] == "new"
    assert body["id"] == inquiry["id"]

    # Spam submissions must not be stored.
    assert client.get("/api/v1/admin/inquiries", headers=admin_headers).get_json()["total"] == 1


def test_contact_submission_blocked_when_form_disabled(client, admin_headers):
    current = client.get("/api/v1/admin/site", headers=admin_headers).get_json()["settings"]
    payload = {
        "team_name": current["team_name"],
        "tagline": current["tagline"],
        "welcome_kicker": current["welcome_kicker"],
        "welcome_headline": current["welcome_headline"],
        "welcome_statement": current["welcome_statement"],
        "primary_cta_label": current["primary_cta_label"],
        "meta_title": current["meta_title"],
        "meta_description": current["meta_description"],
        "footer_text": current["footer_text"],
        "contact_form_enabled": False,
    }
    assert client.put("/api/v1/admin/site", headers=admin_headers, json=payload).status_code == 200
    response = client.post(
        "/api/v1/public/contact",
        json={"name": "Valid Name", "email": "valid@example.com", "project_description": "A sufficiently long project description for testing."},
    )
    assert response.status_code == 503
    assert "contact_form_enabled" in client.get("/api/v1/public/site").get_json()["settings"]


def test_drafts_and_unpublished_content_are_never_public(client, admin_headers):
    category_id = first_project_category_id(client)
    created = client.post("/api/v1/admin/projects", headers=admin_headers, json=sample_project_payload(category_id))
    assert created.status_code == 201
    project = created.get_json()["project"]
    assert project["publication_state"] == "draft"

    assert client.get("/api/v1/public/portfolio").get_json()["total"] == 0
    assert client.get(f"/api/v1/public/projects/{project['slug']}").status_code == 404
    sitemap = client.get("/sitemap.xml").get_data(as_text=True)
    assert project["slug"] not in sitemap
    assert client.get(f"/share/projects/{project['slug']}").status_code == 404

    publish = client.post(f"/api/v1/admin/projects/{project['id']}/publish", headers=admin_headers)
    assert publish.status_code == 200
    assert publish.get_json()["project"]["publication_state"] == "published"
    public = client.get(f"/api/v1/public/projects/{project['slug']}")
    assert public.status_code == 200
    assert public.get_json()["project"]["title"] == "QA Sample Project"
    assert project["slug"] in client.get("/sitemap.xml").get_data(as_text=True)

    share = client.get(f"/share/projects/{project['slug']}")
    assert share.status_code == 200
    html = share.get_data(as_text=True)
    assert 'property="og:title"' in html
    assert "QA Sample Project" in html
    assert f"http://localhost:5173/projects/{project['slug']}" in html

    assert client.post(f"/api/v1/admin/projects/{project['id']}/unpublish", headers=admin_headers).status_code == 200
    assert client.get(f"/api/v1/public/projects/{project['slug']}").status_code == 404
    assert client.get(f"/share/projects/{project['slug']}").status_code == 404

    # Unpublished category hides projects even if the project itself stays published.
    client.post(f"/api/v1/admin/projects/{project['id']}/publish", headers=admin_headers)
    assert client.patch(f"/api/v1/admin/project-categories/{category_id}", headers=admin_headers, json={"is_published": False}).status_code == 200
    assert client.get(f"/api/v1/public/projects/{project['slug']}").status_code == 404
    assert client.get("/api/v1/public/portfolio").get_json()["total"] == 0


def test_public_filters_search_and_pagination(client, admin_headers):
    category_id = first_project_category_id(client)
    for index in range(3):
        payload = sample_project_payload(
            category_id,
            title=f"Alpha Project {index}",
            publication_state="published",
            status="live" if index == 0 else "completed",
            is_featured=index == 0,
            working_hours=10 + index,
        )
        response = client.post("/api/v1/admin/projects", headers=admin_headers, json=payload)
        assert response.status_code == 201, response.get_data(as_text=True)

    result = client.get("/api/v1/public/portfolio").get_json()
    assert result["total"] == 3
    assert result["featured"][0]["title"] == "Alpha Project 0"

    live = client.get("/api/v1/public/portfolio?status=live").get_json()
    assert live["total"] == 1
    assert live["projects"][0]["title"] == "Alpha Project 0"

    search = client.get("/api/v1/public/portfolio?q=Alpha%20Project%202").get_json()
    assert search["total"] == 1
    missing = client.get("/api/v1/public/portfolio?q=zzzz-no-match").get_json()
    assert missing["total"] == 0

    sorted_hours = client.get("/api/v1/public/portfolio?sort=hours").get_json()
    assert [p["working_hours"] for p in sorted_hours["projects"]] == [12, 11, 10]

    paged = client.get("/api/v1/public/portfolio?limit=2&page=2").get_json()
    assert paged["page"] == 2 and paged["pages"] == 2 and len(paged["projects"]) == 1

    assert client.get("/api/v1/public/projects/alpha-project-0").get_json()["project"]["related_projects"]


def test_robots_sitemap_and_health(client):
    robots = client.get("/robots.txt")
    assert robots.status_code == 200
    text = robots.get_data(as_text=True)
    assert "Disallow: /admin" in text
    assert "Sitemap: http://localhost:5173/sitemap.xml" in text

    sitemap = client.get("/sitemap.xml")
    assert sitemap.status_code == 200
    xml = sitemap.get_data(as_text=True)
    assert "<urlset" in xml
    assert "http://localhost:5173/about-team" in xml
    assert "http://localhost:5173/services/web-development" in xml
    assert "http://localhost:5173/services/category/software-development" in xml
    assert "/admin" not in xml

    og = client.get("/og-default.png")
    assert og.status_code == 200
    assert og.mimetype == "image/png"


def test_uploads_are_served_and_traversal_blocked(client, admin_headers):
    from conftest import upload_image

    uploaded = upload_image(client, admin_headers)
    assert uploaded.status_code == 201
    media = uploaded.get_json()["media"]
    assert media["url"].startswith("/uploads/") and media["url"].endswith(".webp")
    served = client.get(media["url"])
    assert served.status_code == 200
    assert served.mimetype == "image/webp"
    assert client.get("/uploads/../test.db").status_code == 404
    assert client.get("/uploads/%2e%2e/test.db").status_code == 404
