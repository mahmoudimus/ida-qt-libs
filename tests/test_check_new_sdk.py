from tools.check_new_sdk import normalise_tag, unknown_releases, version_key


def test_normalise_tag_strips_v_prefix_and_suffixes():
    assert normalise_tag("v9.4.0-release") == "9.4.0"
    assert normalise_tag("v9.3.1-sdk.1") == "9.3.1"
    assert normalise_tag("v9.2") == "9.2"


def test_version_key_orders_releases_numerically():
    assert version_key("v9.3") < version_key("v9.3.1-sdk.1")
    assert version_key("v9.3.1-sdk.1") < version_key("v9.4.0-release")
    assert version_key("v9.2") < version_key("v9.10")


def test_older_upstream_releases_are_not_reported():
    # The live upstream repo still lists v9.3 and v9.2. Those are deliberately
    # out of scope, and reporting them would file a spurious issue every day.
    upstream = ["v9.4.0-release", "v9.3.1-sdk.1", "v9.3", "v9.2"]
    known = ["v9.3.1-sdk.1", "v9.4.0-release"]
    assert unknown_releases(upstream, known) == []


def test_unknown_releases_finds_a_new_upstream_tag():
    upstream = ["v9.4.0-release", "v9.3.1-sdk.1", "v9.5.0-release"]
    known = ["v9.4.0-release", "v9.3.1-sdk.1"]
    assert unknown_releases(upstream, known) == ["v9.5.0-release"]


def test_unknown_releases_is_empty_when_matrix_is_current():
    upstream = ["v9.4.0-release"]
    assert unknown_releases(upstream, ["v9.4.0-release"]) == []


def test_unknown_releases_matches_on_version_not_exact_tag():
    # Upstream repackaging (v9.4.0-release -> v9.4.0-sdk.1) must not be
    # reported as a new IDA release.
    upstream = ["v9.4.0-sdk.1"]
    assert unknown_releases(upstream, ["v9.4.0-release"]) == []
