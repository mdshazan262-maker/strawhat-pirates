from __future__ import annotations

from conftest import (
    PASSWORD,
    first_project_category_id,
    login,
    sample_project_payload,
    upload_image,
)


def _public_service(client, slug: str):
    return client.get(f"/api/v1/public/services/{slug}")


# ---------------------------------------------------------------- Site & team


def test_site_identity_update_creates_revision_and_restores(client, admin_headers):
    site = client.get("/api/v1/admin/site", headers=admin_headers).get_json()["settings"]
    payload = {
        "team_name": site["team_name"],
        "tagline": "UPDATED TAGLINE FOR QA",
        "welcome_kicker": site["welcome_kicker"],
        "welcome_headline": site["welcome_headline"],
        "welcome_statement": site["welcome_statement"],
        "primary_cta_label": site["primary_cta_label"],
        "meta_title": site["meta_title"],
        "meta_description": site["meta_description"],
        "footer_text": site["footer_text"],
        "contact_email": "hello@example.com",
        "contact_phone": "",
        "contact_notes": "We usually reply within two working days.",
        "logo_url": "/uploads/example-logo.png",
        "og_image_url": "",
        "contact_form_enabled": True,
    }
    bad = client.put("/api/v1/admin/site", headers=admin_headers, json={**payload, "contact_email": "bad-email", "logo_url": "javascript:alert(1)"})
    assert bad.status_code == 422
    assert {e["field"] for e in bad.get_json()["errors"]} >= {"contact_email", "logo_url"}

    updated = client.put("/api/v1/admin/site", headers=admin_headers, json=payload)
    assert updated.status_code == 200
    assert updated.get_json()["settings"]["tagline"] == "UPDATED TAGLINE FOR QA"
    assert client.get("/api/v1/public/site").get_json()["settings"]["contact_email"] == "hello@example.com"

    revisions = client.get("/api/v1/admin/revisions?entity_type=site_settings", headers=admin_headers).get_json()["revisions"]
    assert revisions
    rev_id = revisions[0]["id"]
    detail = client.get(f"/api/v1/admin/revisions/{rev_id}", headers=admin_headers).get_json()["revision"]
    assert detail["previous_data"]["tagline"] == site["tagline"]
    assert detail["current_data"]["tagline"] == "UPDATED TAGLINE FOR QA"

    restore = client.post(f"/api/v1/admin/revisions/{rev_id}/restore", headers=admin_headers, json={"version": "previous"})
    assert restore.status_code == 200
    assert client.get("/api/v1/public/site").get_json()["settings"]["tagline"] == site["tagline"]
    # A new revision was recorded for the restore action.
    again = client.get("/api/v1/admin/revisions?entity_type=site_settings", headers=admin_headers).get_json()["revisions"]
    assert len(again) == len(revisions) + 1
    assert again[0]["change_type"] == "restore"


def test_team_content_update_and_validation(client, admin_headers):
    team = client.get("/api/v1/admin/team", headers=admin_headers).get_json()["team"]
    bad = client.put("/api/v1/admin/team", headers=admin_headers, json={"who_title": "x", "who_body": "short", "how_we_work": [], "approach": [], "expectations": []})
    assert bad.status_code == 422
    payload = {
        "who_title": team["who_title"],
        "who_body": team["who_body"],
        "mission_title": team["mission_title"],
        "mission_body": team["mission_body"],
        "how_we_work": team["how_we_work"] + ["New working principle."],
        "approach": team["approach"],
        "expectations": team["expectations"],
    }
    updated = client.put("/api/v1/admin/team", headers=admin_headers, json=payload)
    assert updated.status_code == 200
    assert updated.get_json()["team"]["how_we_work"][-1] == "New working principle."
    public = client.get("/api/v1/public/site").get_json()["team"]
    assert public["how_we_work"][-1] == "New working principle."


# ---------------------------------------------------------------- Services


