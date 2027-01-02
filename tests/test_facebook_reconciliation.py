import csv

from modules.social.facebook_reconciliation import reconcile_facebook_publications


class Response:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload


def _ledger(path):
    path.write_text(
        "date,time,platform,piece,asset_filename,status,publication_id,published_at,reach,interactions,DMs,leads\n"
        "2026-11-09,13:30,Facebook,Prueba,,scheduled,12345,,,,,\n"
        "2026-11-09,14:00,Facebook,Otra,,scheduled,67890,,,,,\n"
        "2026-11-09,15:00,Facebook,Ya publicada,,published,11111,2026-11-09T21:00:00+00:00,,,,\n",
        encoding="utf-8",
    )


def _read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_dry_run_checks_meta_but_does_not_write(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)
    before = ledger.read_bytes()

    def get(url, *, params, timeout):
        assert params["fields"] == "id,is_published,created_time,scheduled_publish_time"
        assert params["access_token"] == "test-secret"
        if url.endswith("/999_12345"):
            return Response({"id": "999_12345", "is_published": True,
                             "created_time": "2026-11-09T19:30:01+0000"})
        return Response({"id": "999_67890", "is_published": False,
                         "scheduled_publish_time": "2026-11-09T20:00:00+0000"})

    result = reconcile_facebook_publications(
        tmp_path, environment={"META_ACCESS_TOKEN": "test-secret", "FB_PAGE_ID": "999"}, get=get)
    assert result["confirmed_published"] == 1
    assert result["still_scheduled"] == 1
    assert result["updated_rows"] == 0
    assert ledger.read_bytes() == before


def test_apply_updates_only_explicit_meta_confirmation(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)

    def get(url, *, params, timeout):
        if url.endswith("/999_12345"):
            return Response({"id": "999_12345", "is_published": True,
                             "created_time": "2026-11-09T19:30:01+00:00"})
        return Response({"id": "999_67890", "is_published": False})

    result = reconcile_facebook_publications(
        tmp_path, environment={"META_ACCESS_TOKEN": "test-secret", "FB_PAGE_ID": "999"},
        apply=True, get=get)
    rows = _read(ledger)
    assert result["updated_rows"] == 1
    assert rows[0]["status"] == "published"
    assert rows[0]["published_at"] == "2026-11-09T19:30:01+00:00"
    assert rows[1]["status"] == "scheduled"
    assert rows[2]["status"] == "published"


def test_ambiguous_meta_response_never_marks_published(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)

    def get(url, *, params, timeout):
        return Response({"id": "12345", "is_published": True})

    result = reconcile_facebook_publications(
        tmp_path, environment={"META_ACCESS_TOKEN": "test-secret", "FB_PAGE_ID": "999"},
        apply=True, get=get)
    assert result["unverified"] == 2
    assert result["updated_rows"] == 0
    assert all(row["status"] == "scheduled" for row in _read(ledger)[:2])


def test_api_error_is_non_mutating(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)

    def get(url, *, params, timeout):
        return Response({"error": {"message": "not available"}}, status_code=400)

    result = reconcile_facebook_publications(
        tmp_path, environment={"META_ACCESS_TOKEN": "test-secret", "FB_PAGE_ID": "999"},
        apply=True, get=get)
    assert result["unverified"] == 2
    assert result["updated_rows"] == 0
    assert "not available" in result["results"][0]["reason"]
    assert all(row["status"] == "scheduled" for row in _read(ledger)[:2])


