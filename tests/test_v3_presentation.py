"""Search views use the public search envelope, including negative evidence."""
from copy import deepcopy

import pytest

from jobradar.presentation import render_error, render_search

LANGS = ("zh", "en", "ja", "ko", "fr", "de", "es", "ru")
ROW = {
    "title": "研发工程师", "company": "例子", "cities": ["深圳", "苏州"],
    "url": "https://example.org/a?q=jobs&x=1", "source_kind": "official", "recruit_type": "campus",
    "last_seen": "2026-12-10T10:00:00Z", "grad_year": 2027, "availability": "observed_recently",
    "degree_min": "本科", "apply_end": "2026-12-31", "variants": 3,
}


def result(**row):
    return {"results": [{**ROW, **row}], "total": 47, "data_as_of": "2026-12-11T08:00:00Z",
            "count_unit": "folded_groups", "truncated": True}


@pytest.mark.parametrize("language", LANGS)
@pytest.mark.parametrize("mode", ["text", "html"])
def test_normal_view_is_localized_without_altering_evidence(language, mode):
    payload = result()
    before = deepcopy(payload)
    view = render_search(payload, language, mode)
    assert payload == before
    for key in ("company", "title", "degree_min", "apply_end", "last_seen"):
        assert ROW[key] in view
    for term in ("深圳", "苏州", "47", "2027", payload["data_as_of"]):
        assert term in view
    if mode == "html":
        assert f'<html lang="{language}">' in view
        assert "https://example.org/a?q=jobs&amp;x=1" in view
        assert 'rel="noopener noreferrer"' in view
    else:
        assert ROW["url"] in view and "<script" not in view
    assert len({render_search(payload, lang, mode) for lang in LANGS}) == len(LANGS)


@pytest.mark.parametrize("code", ["no_data", "invalid", "database", "io", "network"])
def test_error_copy_is_available_for_each_language(code):
    assert len({render_error(code, lang) for lang in LANGS}) == len(LANGS)


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "data:text/html,payload", "file:///etc/hosts",
                                  "//foo", "https:///nohost", "https://user:pass@example.org", "http://[bad",
                                  "https://a\\b", "https://example.org:bad", "https://example.org\n.evil"])
def test_unsafe_link_does_not_reach_any_view(bad):
    for mode in ("html", "text"):
        view = render_search(result(url=bad), "en", mode)
        assert bad not in view
        assert "href=" not in view


def test_escape_untrusted_text_in_all_slots_and_strip_terminal_controls():
    attack = '\x1b[31m\u202e</script><img src=x onerror="alert(1)">'
    payload = result(company=attack, title=attack, cities=[attack], match=attack, source_warnings=[attack],
                     field_warnings=[attack], degree_min=attack, apply_end=attack)
    payload.update(hints=[attack], data_as_of=attack)
    doc = render_search(payload, "zh", "html")
    assert "<img" not in doc and doc.count("</script>") == 1 and "&lt;img" in doc
    for view in [doc, render_search(payload, "zh", "text")]:
        assert "\x1b" not in view and "\u202e" not in view


@pytest.mark.parametrize("state,word", [
    ("closed", "Closed"), ("expired", "Expired"), ("unconfirmed_disabled", "paused"),
    ("unconfirmed_not_seen", "not seen"), ("unconfirmed_stale", "48"),
    ("observed_recently", "Recently"), (None, "Unknown"),
])
def test_availability_distinctions(state, word):
    for mode in ("text", "html"):
        assert word in render_search(result(availability=state), "en", mode)


@pytest.mark.parametrize("scope,label", [("project_listing", "职位列表"), ("source_notice", "公告"), ("unknown", "原文")])
def test_link_label_distinguishes_list_notice_source(scope, label):
    assert label in render_search(result(url_scope=scope), "zh", "text")


def test_empty_with_calendar_and_ambiguous_employer():
    payload = {"results": [], "empty_reason": "company_ambiguous", "company_match": {"candidates": ["甲", "乙"]},
               "calendar": {"apply_url": "https://example.org/c"}}
    for mode in ("text", "html"):
        view = render_search(payload, "zh", mode)
        assert "甲" in view and "乙" in view and "https://example.org/c" in view
        assert "未找到" in view and "日历" in view


