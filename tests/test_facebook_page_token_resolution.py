from unittest.mock import patch

from modules.social.facebook_reconciliation import reconcile_facebook_publications
from modules.social.meta_publisher import MetaPublisher, publish_meta_import_slots


class Response:
    status_code = 200

    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


def _ledger(path):
    path.write_text(
        """date,time,platform,piece,asset_filename,status,publication_id,published_at,reach,interactions,DMs,leads
2026-11-09,13:30,Facebook,Prueba,,scheduled,12345,,,,,
""",
        encoding="utf-8",
    )


def test_meta_publisher_prefers_explicit_page_token_over_user_token():
    with patch.object(MetaPublisher, "_ensure_page_token") as ensure:
        publisher = MetaPublisher(
            page_id="page-id",
            dry_run=False,
            environment={
                "PAGE_ACCESS_TOKEN": "page-token",
                "META_ACCESS_TOKEN": "user-token",
            },
        )
    assert publisher.access_token == "page-token"
    ensure.assert_called_once()


def test_reconciler_uses_explicit_page_token_before_user_token(tmp_path):
    ledger = tmp_path / "publication_log_week2.csv"
    _ledger(ledger)
    seen = []

    def get(url, *, params, timeout):
        seen.append(params["access_token"])
        return Response({
            "id": "999_12345",
            "is_published": True,
            "created_time": "2026-11-09T19:30:01+00:00",
        })

    result = reconcile_facebook_publications(
        tmp_path,
        environment={
            "PAGE_ACCESS_TOKEN": "page-token",
            "META_ACCESS_TOKEN": "user-token",
            "FB_PAGE_ID": "999",
        },
        get=get,
    )

    assert seen == ["page-token"]
    assert result["confirmed_published"] == 1
    assert result["updated_rows"] == 0


def test_unverified_facebook_slot_is_quarantined_from_republication(tmp_path):
    tenant = tmp_path / "universe"
    tenant.mkdir()
    (tenant / "meta_import.csv").write_text(
        """Date (YYYY-MM-DD),"Time (HH:MM, 24h)",Timezone,Post Type,Media URL,Caption,Hashtags
2026-12-25,19:00,America/Matamoros,PHOTO,asset.jpg,Prueba,#test
""",
        encoding="utf-8",
    )
    (tenant / "publication_log_week2.csv").write_text(
        """date,time,platform,piece,asset_filename,status,publication_id,published_at,reach,interactions,DMs,leads
2026-12-25,19:00,Facebook,Prueba,asset.jpg,unverified,12345,,,,,
""",
        encoding="utf-8",
    )

    results = publish_meta_import_slots(
        meta_import_path=tenant / "meta_import.csv",
        tenant_root=tenant,
        since="2026-12-25",
        until="2026-12-25",
        dry_run=True,
        environment={},
    )

    assert len(results) == 1
    assert results[0].status == "skipped"
    assert results[0].post_id is None