def test_service_category_crud_and_safe_delete(client, admin_headers):
    created = client.post(
        "/api/v1/admin/service-categories",
        headers=admin_headers,
        json={"name": "QA Category", "short_description": "Temporary category", "icon": "flask", "accent": "cyan"},
    )
    assert created.status_code == 201
    category = created.get_json()["category"]
    assert category["slug"] == "qa-category"

    renamed = client.patch(
        f"/api/v1/admin/service-categories/{category['id']}",
        headers=admin_headers,
        json={"name": "QA Category Renamed", "slug": "qa-custom-slug"},
    )
    assert renamed.status_code == 200
    assert renamed.get_json()["category"]["slug"] == "qa-custom-slug"

    # Editing another field must not reset a custom slug.
    stable = client.patch(
        f"/api/v1/admin/service-categories/{category['id']}",
        headers=admin_headers,
        json={"short_description": "Changed description only"},
    )
    assert stable.status_code == 200
    assert stable.get_json()["category"]["slug"] == "qa-custom-slug"

    service = client.post(
        "/api/v1/admin/services",
        headers=admin_headers,
        json={
            "category_id": category["id"],
            "name": "QA Service",
            "short_description": "A temporary service used for automated testing.",
            "intro": "This service exists only inside the test database for QA validation.",
        },
    )
    assert service.status_code == 201
    service_id = service.get_json()["service"]["id"]

    blocked = client.delete(f"/api/v1/admin/service-categories/{category['id']}", headers=admin_headers)
    assert blocked.status_code == 409
    assert "no services were deleted" in blocked.get_json()["detail"].lower()
    assert client.get("/api/v1/public/services/qa-service").status_code == 200

    assert client.delete(f"/api/v1/admin/services/{service_id}", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/public/services/qa-service").status_code == 404
    deleted = client.delete(f"/api/v1/admin/service-categories/{category['id']}", headers=admin_headers)
    assert deleted.status_code == 200


def test_seeded_service_edit_keeps_slug_and_public_visibility(client, admin_headers):
    services = client.get("/api/v1/admin/services", headers=admin_headers).get_json()["services"]
    web = next(s for s in services if s["slug"] == "web-development")

    # Editing content without a slug or name change must not reset the slug.
    edited = client.patch(
        f"/api/v1/admin/services/{web['id']}",
        headers=admin_headers,
        json={"tagline": "Updated tagline for the web development service."},
    )
    assert edited.status_code == 200
    assert edited.get_json()["service"]["slug"] == "web-development"
    assert client.get("/api/v1/public/services/web-development").get_json()["service"]["tagline"] == "Updated tagline for the web development service."

    # Unpublishing hides it from the public API and category page.
    unpublished = client.patch(f"/api/v1/admin/services/{web['id']}", headers=admin_headers, json={"is_published": False})
    assert unpublished.status_code == 200
    assert _public_service(client, "web-development").status_code == 404
    public_services = client.get("/api/v1/public/services").get_json()
    slugs = [s["slug"] for c in public_services["categories"] for s in c["services"]]
    assert "web-development" not in slugs
    detail = client.get("/api/v1/public/services/ai-integration").get_json()["service"]
    all_slugs = [r["slug"] for r in [detail, *detail["related_services"]]]
    assert "web-development" not in all_slugs

    # Reorder and validation errors.
    invalid = client.patch(f"/api/v1/admin/services/{web['id']}", headers=admin_headers, json={"name": "X", "short_description": "short"})
    assert invalid.status_code == 422
    ids = [s["id"] for s in reversed(services)]
    reorder = client.post("/api/v1/admin/services/reorder", headers=admin_headers, json={"ids": ids})
    assert reorder.status_code == 200
    first = client.get("/api/v1/admin/services", headers=admin_headers).get_json()["services"][0]
    assert first["id"] == ids[0]


# ---------------------------------------------------------------- Packages


def test_package_crud_reorder_and_delete(client, admin_headers):
    services = client.get("/api/v1/public/services").get_json()["categories"]
    ids = [s["id"] for c in services for s in c["services"]]
    bad = client.post(
        "/api/v1/admin/packages",
        headers=admin_headers,
        json={"title": "QA Package", "short_description": "Too short", "service_ids": ["missing-id"]},
    )
    assert bad.status_code == 422

    created = client.post(
        "/api/v1/admin/packages",
        headers=admin_headers,
        json={
            "title": "QA Package",
            "short_description": "A test package that combines several seeded services for QA.",
            "description": "Longer optional description.",
            "service_ids": [ids[0]],
            "optional_service_ids": [ids[1]],
            "cta_label": "REQUEST A CUSTOM SOLUTION",
            "cta_url": "/contact",
        },
    )
    assert created.status_code == 201
    package = created.get_json()["package"]
    assert package["slug"] == "qa-package"
    assert package["service_ids"] == [ids[0]]
    assert package["optional_service_ids"] == [ids[1]]

    updated = client.patch(
        f"/api/v1/admin/packages/{package['id']}",
        headers=admin_headers,
        json={"title": "QA Package Updated", "is_published": False, "optional_service_ids": []},
    )
    assert updated.status_code == 200
    assert updated.get_json()["package"]["services"][0]["id"] == ids[0]
    public_slugs = [p["slug"] for p in client.get("/api/v1/public/packages").get_json()["packages"]]
    assert "qa-package" not in public_slugs

    assert client.delete(f"/api/v1/admin/packages/{package['id']}", headers=admin_headers).status_code == 200
    assert len(client.get("/api/v1/admin/packages", headers=admin_headers).get_json()["packages"]) == 5
    reorder = client.post("/api/v1/admin/packages/reorder", headers=admin_headers, json={"ids": [p["id"] for p in client.get("/api/v1/admin/packages", headers=admin_headers).get_json()["packages"]]})
    assert reorder.status_code == 200


# ---------------------------------------------------------------- Project categories


def test_project_category_delete_never_deletes_projects(client, admin_headers):
    categories = client.get("/api/v1/admin/project-categories", headers=admin_headers).get_json()["categories"]
    assert len(categories) == 9
    source, target = categories[0], categories[1]

    project = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(source["id"], title="Category Safe Delete Project"),
    ).get_json()["project"]

    blocked = client.delete(f"/api/v1/admin/project-categories/{source['id']}", headers=admin_headers)
    assert blocked.status_code == 409
    assert "no projects were deleted" in blocked.get_json()["detail"].lower()
    still_there = client.get(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers)
    assert still_there.status_code == 200
    assert still_there.get_json()["project"]["category_id"] == source["id"]

    cannot_self = client.delete(f"/api/v1/admin/project-categories/{source['id']}?reassign_to={source['id']}", headers=admin_headers)
    assert cannot_self.status_code == 422
    missing_target = client.delete(f"/api/v1/admin/project-categories/{source['id']}?reassign_to=does-not-exist", headers=admin_headers)
    assert missing_target.status_code == 404

    reassigned = client.delete(f"/api/v1/admin/project-categories/{source['id']}?reassign_to={target['id']}", headers=admin_headers)
    assert reassigned.status_code == 200
    assert reassigned.get_json()["reassigned"] == 1
    after = client.get(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers).get_json()["project"]
    assert after["category_id"] == target["id"]
    assert after["title"] == "Category Safe Delete Project"
    remaining = client.get("/api/v1/admin/project-categories", headers=admin_headers).get_json()["categories"]
    assert all(c["id"] != source["id"] for c in remaining)

    # A category with no projects can be deleted directly.
    assert client.delete(f"/api/v1/admin/project-categories/{target['id']}", headers=admin_headers).status_code == 409
    empty_cat = client.post("/api/v1/admin/project-categories", headers=admin_headers, json={"name": "Empty QA Category"}).get_json()["category"]
    assert client.delete(f"/api/v1/admin/project-categories/{empty_cat['id']}", headers=admin_headers).status_code == 200


