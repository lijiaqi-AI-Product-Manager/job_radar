"""公司归属匹配。始终和直接枚举全部候选的参考算法比较。"""

import random

from jobradar.pipeline import calendar as cal


def _reference(targets, companies):
    names = [n for n, _ in cal.target_names(targets)]
    keys = {n: {n, *targets.get("aliases", {}).get(n, [])} for n in names}
    out = {n: [] for n in names}
    for company in sorted(companies):
        exact = {n for n, values in keys.items() if company in values}
        if exact:
            for name in exact:
                out[name].append(company)
            continue
        hits = [(len(term), n) for n, values in keys.items() for term in values
                if min(len(term), len(company)) >= 2 and (term in company or company in term)]
        best = max((size for size, _ in hits), default=0)
        for name in {n for size, n in hits if size == best}:
            out[name].append(company)
    return out


def test_no_full_cartesian_scan_for_disjoint_keys(monkeypatch):
    names = [chr(0x4E00 + i) + "科技" for i in range(200)]
    companies = {f"南区第{i}分部" for i in range(300)}
    calls = 0
    predicate = cal._matches

    def counted(name, company):
        nonlocal calls
        calls += 1
        return predicate(name, company)

    monkeypatch.setattr(cal, "_matches", counted)
    assert not any(cal.match_targets({"sectors": {"技术": names}}, companies).values())
    assert calls < len(companies) * 2


def test_equal_length_ties_and_duplicate_aliases():
    targets = {"sectors": {"行业": ["甲科技", "乙科技", "科技"]},
               "aliases": {"甲科技": ["甲科技", "研究院", "研究院"], "乙科技": ["研究院"]}}
    companies = {"研究院", "市研究院", "甲科技乙科技", "科技", "甲科技"}
    actual = cal.match_targets(targets, companies)
    assert actual == _reference(targets, companies)
    assert actual["科技"] == ["科技"]


def test_company_contained_in_target_uses_longest_full_key():
    targets = {"sectors": {"行业": ["某地长江科技", "长江科技", "长江"]},
               "aliases": {"长江科技": ["南区研发创新中心"]}}
    assert cal.match_targets(targets, {"江科", "研发创", "长江"}) == {
        "某地长江科技": ["江科"], "长江科技": ["研发创"], "长江": ["长江"],
    }


def test_single_characters_are_exact_only():
    targets = {"sectors": {"行业": ["甲集团", "乙"]}}
    assert cal.match_targets(targets, {"乙", "乙地区", "甲"}) == {"甲集团": [], "乙": ["乙"]}


def test_deterministic_alias_and_province_parity():
    rng = random.Random(4236)
    chars = "甲乙丙丁集团科技地区AB12㐀"

    def word():
        return "".join(rng.choices(chars, k=rng.randint(1, 6)))

    for _ in range(30):
        names = sorted({word() for _ in range(15)})
        targets = {
            "sectors": {"技术": names[:9]},
            "provinces": {"区域": names[6:]},
            "aliases": {n: [word(), word(), "乙集团"] for n in names[::3]},
        }
        companies = {word() for _ in range(40)} | set(names[::4]) | {"乙集团", "集团甲乙集团"}
        assert cal.match_targets(targets, companies) == _reference(targets, companies)