def test_coverage_and_evidence_survive_render():
    payload = result(grad_year=None, apply_end=None, source_kind="aggregator",
                     qualification_evidence={"degree": {"conflict": True, "excerpt": "硕士及以上"},
                                            "text_observed_at": "2026-11-01T00:00:00Z"},
                     field_warnings=["原文不一致"], source_warnings=["来源待核对"], match="关键词片段")
    payload.update(snapshot_stale=True, filter_coverage={"grad_year": {"unknown": 38}, "apply_end": {"unknown": None}},
                   hints=["条件说明"])
    for mode in ("text", "html"):
        view = render_search(payload, "zh", mode)
        for term in ("38", "未知", "2026-11-01T00:00:00Z", "硕士及以上", "原文不一致",
                     "来源待核对", "关键词片段", "条件说明", "聚合", "快照"):
            assert term in view


def test_web_is_self_contained_and_accessible():
    view = render_search(result(), "en", "html")
    for term in ("@media print", "aria-pressed", "aria-live", 'type="search"', "window.print()",
                 "Content-Security-Policy", "Compare", "Saved", "viewport", "noscript"):
        assert term in view
    for term in ("innerHTML", "<script src=", "<link ", "fetch(", "localStorage"):
        assert term not in view


@pytest.mark.parametrize("lang,fmt", [("it", "text"), ("en", "xml"), ('" onclick="x', "html")])
def test_unknown_language_and_format_fail_before_render(lang, fmt):
    with pytest.raises(ValueError):
        render_search(result(), lang, fmt)


@pytest.mark.parametrize("fmt", ["text", "html"])
def test_empty_calendar_without_direct_url_is_still_actionable(fmt):
    payload = {"results": [], "empty_reason": "company_not_indexed",
               "calendar": {"entries": 4, "grad_years": [2027, 2026], "project_types": ["暑期实习"],
                            "apply_url": None, "blocked_reason": "外部入口受限", "cli_hint": "internal-only"}}
    view = render_search(payload, "en", fmt)
    assert "2027" in view and "2026" in view and "暑期实习" in view and "外部入口受限" in view
    assert "internal-only" not in view


@pytest.mark.parametrize("fmt", ["text", "html"])
def test_actionable_user_warnings_in_english(fmt):
    payload = result(grad_year_match="unknown", grad_year=None, source_tenant_peers=["sibling"])
    payload.update(frontline_filter={"mode": "default", "excluded_records": 15},
                   text_match_semantics="literal_terms")
    view = render_search(payload, "en", fmt)
    assert "15" in view and "frontline" in view and "duplicates" in view and "eligibility" in view
    assert "Graduation year unconfirmed" in view


@pytest.mark.parametrize("fmt", ["text", "html"])
def test_error_envelope_never_asserts_no_matches(fmt):
    view = render_search({"error": "internal details", "results": []}, "en", fmt)
    assert "internal details" not in view and "No matches" not in view and "Unable" in view


@pytest.mark.parametrize("lang", LANGS)
def test_localized_notes_keep_employer_evidence_and_omit_internal_flags(lang):
    payload = result(grad_year_match="unknown", grad_year=None,
                     source_warnings=["同一招聘租户还登记在其他来源下，岗位可能重复；跨来源数量不能直接相加"],
                     source_tenant_peers=["sibling"], match="原文保留")
    payload.update(hints=["已同时返回届次未标注候选；grad_year_match=unknown需要另行核实，不能宣称符合届次",
                          "已按标题过滤一线门店、房产经纪岗位：3条记录；需包含时使用--include-frontline",
                          "排除关键词仅匹配标题字面量，不代表已排除正文中的资格要求或语义相近岗位"],
                   frontline_filter={"excluded_records": 3})
    view = render_search(payload, lang, "text")
    assert "原文保留" in view and "grad_year_match=" not in view and "--include-frontline" not in view
    assert "同一招聘租户还登记" not in view and "排除关键词仅匹配标题字面量" not in view
    if lang == "en":
        assert "titles only" in view
