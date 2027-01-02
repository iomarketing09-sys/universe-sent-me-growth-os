"""Graph API error codes must not be mislabeled as missing permissions."""

from modules.intelligence.metrics_snapshot import _classify_insight_error


def test_graph_object_not_found_is_not_classified_as_permission():
    result = {
        "error": (
            "Unsupported get request. Object does not exist, cannot be loaded "
            "due to missing permissions, or does not support this operation."
        ),
        "code": 100,
        "subcode": 33,
        "status": 400,
    }

    assert _classify_insight_error(result) == "object_unavailable"


def test_ambiguous_graph_code_10_is_not_overstated_as_missing_permission():
    result = {
        "error": "Object does not exist or cannot be loaded due to missing permission.",
        "code": 10,
        "status": 400,
    }

    assert _classify_insight_error(result) == "access_or_object"


def test_explicit_graph_permission_error_is_classified_as_permission():
    result = {
        "error": "Permission denied for this operation.",
        "code": 200,
        "status": 400,
    }

    assert _classify_insight_error(result) == "permission"


def test_retired_metric_remains_distinct():
    assert _classify_insight_error("Not a valid insights metric") == "retired"