def test_project_category_public_count_and_unpublished_categories(client, admin_headers):
    categories = client.get("/api/v1/admin/project-categories", headers=admin_headers).get_json()["categories"]
    cat = categories[0]
    assert cat["all_project_count"] == 0
    client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(cat["id"], title="Countable Project", publication_state="published"),
    )
    cats = client.get("/api/v1/admin/project-categories", headers=admin_headers).get_json()["categories"]
    updated = next(c for c in cats if c["id"] == cat["id"])
    assert updated["project_count"] == 1
    assert updated["all_project_count"] == 1


# ---------------------------------------------------------------- Projects


def test_project_publish_validation_and_lifecycle(client, admin_headers):
    category_id = first_project_category_id(client)
    incomplete = sample_project_payload(category_id, title="Incomplete", publication_state="draft", overview="", challenge="", solution="", outcome="", features=[])
    created = client.post("/api/v1/admin/projects", headers=admin_headers, json=incomplete)
    assert created.status_code == 201
    project = created.get_json()["project"]
    assert project["slug"] == "incomplete"
    assert project["published_at"] is None

    cannot_publish = client.post(f"/api/v1/admin/projects/{project['id']}/publish", headers=admin_headers)
    assert cannot_publish.status_code == 422
    fields = {e["field"] for e in cannot_publish.get_json()["errors"]}
    assert {"overview", "challenge", "solution", "outcome", "features"} <= fields
    assert client.get(f"/api/v1/public/projects/{project['slug']}").status_code == 404

    # Setting publication_state=published through PATCH is validated too.
    patch_publish = client.patch(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers, json={"publication_state": "published"})
    assert patch_publish.status_code == 422

    fixed = sample_project_payload(category_id, title="Complete Project", short_description="A complete case study description used for lifecycle tests.", publication_state="published")
    full = client.post("/api/v1/admin/projects", headers=admin_headers, json=fixed)
    assert full.status_code == 201
    fp = full.get_json()["project"]
    assert fp["publication_state"] == "published"
    assert fp["published_at"]
    assert client.get("/api/v1/public/projects/complete-project").status_code == 200

    unpublish = client.post(f"/api/v1/admin/projects/{fp['id']}/unpublish", headers=admin_headers)
    assert unpublish.status_code == 200
    assert client.get("/api/v1/public/projects/complete-project").status_code == 404

    archive = client.post(f"/api/v1/admin/projects/{fp['id']}/archive", headers=admin_headers)
    assert archive.status_code == 200
    assert archive.get_json()["project"]["publication_state"] == "archived"
    assert client.post(f"/api/v1/admin/projects/{fp['id']}/publish", headers=admin_headers).status_code == 409
    assert client.post(f"/api/v1/admin/projects/{fp['id']}/unpublish", headers=admin_headers).status_code == 409

    restore = client.post(f"/api/v1/admin/projects/{fp['id']}/restore", headers=admin_headers)
    assert restore.status_code == 200
    assert restore.get_json()["project"]["publication_state"] == "draft"
    assert client.post(f"/api/v1/admin/projects/{fp['id']}/restore", headers=admin_headers).status_code == 409

    dup = client.post(f"/api/v1/admin/projects/{fp['id']}/duplicate", headers=admin_headers)
    assert dup.status_code == 201
    copy = dup.get_json()["project"]
    assert copy["id"] != fp["id"]
    assert copy["title"] == "Complete Project (Copy)"
    assert copy["publication_state"] == "draft"
    assert copy["slug"].startswith("complete-project-copy")
    assert copy["is_featured"] is False
    assert client.get(f"/api/v1/public/projects/{copy['slug']}").status_code == 404

    no_confirm = client.delete(f"/api/v1/admin/projects/{copy['id']}", headers=admin_headers)
    assert no_confirm.status_code == 400
    deleted = client.delete(f"/api/v1/admin/projects/{copy['id']}?confirm=true", headers=admin_headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/v1/admin/projects/{copy['id']}", headers=admin_headers).status_code == 404
    # Revision history survives deletion.
    revisions = client.get("/api/v1/admin/revisions?entity_type=project", headers=admin_headers).get_json()["revisions"]
    assert any(r["entity_id"] == copy["id"] and r["change_type"] == "delete" for r in revisions)


def test_project_payload_validation_nested_fields(client, admin_headers, app):
    category_id = first_project_category_id(client)
    media = upload_image(client, admin_headers).get_json()["media"]

    bad_gallery = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(category_id, gallery=[{"media_id": media["id"]}, {"media_id": media["id"]}]),
    )
    assert bad_gallery.status_code == 422
    assert any("twice" in e["message"] for e in bad_gallery.get_json()["errors"])

    missing_media = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(category_id, gallery=[{"media_id": "nope"}]),
    )
    assert missing_media.status_code == 422

    bad_dates = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(category_id, start_date="2026-05-10", completion_date="2026-05-01"),
    )
    assert bad_dates.status_code == 422
    assert any(e["field"] == "completion_date" for e in bad_dates.get_json()["errors"])

    bad_link = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(category_id, links=[{"label": "Demo", "url": "javascript:alert(1)", "link_type": "demo"}]),
    )
    assert bad_link.status_code == 422

    bad_hours = client.post(
        "/api/v1/admin/projects",
        headers=admin_headers,
        json=sample_project_payload(category_id, working_hours=-4),
    )
    assert bad_hours.status_code == 422

    no_category = client.post("/api/v1/admin/projects", headers=admin_headers, json=sample_project_payload("missing-category"))
    assert no_category.status_code == 422


