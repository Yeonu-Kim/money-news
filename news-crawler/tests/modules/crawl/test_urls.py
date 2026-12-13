import re

import pytest

from app.modules.crawl.urls import normalize_url, url_hash


def test_normalize_lowercases_scheme_and_host_but_not_path():
    assert normalize_url("HTTPS://WWW.Example.COM/Path/A") == "https://www.example.com/Path/A"


def test_normalize_drops_fragment():
    assert normalize_url("https://a.com/x#section") == "https://a.com/x"


@pytest.mark.parametrize("param", ["utm_source", "UTM_Medium", "fbclid", "gclid", "dclid"])
def test_normalize_drops_tracking_params(param: str):
    assert normalize_url(f"https://a.com/x?{param}=1&idxno=7") == "https://a.com/x?idxno=7"


def test_normalize_keeps_article_id_params():
    assert normalize_url("https://a.com/view?idxno=123") == "https://a.com/view?idxno=123"


def test_normalize_sorts_query():
    assert normalize_url("https://a.com/x?b=2&a=1") == "https://a.com/x?a=1&b=2"


def test_normalize_drops_default_port():
    assert normalize_url("https://a.com:443/x") == "https://a.com/x"
    assert normalize_url("http://a.com:80/x") == "http://a.com/x"


def test_normalize_keeps_non_default_port():
    assert normalize_url("https://a.com:8443/x") == "https://a.com:8443/x"
    assert normalize_url("http://a.com:443/x") == "http://a.com:443/x"


def test_normalize_empty_path_becomes_slash():
    assert normalize_url("https://a.com") == "https://a.com/"


def test_normalize_strips_surrounding_whitespace():
    assert normalize_url("  https://a.com/x \n") == "https://a.com/x"


def test_equivalent_variants_share_hash():
    variants = [
        "https://www.a.com/n?idxno=1",
        "HTTPS://WWW.A.COM:443/n?idxno=1&utm_source=x#top",
        "https://www.a.com/n?fbclid=zzz&idxno=1",
    ]
    hashes = {url_hash(normalize_url(v)) for v in variants}
    assert len(hashes) == 1


def test_different_article_ids_have_different_hash():
    assert url_hash(normalize_url("https://a.com/n?idxno=1")) != url_hash(
        normalize_url("https://a.com/n?idxno=2")
    )


def test_url_hash_is_64_hex_chars():
    assert re.fullmatch(r"[0-9a-f]{64}", url_hash("https://a.com/"))
