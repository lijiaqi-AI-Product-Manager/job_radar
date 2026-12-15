"""Render an existing search envelope without further database access."""

import re
from base64 import b64encode
from hashlib import sha256
from html import escape
from urllib.parse import urlsplit

from jobradar._view_labels import LABELS

_CONTROLS = re.compile(r"[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
_STATES = {"closed", "expired", "unconfirmed_disabled", "unconfirmed_not_seen",
           "unconfirmed_stale", "observed_recently"}
_ERRORS = {"no_data", "invalid", "database", "io", "network"}


def _labels(lang):
    if lang not in LABELS:
        raise ValueError("Unsupported language")
    return LABELS[lang]


def render_error(code: str, lang: str) -> str:
    """Localized recovery actions. Never echo exception details into a view."""
    if code not in _ERRORS:
        raise ValueError("Unsupported error code")
    return _labels(lang)[code]


def _clean(value, fallback=""):
    if value is None:
        return fallback
    return _CONTROLS.sub(" ", str(value)).strip() or fallback


def _url(value):
    if not isinstance(value, str) or _CONTROLS.search(value) or re.search(r"""[\s\\<>"']""", value):
        return ""
    try:
        parts = urlsplit(value)
        if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None:
            return ""
        # Force validation of malformed or out-of-range ports.
        if parts.port == 0:
            return ""
    except ValueError:
        return ""
    return value


def _link(url, label, web):
    if not url:
        return ""
    if web:
        return f'<a href="{escape(url)}" rel="noopener noreferrer" target="_blank">{escape(label)} ↗</a>'
    return f"{label}  {url}"


def _display_hint(hint, t):
    """Translate known query diagnostics. Keep unknown notes, never rewrite source excerpts."""
    if hint.startswith(("关键词命中不代表", "已按标题过滤一线门店", "该公司已收录，当前筛选",
                        "岗位数据里没有，但日历", "公司名没有唯一确定", "该名称未收录岗位记录",
                        "投递入口：")) or "希望你去他们的招聘页逛一逛" in hint:
        return ""
    if hint.startswith(("按届别筛", "按城市筛", "按职类筛", "城市并集没有", "保留其他条件、去掉", "本次")):
        return t["missing_filter"] if not hint.startswith("本次") or "未复算" in hint else hint
    for prefix, label in (("排除关键词", "keyword_filter"), ("排除城市", "city_filter"),
                          ("职类排除", "category_filter"), ("仅含过去48小时", "recent_only"),
                          ("学历按已标注", "degree_filter"), ("已同时返回届次", "unconfirmed_year")):
        if hint.startswith(prefix):
            return t[label]
    for prefix, label in (("职类「", "category_unknown"), ("排除公司「", "company_filter")):
        if hint.startswith(prefix):
            return f'{t[label]} · {hint[len(prefix):].split("」", 1)[0]}'
    return hint


def _notes(payload, t):
    notes = []
    if payload.get("text_match_semantics") == "literal_terms":
        notes.append(t["literal"])
    frontline = payload.get("frontline_filter") or {}
    if frontline.get("excluded_records") or frontline.get("scope") == "not_counted_for_fulltext":
        notes.append(f'{t["frontline"]} · {_clean(frontline.get("excluded_records"), t["unknown"])}')
    for key, item in (payload.get("filter_coverage") or {}).items():
        label = {"apply_end": "deadline", "grad_year": "graduate", "degree_min": "degree"}.get(key, key)
        notes.append(f'{t.get(label, _clean(key))} · {t["coverage"]} · {_clean(item.get("unknown"), t["unknown"])}')
    hints = [payload.get("hint"), *(payload.get("hints") or [])]
    notes.extend(_display_hint(_clean(h), t) for h in hints if h)
    return list(dict.fromkeys(n for n in notes if n))


def _details(lines, label, web):
    if not lines:
        return ""
    if not web:
        return "\n".join(f"  · {line}" for line in lines)
    content = "".join(f"<p>{escape(line)}</p>" for line in lines)
    return f"<details><summary>{label}</summary>{content}</details>"


def _card(row, t, web):
    unknown = t["unknown"]
    title, company = (_clean(row.get(k), unknown) for k in ("title", "company"))
    cities = " / ".join(_clean(c) for c in row.get("cities") or [] if c) or unknown
    kind = row.get("recruit_type")
    role = t[kind] if kind in {"campus", "intern", "social"} else unknown
    origin = row.get("source_kind")
    source = t[origin] if origin in {"official", "aggregator"} else unknown
    state = row.get("availability")
    status = t[state] if state in _STATES else unknown
    scope = row.get("url_scope")
    url_label = t[scope] if scope in {"project_listing", "source_notice"} else t["source"]
    link = _link(_url(row.get("url")), url_label, web) or unknown
    facts = [(t[label], _clean(row.get(key), unknown)) for label, key in (
        ("deadline", "apply_end"), ("degree", "degree_min"), ("graduate", "grad_year"))]
    last = f'{t["last"]} · {_clean(row.get("last_seen"), unknown)}'
    subtitle = f"{company} · {cities} · {role}"
    evidence = row.get("qualification_evidence") or {}
    degree = evidence.get("degree") or {}
    alerts = [t["conflict"]] if degree.get("conflict") or row.get("degree_match") == "conflict" else []
    if row.get("grad_year_match") == "unknown":
        alerts.append(t["unconfirmed_year"])
    if row.get("source_tenant_peers"):
        alerts.append(t["duplicate"])
    for key in ("source_warnings", "field_warnings"):
        for warning in row.get(key) or []:
            line = _clean(warning)
            if line.startswith("学历字段「") and degree.get("conflict"):
                alerts.append(f'{t["degree"]} · {_clean(degree.get("structured"), unknown)} / '
                              f'{t["evidence"]} · {_clean(degree.get("jd"), unknown)}')
                continue
            for prefix, label in (("同一招聘租户还登记", "duplicate"), ("社招渠道也可能", "cross"),
                                  ("该来源已暂停采集", "unconfirmed_disabled"),
                                  ("该岗位在来源最近一次", "unconfirmed_not_seen"),
                                  ("该来源超过48小时", "unconfirmed_stale")):
                if line.startswith(prefix):
                    line = t[label]
                    break
            if line and line != status and line not in alerts:
                alerts.append(line)
    snippets = [_clean(value) for value in (row.get("match"), degree.get("excerpt")) if value]
    stamp = row.get("text_observed_at") or evidence.get("text_observed_at")
    if snippets or stamp:
        snippets.append(f'{t["text_date"]} · {_clean(stamp, unknown)}')
    detail = _details(snippets, t["evidence"], web)
    if (row.get("variants") or 0) > 1:
        source += f' · {t["records"]} × {_clean(row["variants"])}'
    if not web:
        return "\n".join(filter(None, [
            f"{title} — {subtitle}", f"{status} · {source}",
            "   ".join(f"{label} {value}" for label, value in facts), last,
            *(f"! {line}" for line in alerts), detail, link,
        ]))
    tone = " recent" if state == "observed_recently" else ""
    fields = "".join(f'<div><dt>{key}</dt><dd data-row="{key}">{escape(value)}</dd></div>'
                     for key, value in facts)
    flags = "".join(f'<p class="caution">{escape(line)}</p>' for line in alerts)
    return f"""
<article data-search="{escape(title + ' ' + subtitle)}">
  <div class="bar">
    <div class="state" data-row="{t['status']}"><span class="tag{tone}">{status}</span> {escape(source)}</div>
    <button aria-pressed="false" hidden data-save="☆ {t['save']}" data-saved="★ {t['saved']}"
            aria-label="{t['save']} · {escape(title)} · {escape(company)}">☆ {t['save']}</button>
  </div>
  <div data-row="{t['role']}"><h2>{escape(title)}</h2> <p class="company">{escape(subtitle)}</p></div>
  <dl>{fields}</dl>
  <div data-row="{t['evidence']}">{flags}{detail}</div>
  <footer><small data-row="{t['last']}">{escape(last)}</small><div data-row="{t['source']}">{link}</div></footer>
</article>"""


def _toolbar(t):
    return f"""
<nav id="controls" hidden aria-label="{t['title']}">
  <input type="search" id="filter" placeholder="{t['filter']}" aria-label="{t['filter']}" autocomplete="off">
  <button id="saved" aria-pressed="false">★ {t['saved']} <span id="number">0</span></button>
  <button id="compare" aria-pressed="false" disabled>{t['compare']}</button>
  <button id="clear">{t['clear']}</button>
  <button id="print">{t['print']}</button>
</nav>
<div id="notice" hidden><small>{t['notice']}</small></div>
<noscript>{t['nojs']}</noscript>
<div id="empty" class="empty" hidden>{t['empty']} <button id="reset">{t['clear']}</button></div>
<div id="comparison" tabindex="0" hidden><table aria-label="{t['compare']}"></table></div>"""


def _hash(source):
    return b64encode(sha256(source.encode("utf-8")).digest()).decode("ascii")


def render_search(payload: dict, lang: str, format: str) -> str:
    """Return readable plain text or a standalone printable HTML shortlist."""
    t = _labels(lang)
    if format not in {"text", "html"}:
        raise ValueError("Unsupported search format")
    web = format == "html"
    if payload.get("error"):
        code = payload.get("error_code")
        error = render_error(code, lang) if code in _ERRORS else t["error"]
        if web:
            return (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
                    '<meta name="viewport" content="width=device-width,initial-scale=1">'
                    f'<title>Job Radar</title></head><body><main><h1>Job Radar</h1><p role="alert">{error}</p></main></body></html>')
        return error
    rows = payload["results"]
    stamp = _clean(payload.get("data_as_of"), t["unknown"])
    total = _clean(payload.get("total"), t["unknown"])
    unit = t["groups"] if payload.get("count_unit") == "folded_groups" else t["records"]
    notes = _details(_notes(payload, t), t["notes"], web)
    stale = t["stale"] if payload.get("snapshot_stale") or not payload.get("data_as_of") else ""
    empty, calendar = [], ""
    if not rows:
        empty.append(t["empty"])
        reason = payload.get("empty_reason")
        if reason in {"company_ambiguous", "company_not_indexed", "no_current_jobs"}:
            empty.append(t[reason])
        candidates = (payload.get("company_match") or {}).get("candidates") or []
        if candidates:
            empty.append(" / ".join(_clean(name) for name in candidates))
        calendar_info = payload.get("calendar") or {}
        if calendar_info.get("entries"):
            fields = [t["batches"], _clean(calendar_info["entries"])]
            fields.extend(_clean(item) for key in ("grad_years", "project_types") for item in calendar_info.get(key) or [])
            empty.append(" · ".join(fields))
        if calendar_info.get("blocked_reason"):
            empty.append(_clean(calendar_info["blocked_reason"]))
        calendar = _link(_url(calendar_info.get("apply_url")), t["calendar"], web)
    cards = [_card(row, t, web) for row in rows]
    if not web:
        intro = "\n".join(filter(None, [
            f'{t["title"]} · {t["shown"]} {len(rows)} / {total} {unit}',
            f'{t["as_of"]} {stamp}', stale, t["verify"], *empty, calendar,
        ]))
        return "\n\n".join(filter(None, [intro, *[f"{i}. {card}" for i, card in enumerate(cards, 1)], notes]))

    from jobradar._view_web import SCRIPT, STYLE

    csp = (f"default-src 'none'; style-src 'sha256-{_hash(STYLE)}'; script-src 'sha256-{_hash(SCRIPT)}'; "
           "base-uri 'none'; form-action 'none'")
    warning = f'<p class="caution">{stale}</p>' if stale else ""
    content = (_toolbar(t) + '<section id="board">' + "".join(cards) + "</section>" if rows else
               '<section class="empty">' + "".join(f"<p>{escape(line)}</p>" for line in empty) + calendar + "</section>")
    script = f"<script>{SCRIPT}</script>" if rows else ""
    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{t['title']} · Job Radar</title><style>{STYLE}</style></head>
<body><main>
<header><strong class="brand"><svg viewBox="0 0 36 36" aria-hidden="true">
<circle cx="18" cy="18" r="18" fill="#0c3848"/><g fill="none" stroke="#73eac2" stroke-width="1.5">
<circle cx="18" cy="18" r="12"/><circle cx="18" cy="18" r="6"/><path d="M18 18L27 9"/></g>
<circle cx="18" cy="18" r="2" fill="white"/><circle cx="10" cy="21" r="2" fill="#73eac2"/></svg>Job Radar</strong>
<span>{t['as_of']} · {escape(stamp)}</span></header>
<div class="bar"><h1>{t['title']}</h1>
<div class="count" aria-live="polite" aria-atomic="true">{t['shown']} <span id="visible">{len(rows)}</span> / {escape(total)} {unit}</div></div>
<p class="muted">{t['verify']}</p>{warning}{notes}{content}
</main>{script}</body></html>"""