def test_empty_queue_does_not_require_token_or_call_meta(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    ledger.write_text(
        "date,time,platform,piece,asset_filename,status,publication_id,published_at,reach,interactions,DMs,leads\n"
        "2026-11-09,15:00,Facebook,Ya publicada,,published,11111,2026-11-09T21:00:00+00:00,,,,\n",
        encoding="utf-8",
    )

    def unexpected_get(*args, **kwargs):
        raise AssertionError("Meta must not be called for an empty queue")

    result = reconcile_facebook_publications(
        tmp_path, environment={}, apply=True, get=unexpected_get
    )
    assert result["checked"] == 0
    assert result["updated_rows"] == 0
    assert result["results"] == []



def test_short_post_id_requires_and_uses_tenant_page_id(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)
    requested = []

    def get(url, *, params, timeout):
        requested_id = url.rsplit("/", 1)[-1]
        requested.append(requested_id)
        return Response({"id": requested_id, "is_published": True,
                         "created_time": "2026-11-09T19:30:01+00:00"})

    result = reconcile_facebook_publications(
        tmp_path, environment={"META_ACCESS_TOKEN": "test-secret", "FB_PAGE_ID": "999"}, get=get
    )

    assert requested == ["999_12345", "999_67890"]
    assert result["confirmed_published"] == 2


def test_short_post_id_without_page_id_is_not_sent_to_meta(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)

    def unexpected_get(*args, **kwargs):
        raise AssertionError("A short Page Post ID must not be queried without its tenant page ID")

    result = reconcile_facebook_publications(
        tmp_path, environment={"META_ACCESS_TOKEN": "test-secret"}, get=unexpected_get
    )

    assert result["unverified"] == 2
    assert result["updated_rows"] == 0
    assert "Falta FB_PAGE_ID" in result["results"][0]["reason"]


def test_default_environment_never_falls_back_to_repository_token(tmp_path):
    tenant = tmp_path / "tenants" / "flexi"
    tenant.mkdir(parents=True)
    (tmp_path / ".env").write_text("PAGE_ACCESS_TOKEN=root-wrong-token\n", encoding="utf-8")
    (tenant / ".env").write_text(
        "FB_PAGE_ID=999\nMETA_ACCESS_TOKEN=tenant-user-token\n", encoding="utf-8"
    )
    ledger = tenant / "publication_log_week2.csv"
    _ledger(ledger)
    seen = []

    def get(url, *, params, timeout):
        seen.append(params["access_token"])
        requested_id = url.rsplit("/", 1)[-1]
        return Response({"id": requested_id, "is_published": True,
                         "created_time": "2026-11-09T19:30:01+00:00"})

    result = reconcile_facebook_publications(tenant, get=get)

    assert seen == ["tenant-user-token", "tenant-user-token"]
    assert result["confirmed_published"] == 2



def test_composite_post_id_must_match_tenant_page_id_when_configured(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    ledger.write_text(
        "date,time,platform,piece,asset_filename,status,publication_id,published_at,reach,interactions,DMs,leads\n"
        "2026-11-09,13:30,Facebook,Prueba,,scheduled,888_12345,,,,,\n",
        encoding="utf-8",
    )
    config = tmp_path / "config.json"
    config.write_text('{"meta":{"page_id":"999"}}', encoding="utf-8")

    def unexpected_get(*args, **kwargs):
        raise AssertionError("A composite ID from another Page must not be queried")

    result = reconcile_facebook_publications(
        tmp_path, environment={"META_ACCESS_TOKEN": "test-secret", "FB_PAGE_ID": "999"}, get=unexpected_get
    )

    assert result["unverified"] == 1
    assert "no coincide" in result["results"][0]["reason"]


def test_env_page_id_must_match_tenant_config_page_id(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)
    (tmp_path / "config.json").write_text('{"meta":{"page_id":"999"}}', encoding="utf-8")

    def unexpected_get(*args, **kwargs):
        raise AssertionError("A mismatched tenant Page ID must not be queried")

    result = reconcile_facebook_publications(
        tmp_path,
        environment={"META_ACCESS_TOKEN": "test-secret", "FB_PAGE_ID": "888"},
        get=unexpected_get,
    )

    assert result["unverified"] == 2
    assert all("no coincide con meta.page_id" in row["reason"] for row in result["results"])