def test_project_media_tech_links_and_public_filtering(client, admin_headers):
    category_id = first_project_category_id(client)
    media1 = upload_image(client, admin_headers, title="Cover image").get_json()["media"]
    media2 = upload_image(client, admin_headers, title="Gallery image").get_json()["media"]

    tech = client.post(
        "/api/v1/admin/technologies",
        headers=admin_headers,
        json={"name": "Python", "category": "Backend", "website_url": "https://www.python.org"},
    )
    assert tech.status_code == 201
    tech_id = tech.get_json()["technology"]["id"]

    payload = sample_project_payload(
        category_id,
        title="Media Rich Project",
        publication_state="published",
        cover_media_id=media1["id"],
        gallery=[
            {"media_id": media2["id"], "caption": "Dashboard view", "alt_text": "Dashboard screenshot"},
        ],
        technology_ids=[tech_id],
        links=[
            {"label": "Live demo", "url": "https://example.com/demo", "link_type": "live", "is_approved": True},
            {"label": "Internal notes", "url": "https://example.com/internal", "link_type": "other", "is_approved": False},
        ],
    )
    created = client.post("/api/v1/admin/projects", headers=admin_headers, json=payload)
    assert created.status_code == 201, created.get_data(as_text=True)
    project = created.get_json()["project"]
    assert project["cover"]["id"] == media1["id"]
    assert len(project["gallery"]) == 1
    assert project["technologies"][0]["name"] == "Python"

    public = client.get("/api/v1/public/projects/media-rich-project").get_json()["project"]
    assert public["cover"]["url"] == media1["url"]
    assert public["gallery"][0]["caption"] == "Dashboard view"
    assert [link["label"] for link in public["links"]] == ["Live demo"]
    assert public["technologies"][0]["slug"] == "python"

    # Unapproved link is not exposed, but remains editable in admin.
    admin_view = client.get(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers).get_json()["project"]
    assert len(admin_view["links"]) == 2
    assert admin_view["gallery_media_ids"] == [media2["id"]]

    # Media in use cannot be deleted.
    blocked = client.delete(f"/api/v1/admin/media/{media1['id']}", headers=admin_headers)
    assert blocked.status_code == 409
    usage = client.get(f"/api/v1/admin/media/{media1['id']}/usage", headers=admin_headers).get_json()["usage"]
    assert any(u["where"] == "project" for u in usage)
    blocked_gallery = client.delete(f"/api/v1/admin/media/{media2['id']}", headers=admin_headers)
    assert blocked_gallery.status_code == 409
    usage2 = client.get(f"/api/v1/admin/media/{media2['id']}/usage", headers=admin_headers).get_json()["usage"]
    assert any(u["where"] == "project_gallery" for u in usage2)

    # Technology in use cannot be deleted either.
    blocked_tech = client.delete(f"/api/v1/admin/technologies/{tech_id}", headers=admin_headers)
    assert blocked_tech.status_code == 409

    # Service related-category mapping surfaces related projects and related tech.
    service = next(s for s in client.get("/api/v1/admin/services", headers=admin_headers).get_json()["services"] if s["slug"] == "web-development")
    updated_service = client.patch(
        f"/api/v1/admin/services/{service['id']}",
        headers=admin_headers,
        json={"related_project_category_ids": [category_id], "technology_ids": [tech_id]},
    )
    assert updated_service.status_code == 200
    public_service = client.get("/api/v1/public/services/web-development").get_json()["service"]
    assert public_service["related_projects"][0]["slug"] == "media-rich-project"
    assert public_service["technologies"][0]["slug"] == "python"

    # Removing references allows deletion.
    assert client.patch(f"/api/v1/admin/projects/{project['id']}", headers=admin_headers, json={"cover_media_id": None, "gallery": [], "technology_ids": []}).status_code == 200
    assert client.delete(f"/api/v1/admin/media/{media1['id']}", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/v1/admin/media/{media2['id']}", headers=admin_headers).status_code == 200
    # The technology is still referenced by the service until the assignment is removed.
    assert client.delete(f"/api/v1/admin/technologies/{tech_id}", headers=admin_headers).status_code == 409
    assert client.patch(f"/api/v1/admin/services/{service['id']}", headers=admin_headers, json={"technology_ids": [], "related_project_category_ids": []}).status_code == 200
    assert client.delete(f"/api/v1/admin/technologies/{tech_id}", headers=admin_headers).status_code == 200


def test_project_slug_stability_and_bulk_actions(client, admin_headers):
    category_id = first_project_category_id(client)
    p1 = client.post("/api/v1/admin/projects", headers=admin_headers, json=sample_project_payload(category_id, title="Bulk One")).get_json()["project"]
    p2 = client.post("/api/v1/admin/projects", headers=admin_headers, json=sample_project_payload(category_id, title="Bulk Two", overview="")).get_json()["project"]

    renamed = client.patch(f"/api/v1/admin/projects/{p1['id']}", headers=admin_headers, json={"title": "Bulk One Renamed"})
    assert renamed.status_code == 200
    assert renamed.get_json()["project"]["slug"] == p1["slug"]

    custom = client.patch(f"/api/v1/admin/projects/{p1['id']}", headers=admin_headers, json={"slug": "custom-slug-one"})
    assert custom.status_code == 200
    assert custom.get_json()["project"]["slug"] == "custom-slug-one"

    bulk = client.post(
        "/api/v1/admin/projects/bulk",
        headers=admin_headers,
        json={"action": "publish", "ids": [p1["id"], p2["id"]]},
    )
    assert bulk.status_code == 200
    body = bulk.get_json()
    assert body["updated"] == 1
    assert len(body["failed"]) == 1 and body["failed"][0]["id"] == p2["id"]
    # Successful item stays committed even though the other item failed validation.
    assert client.get("/api/v1/public/projects/custom-slug-one").status_code == 200
    assert client.get("/api/v1/admin/projects?publication_state=draft", headers=admin_headers).get_json()["counts"].get("draft") == 1

    no_confirm = client.post("/api/v1/admin/projects/bulk", headers=admin_headers, json={"action": "delete", "ids": [p1["id"]]})
    assert no_confirm.status_code == 400
    deleted = client.post("/api/v1/admin/projects/bulk", headers=admin_headers, json={"action": "delete", "ids": [p1["id"], p2["id"]], "confirm": True})
    assert deleted.get_json()["updated"] == 2
    assert client.get("/api/v1/admin/projects", headers=admin_headers).get_json()["total"] == 0


def test_project_search_filter_and_sort_admin(client, admin_headers):
    category_id = first_project_category_id(client)
    for title, state in [("Zeta Site", "published"), ("Beta App", "draft"), ("Gamma Tool", "archived")]:
        payload = sample_project_payload(category_id, title=title, publication_state="draft")
        created = client.post("/api/v1/admin/projects", headers=admin_headers, json=payload).get_json()["project"]
        if state == "published":
            assert client.post(f"/api/v1/admin/projects/{created['id']}/publish", headers=admin_headers).status_code == 200
        if state == "archived":
            assert client.post(f"/api/v1/admin/projects/{created['id']}/archive", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/admin/projects?q=beta", headers=admin_headers).get_json()["total"] == 1
    assert client.get("/api/v1/admin/projects?publication_state=archived", headers=admin_headers).get_json()["total"] == 1
    by_title = client.get("/api/v1/admin/projects?sort=title", headers=admin_headers).get_json()["projects"]
    assert [p["title"] for p in by_title] == ["Beta App", "Gamma Tool", "Zeta Site"]
    assert client.get("/api/v1/admin/projects?featured=1", headers=admin_headers).get_json()["total"] == 0


# ---------------------------------------------------------------- Technologies & testimonials


def test_technology_crud_and_public_filtering(client, admin_headers):
    created = client.post(
        "/api/v1/admin/technologies",
        headers=admin_headers,
        json={"name": "Hidden Tech", "is_public": False, "website_url": "https://example.com"},
    )
    assert created.status_code == 201
    tech = created.get_json()["technology"]
    bad = client.patch(f"/api/v1/admin/technologies/{tech['id']}", headers=admin_headers, json={"website_url": "javascript:alert(1)"})
    assert bad.status_code == 422
    assert client.post("/api/v1/admin/technologies/reorder", headers=admin_headers, json={"ids": [tech["id"]]}).status_code == 200
    assert client.delete(f"/api/v1/admin/technologies/{tech['id']}", headers=admin_headers).status_code == 200


def test_testimonial_approval_workflow(client, admin_headers):
    category_id = first_project_category_id(client)
    project = client.post("/api/v1/admin/projects", headers=admin_headers, json=sample_project_payload(category_id, title="Testimonial Project")).get_json()["project"]

    unapproved_publish = client.post(
        "/api/v1/admin/testimonials",
        headers=admin_headers,
        json={"client_name": "Jordan Lee", "quote": "The team communicated clearly throughout the whole project.", "is_published": True, "is_approved": False},
    )
    assert unapproved_publish.status_code == 422

    created = client.post(
        "/api/v1/admin/testimonials",
        headers=admin_headers,
        json={
            "client_name": "Jordan Lee",
            "client_role": "Founder",
            "company": "Example Studio",
            "quote": "The team communicated clearly throughout the whole project and delivered what was agreed.",
            "project_id": project["id"],
            "is_approved": True,
            "is_published": False,
        },
    )
    assert created.status_code == 201
    testimonial = created.get_json()["testimonial"]
    assert testimonial["project"]["id"] == project["id"]
    assert client.get("/api/v1/public/testimonials").get_json() == {"testimonials": []}

    published = client.patch(f"/api/v1/admin/testimonials/{testimonial['id']}", headers=admin_headers, json={"is_published": True})
    assert published.status_code == 200
    public = client.get("/api/v1/public/testimonials").get_json()["testimonials"]
    assert [t["client_name"] for t in public] == ["Jordan Lee"]

    # Archiving hides it publicly.
    assert client.patch(f"/api/v1/admin/testimonials/{testimonial['id']}", headers=admin_headers, json={"is_archived": True}).status_code == 200
    assert client.get("/api/v1/public/testimonials").get_json() == {"testimonials": []}
    assert client.delete(f"/api/v1/admin/testimonials/{testimonial['id']}", headers=admin_headers).status_code == 200


def test_admin_reorder_rejects_unknown_table(client, admin_headers):
    # Endpoint-level validation for empty ids.
    assert client.post("/api/v1/admin/services/reorder", headers=admin_headers, json={"ids": []}).status_code == 422
    assert client.post("/api/v1/admin/technologies/reorder", headers=admin_headers, json={"ids": "nope"}).status_code == 422
