import gzip
import json
import sqlite3

import pytest

from helpers import T, make_job
from jobradar import cli, local
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect
from jobradar.timeutil import now_ts


@pytest.fixture
def home(tmp_path, monkeypatch):
    # This fixture seeds relative timestamps. Query with the same clock as the seed.
    monkeypatch.setattr("jobradar.core.queries.now_ts", now_ts)
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    jobs = connect(tmp_path / "jobs.db", "jobs")
    text = connect(tmp_path / "jd_text.db", "text")
    js = [make_job(1, subcategory="算法", requirements="PyTorch"),
          make_job(2, source_id="s2", company="字节跳动", subcategory="算法", cities=["北京"])]
    ingest_run(jobs, "s1", js[:1], ts=now_ts())
    ingest_run(jobs, "s2", js[1:], ts=now_ts())
    upsert_texts(text, js, ts=now_ts())
    jobs.close()
    text.close()
    return tmp_path


def run(capsys, *argv):
    cli.main(list(argv))
    return json.loads(capsys.readouterr().out)


def test_collector_keeps_compatible_databases_without_building_search_indexes(tmp_path, monkeypatch, capsys):
    import jobradar.pipeline.crawl as pipeline
    from jobradar.sources import SourceConfig

    source = SourceConfig(id="sample", company="示例公司", adapter="beisen",
                          base_url="https://example.com", enabled=False)
    monkeypatch.setattr("jobradar.sources.load_sources", lambda path: [source])
    monkeypatch.setattr(pipeline, "crawl", lambda *a, **kw: {})
    cli.main(["crawl", "--sources", str(tmp_path), "--out", str(tmp_path)])
    capsys.readouterr()
    for filename, expected in (("jobs.db", 2), ("jd_text.db", 1)):
        with sqlite3.connect(tmp_path / filename) as conn:
            assert conn.execute("PRAGMA user_version").fetchone()[0] == expected


def test_search_envelope(home, capsys):
    out = run(capsys, "search", "--city", "北京")
    assert out["data_as_of"] and out["stale"] is False
    assert [r["company"] for r in out["results"]] == ["字节跳动"]


def test_search_folding_exclusions_and_conflicts_have_same_cli_contract(home, capsys):
    with connect(home / "jobs.db", "jobs") as jobs, connect(home / "jd_text.db", "text") as text:
        rows = [make_job(1, title="软件工程师", degree_min="硕士", requirements="本科及以上学历"),
                make_job(2, title="软件工程师", degree_min="硕士", requirements="本科及以上学历")]
        ingest_run(jobs, "s1", rows, ts=now_ts())
        upsert_texts(text, rows, ts=now_ts())
    out = run(capsys, "search", "--cities", "深圳", "北京", "--exclude-city", "上海", "--grad-year", "2027")
    qq = [r for r in out["results"] if r["company"] == "腾讯"]
    assert len(qq) == 1 and qq[0]["variants"] == 2
    assert qq[0]["qualification_evidence"]["degree"]["conflict"] is True
    assert out["count_unit"] == "folded_groups"
    raw = run(capsys, "search", "--company", "腾讯", "--no-dedupe")
    assert len(raw["results"]) == 2 and raw["count_unit"] == "records"


def test_calendar_cli_automatically_expires_and_can_query_history(home, capsys, monkeypatch):
    from jobradar.core import queries as q
    from jobradar.pipeline import calendar as cal

    jobs = connect(home / "jobs.db", "jobs")
    calendar = connect(home / "calendar.db", "calendar")
    entry = cal.ManualEntry(id="expired", group="独立批次", project_type="校招",
                            apply_end="2026-11-01", as_of="2026-10-01",
                            source={"type": "official_site", "name": "招聘官网", "url": "https://join.qq.com"})
    cal.build(calendar, jobs, manual=[entry], sources=[], targets={"sectors": {}}, ts=T(1))
    calendar.close()
    jobs.close()
    monkeypatch.setattr(q, "now_ts", lambda: "2026-11-01T16:00:00Z")
    assert run(capsys, "calendar", "--origin", "manual")["results"] == []
    assert len(run(capsys, "calendar", "--origin", "manual", "--include-expired")["results"]) == 1
    assert len(run(capsys, "calendar", "--origin", "manual", "--open-on", "2026-11-01")["results"]) == 1


def test_show_found_and_missing(home, capsys):
    assert run(capsys, "show", "s1:1")["results"][0]["requirements"] == "PyTorch"
    out = run(capsys, "show", "nope")
    assert out["found"] is False and out["results"] == []


def test_compare_reports_not_found(home, capsys):
    out = run(capsys, "compare", "腾讯", "字节跳动", "某不存在公司", "--category", "算法")
    assert out["not_found"] == ["某不存在公司"]
    assert out["results"]["腾讯"][0]["requirements"] == "PyTorch"


def test_compare_distinguishes_missing_company_from_no_matching_roles(home, capsys):
    out = run(capsys, "compare", "腾讯", "字节跳动", "未知公司", "--category", "财务")
    assert out["missing_companies"] == ["未知公司"]
    assert out["no_matching_jobs"] == ["腾讯", "字节跳动"]
    assert out["company_matches"]["腾讯"]["match"] == "exact"


def test_diff_and_sources(home, capsys):
    assert len(run(capsys, "diff", "--days", "1")["results"]) == 2
    out = run(capsys, "sources")
    assert out["failing"] == [] and {r["source_id"] for r in out["results"]} == {"s1", "s2"}


def test_sources_summary_is_compact(home, capsys):
    """`sources --summary`：277 行整表 52KB，agent 通常只想知道有没有源坏了。"""
    out = run(capsys, "sources", "--summary")
    assert out["counts"]["sources"] == 2 and out["counts"]["open_jobs"] == 2
    assert out["problems"] == [] and out["results"] == []


def test_diff_by_category(home, capsys):
    """「最近哪类职位新增最多」：按职类聚合，而不是自己比对两次 search（评测 trend-02）。"""
    out = run(capsys, "diff", "--days", "7", "--by", "category")
    assert out["by"] == "category" and out["since"]
    assert out["results"] == [{"category": "技术", "n": 2}]


def test_diff_by_category_with_company_is_actually_scoped(home, capsys):
    """`--by category --company` 曾静默忽略 --company（2026-10-24 外部评审 P0）。"""
    out = run(capsys, "diff", "--days", "7", "--by", "category", "--company", "字节跳动")
    assert out["company_match"]["match"] == "exact"
    assert out["results"] == [{"category": "技术", "n": 1}]     # 腾讯那条不算进来
    assert run(capsys, "diff", "--days", "7", "--by", "category", "--company", "京东")["results"] == []


def test_empty_search_reports_hints(home, capsys):
    """空结果要给「下一步怎么查」：字段没写 ≠ 没有岗位（2026-10-24 外部评审）。

    提示文案用「去掉届别条件」而不是 `--grad-year`：同一段文字也会通过 MCP 返回给
    AI 助手，对后者命令行开关是一句它做不到的指令（2026-10-26 统一措辞）。
    """
    out = run(capsys, "search", "--company", "腾讯", "--grad-year", "2099")
    assert out["results"] == [] and any("届别" in h for h in out["hints"])
    miss = run(capsys, "search", "--company", "京东")
    assert miss["company_match"]["match"] == "none"
    assert any("未收录" in h for h in miss["hints"])
    ok = run(capsys, "search", "--company", "腾讯")
    assert ok["results"] and "hints" not in ok


def test_empty_search_points_to_calendar(home, capsys, monkeypatch):
    """字节/华为这类只做日历的公司：搜不到岗位时要引导到 calendar，而不是只说"没有"。"""
    from jobradar.core import queries as q

    connect(home / "calendar.db", "calendar").close()   # 有日历库才会走引导
    monkeypatch.setattr(q, "calendar_hint", lambda conn, term: {
        "entries": 3, "grad_years": [2027], "project_types": ["秋招正式批"],
        "apply_url": "https://jobs.bytedance.com/campus",
        "cli_hint": f"jobradar calendar --group {term} --table",
        "blocked_reason": "验证码", "hint": f"{term}希望你去他们的招聘页逛一逛哦~",
    })
    out = run(capsys, "search", "--company", "华为")
    assert out["results"] == [] and out["calendar"]["entries"] == 3
    assert any("calendar --group 华为" in h for h in out["hints"])
    assert any("逛一逛" in h for h in out["hints"])


def test_calendar_table_output_is_readable(capsys):
    """日历的 --table 输出要能直接读（以前是 20 个字段堆一行）。"""
    cli._print_calendar_row({
        "group_name": "阿里巴巴", "company": "飞猪", "grad_year": 2027, "project_type": "秋招正式批",
        "tracks": [{"direction": "技术类", "roles": ["后端", "算法"]}],
        "apply_start": "2026-08-01", "apply_end": "2026-09-30", "cities": ["杭州", "北京"],
        "apply_url": "https://talent.alibaba.com/campus",
        "source": {"name": "阿里巴巴校园招聘官网", "date": "2026-08-01"},
        "jd_status": "linked",
    })
    out = capsys.readouterr().out
    for must in ("阿里巴巴 · 2027届 · 秋招正式批", "公司/产品：飞猪", "方向：技术类（后端、算法）",
                 "网申：2026-08-01 ~ 2026-09-30", "城市：杭州、北京", "入口：https://",
                 "来源：阿里巴巴校园招聘官网（2026-08-01）", "JD：可在 search 里查到 JD"):
        assert must in out


def test_search_table_shows_deadline_column(tmp_path, monkeypatch, capsys):
    """岗位的 --table 要带截止日，且「源没说」要显示成「未知」而不是空或「已截止」。

    用户最先想知道的就是"还能不能投"。空字符串看起来像"已经截止"，
    而北森门户全部不返回截止日，把所有岗位都显示成"已截止"是致命的误导。
    """
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    jobs = connect(tmp_path / "jobs.db", "jobs")
    ingest_run(jobs, "s1", [make_job(1, apply_end="2026-11-30"), make_job(2)], ts=T(1))
    jobs.close()
    cli.main(["search", "--table", "--limit", "10"])
    out = capsys.readouterr().out
    assert "截止日 | 公司 | 岗位" in out
    assert "2026-11-30" in out
    assert "未知" in out


def test_table_warns_when_a_recent_source_is_disabled(home, monkeypatch, capsys):
    from jobradar import source_catalog

    monkeypatch.setattr(source_catalog, "catalog", lambda: {"s1": {"enabled": False}})
    cli.main(["search", "--company", "腾讯", "--table"])
    out = capsys.readouterr().out
    assert "来源已停用" in out and "历史观测" in out


def test_stale_data_is_flagged(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    jobs = connect(tmp_path / "jobs.db", "jobs")
    ingest_run(jobs, "s1", [make_job(1)], ts=T(1))
    jobs.close()
    assert run(capsys, "search")["stale"] is True


def test_missing_data_tells_user_to_update(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    with pytest.raises(SystemExit, match="jobradar update"):
        cli.main(["search"])


def test_mirror_prefix(monkeypatch):
    monkeypatch.setenv("JOBRADAR_MIRROR", "https://mirror.example/")
    assert local.asset_urls("jobs.db")[0] == ("mirror", "https://mirror.example/" + local.github_url("jobs.db"))


def test_asset_urls_order(monkeypatch):
    monkeypatch.delenv("JOBRADAR_MIRROR", raising=False)
    assert [m for m, _ in local.asset_urls("x")] == ["github", "gitee"]
    assert [m for m, _ in local.asset_urls("x", prefer="gitee")] == ["gitee", "github"]
    assert local.asset_urls("x", prefer="gitee")[0][1].startswith("https://gitee.com/")


def _sqlite_bytes(tmp_path):
    p = tmp_path / "src.db"
    connect(p, "jobs").close()
    return p.read_bytes()


@pytest.fixture
def no_token(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("JOBRADAR_GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("JOBRADAR_MIRROR", raising=False)


def _client(handler):
    import httpx
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_download_prefers_gzip(tmp_path, no_token):
    import gzip

    import httpx
    body = _sqlite_bytes(tmp_path)
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(200, content=gzip.compress(body))

    used = cli._download("jobs.db", tmp_path / "jobs.db", client=_client(handler))
    assert used == "github" and seen == [local.github_url("jobs.db.gz")]
    assert (tmp_path / "jobs.db").read_bytes() == body


def test_download_falls_back_to_raw_then_next_mirror(tmp_path, no_token):
    import httpx
    body = _sqlite_bytes(tmp_path)
    seen = []

    def handler(request):
        seen.append(str(request.url))
        if "gitee.com" in str(request.url) and str(request.url).endswith("/jobs.db"):
            return httpx.Response(200, content=body)
        if "github.com" in str(request.url):
            raise httpx.ConnectError("blocked")
        return httpx.Response(404)

    used = cli._download("jobs.db", tmp_path / "jobs.db", client=_client(handler))
    assert used == "gitee"
    # 整文件 .gz → 分片探测（.part01）→ 原文件
    assert seen[-3:] == [local.gitee_url("jobs.db.gz"), local.gitee_url("jobs.db.gz.part01"),
                         local.gitee_url("jobs.db")]
    assert (tmp_path / "jobs.db").read_bytes() == body


def test_download_joins_gitee_parts(tmp_path, no_token):
    """Gitee 大文件是分片存放的：整文件 404 时按 .partNN 下载并拼接（gzip 多成员可直接解压）。"""
    import gzip

    import httpx
    body = _sqlite_bytes(tmp_path)
    blob = gzip.compress(body)
    half = len(blob) // 2
    parts = {"jobs.db.gz.part01": blob[:half], "jobs.db.gz.part02": blob[half:]}

    def handler(request):
        url = str(request.url)
        for name, data in parts.items():
            if url.endswith("/" + name):
                return httpx.Response(200, content=data)
        return httpx.Response(404)

    used = cli._download("jobs.db", tmp_path / "jobs.db", client=_client(handler), prefer="gitee")
    assert used == "gitee"
    assert (tmp_path / "jobs.db").read_bytes() == body


def test_download_aborts_slow_mirror_and_falls_back(tmp_path, no_token, monkeypatch):
    """read timeout 管不住"每秒滴几 KB"的连接（2026-10-22 Gitee 卡了 14 分钟），按吞吐兜底。"""
    import gzip

    import httpx
    body = _sqlite_bytes(tmp_path)
    clock = iter([0.0, 31.0] + [31.0] * 100)
    monkeypatch.setattr(cli, "_now", lambda: next(clock))

    def handler(request):
        url = str(request.url)
        if "github.com" in url:  # 慢镜像：30 秒只给 1KB，且文件有 27MB
            return httpx.Response(200, headers={"content-length": "27000000"}, content=iter([b"x" * 1024]))
        if url.endswith("/jobs.db.gz"):
            return httpx.Response(200, content=gzip.compress(body))
        return httpx.Response(404)

    used = cli._download("jobs.db", tmp_path / "jobs.db", client=_client(handler))
    assert used == "gitee"
    assert (tmp_path / "jobs.db").read_bytes() == body


def test_download_private_with_token(tmp_path, monkeypatch):
    import httpx
    monkeypatch.setenv("JOBRADAR_GITHUB_TOKEN", "t0k")
    monkeypatch.delenv("JOBRADAR_MIRROR", raising=False)
    body = _sqlite_bytes(tmp_path)

    def handler(request):
        if request.url.host == "github.com":
            assert "authorization" not in request.headers
            return httpx.Response(404)
        assert request.headers["authorization"] == "Bearer t0k"
        if request.url.path.endswith("/releases/tags/data-latest"):
            return httpx.Response(200, json={"assets": [{"name": "jobs.db", "url": f"https://api.github.com/repos/{local.REPO}/releases/assets/7"}]})
        assert str(request.url) == f"https://api.github.com/repos/{local.REPO}/releases/assets/7"
        assert request.headers["accept"] == "application/octet-stream"
        return httpx.Response(200, content=body)

    cli._download("jobs.db", tmp_path / "jobs.db", client=_client(handler))
    assert (tmp_path / "jobs.db").read_bytes() == body


def test_download_rejects_non_sqlite(tmp_path, no_token):
    import httpx
    client = _client(lambda r: httpx.Response(200, content=b"<html>not found</html>"))
    with pytest.raises(SystemExit, match="不是有效的数据库"):
        cli._download("jobs.db", tmp_path / "jobs.db", client=client)
    assert not (tmp_path / "jobs.db").exists()


@pytest.mark.parametrize("payload", [b"", gzip.compress(b""), b"SQLite format 3\x00"])
def test_empty_download_cannot_replace_good_database(tmp_path, no_token, payload):
    import httpx

    dest = tmp_path / "jobs.db"
    original = _sqlite_bytes(tmp_path)
    dest.write_bytes(original)
    with pytest.raises(SystemExit):
        cli._download("jobs.db", dest, client=_client(lambda request: httpx.Response(200, content=payload)))
    assert dest.read_bytes() == original


def test_wrong_schema_and_wrong_digest_preserve_good_database(tmp_path, no_token):
    import gzip
    import hashlib

    import httpx

    original = _sqlite_bytes(tmp_path)
    dest = tmp_path / "jobs.db"
    dest.write_bytes(original)
    other = tmp_path / "other.db"
    connect(other, "calendar").close()
    with pytest.raises(SystemExit):
        cli._download("jobs.db", dest, client=_client(lambda r: httpx.Response(200, content=other.read_bytes())))
    assert dest.read_bytes() == original
    verified = {}
    digests = {"jobs.db.gz": "sha256:" + "0" * 64, "jobs.db": "sha256:" + "0" * 64}
    def response(request):
        return httpx.Response(200, content=gzip.compress(original, mtime=0) if str(request.url).endswith(".gz") else original)
    with pytest.raises(SystemExit):
        cli._download("jobs.db", dest, client=_client(response), digests=digests, verified=verified)
    assert dest.read_bytes() == original and verified == {}
    digests["jobs.db.gz"] = "sha256:" + hashlib.sha256(gzip.compress(original, mtime=0)).hexdigest()
    cli._download("jobs.db", dest, client=_client(response), digests=digests, verified=verified)
    assert verified == {"jobs.db.gz": digests["jobs.db.gz"]}


def test_download_all_404_explains_private_repo(tmp_path, no_token):
    import httpx
    with pytest.raises(SystemExit, match="GITHUB_TOKEN"):
        cli._download("jobs.db", tmp_path / "jobs.db", client=_client(lambda r: httpx.Response(404)))


def test_download_leaves_no_part_files(tmp_path, no_token):
    """404 分支要先关闭临时文件再删除：Windows 上删除打开中的文件会报 WinError 32。"""
    import httpx
    with pytest.raises(SystemExit):
        cli._download("jobs.db", tmp_path / "jobs.db", client=_client(lambda r: httpx.Response(404)))
    assert list(tmp_path.iterdir()) == []


def test_db_context_closes_connection(tmp_path, monkeypatch):
    """连接必须在退出时关闭：Windows 上未关闭的连接会锁住库，update 的原子替换会失败。"""
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    connect(tmp_path / "jobs.db", "jobs").close()
    with local.db("jobs") as conn:
        assert conn.execute("select count(*) from job").fetchone()[0] == 0
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("select 1")


class _FakeStdout:
    """模拟 Windows 上的 GBK 控制台：只记录 reconfigure 的参数。"""

    encoding = "gbk"

    def __init__(self, tty):
        self._tty = tty
        self.kwargs = {}

    def isatty(self):
        return self._tty

    def reconfigure(self, **kwargs):
        self.kwargs.update(kwargs)


def test_stdio_uses_utf8_for_pipes(monkeypatch):
    """管道输出（agent 读 JSON）统一 UTF-8，避免 GBK 把非常规字符替换成 ?。"""
    out, err = _FakeStdout(False), _FakeStdout(False)
    monkeypatch.setattr(cli.sys, "stdout", out)
    monkeypatch.setattr(cli.sys, "stderr", err)
    cli._configure_stdio()
    assert out.kwargs == {"encoding": "utf-8", "errors": "replace"}
    assert err.kwargs == {"encoding": "utf-8", "errors": "replace"}


def test_stdio_keeps_terminal_encoding(monkeypatch):
    """终端保留系统编码（中文正常显示），只把无法编码的字符降级，不再抛 UnicodeEncodeError。"""
    out = _FakeStdout(True)
    monkeypatch.setattr(cli.sys, "stdout", out)
    monkeypatch.setattr(cli.sys, "stderr", _FakeStdout(True))
    cli._configure_stdio()
    assert out.kwargs == {"errors": "replace"}


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--version"])
    assert e.value.code == 0
    assert capsys.readouterr().out.startswith("jobradar ")


def test_update_downloads_text_by_default(home, monkeypatch, capsys):
    connect(home / "calendar.db", "calendar").close()
    remote_files = {name:(home/name).read_bytes() for name in local.DB_FILES.values()}
    got = []
    def fake(name, dest, client=None, prefer=None, **kwargs):
        dest.write_bytes(remote_files[name])
        got.append(name)
        return "github"
    monkeypatch.setattr(cli, "_download", fake)
    monkeypatch.setattr(cli, "_text_coverage", lambda *a, **k: None)  # 这个用例不测一致性检查
    cli.main(["update"])
    assert sorted(got) == ["calendar.db", "jd_text.db", "jobs.db"]  # 并行下载，完成顺序不保证
    got.clear()
    cli.main(["update", "--jobs-only", "--mirror", "gitee"])
    assert sorted(got) == ["calendar.db", "jobs.db"]


def test_update_downloads_in_parallel(home, monkeypatch, capsys):
    """三个库并行下载：jd_text 最大，串行时总耗时是三者之和（2026-10-22 实测 82s）。"""
    import threading
    connect(home / "calendar.db", "calendar").close()
    barrier, done = threading.Barrier(3, timeout=5), []

    def fake(name, dest, client=None, prefer=None, **kwargs):
        barrier.wait()  # 三个下载必须同时在途
        dest.write_bytes((home / name).read_bytes())
        done.append(name)
        return "github"

    monkeypatch.setattr(cli, "_download", fake)
    monkeypatch.setattr(cli, "_text_coverage", lambda *a, **k: None)  # 这个用例不测一致性检查
    cli.main(["update"])
    assert sorted(done) == ["calendar.db", "jd_text.db", "jobs.db"]


def test_update_calendar_failure_keeps_original_snapshot(home, monkeypatch, capsys):
    original = (home / "jobs.db").read_bytes()
    def fake(name, dest, client=None, prefer=None, **kwargs):
        if name == "calendar.db":
            raise SystemExit("404")
        return "github"
    monkeypatch.setattr(cli, "_download", fake)
    with pytest.raises(SystemExit, match="404"):
        cli.main(["update"])
    assert (home / "jobs.db").read_bytes() == original
    assert not (home / ".active.json").exists()


def test_sources_table_prints_status_columns(home, capsys):
    cli.main(["sources", "--table"])
    out = capsys.readouterr().out
    assert "None | None" not in out
    assert "s1" in out and "ok" in out


def test_trends_table(home, capsys):
    cli.main(["trends", "腾讯", "--table"])
    out = capsys.readouterr().out
    assert "None" not in out and "open" in out


def test_search_full_text(home, capsys):
    out = run(capsys, "search", "--text", "pytorch")
    assert [r["id"] for r in out["results"]] == ["s1:1"] and "PyTorch" in out["results"][0]["match"]


def test_search_full_text_without_text_db(home, capsys):
    (home / "jd_text.db").unlink()
    with pytest.raises(SystemExit):
        cli.main(["search", "--text", "pytorch"])


def test_calendar_build_query_and_stats(home, capsys, tmp_path):
    import yaml
    entries = tmp_path / "entries"
    entries.mkdir()
    (entries / "pdd.yaml").write_text(yaml.safe_dump({"group": "拼多多", "entries": [{
        "id": "pdd-2027-qz", "project_type": "秋招正式批", "grad_year": 2027, "as_of": "2026-10-21",
        "apply_url": "https://careers.pddglobalhr.com/campus/grad", "jd": {"status": "blocked"},
        "source": {"type": "official_site", "name": "拼多多校园招聘官网",
                   "url": "https://careers.pddglobalhr.com/campus/grad"},
    }]}, allow_unicode=True), encoding="utf-8")
    targets = tmp_path / "targets.yaml"
    targets.write_text(yaml.safe_dump({"sectors": {"互联网": ["拼多多", "腾讯", "字节跳动"]},
                                       "blocked": {"拼多多": "验证码"}}, allow_unicode=True), encoding="utf-8")
    cli.main(["calendar-build", "--jobs", str(home / "jobs.db"), "--out", str(home / "calendar.db"),
              "--entries", str(entries), "--targets", str(targets), "--sources", str(tmp_path / "nosources")])
    capsys.readouterr()

    out = run(capsys, "calendar", "--group", "拼多多")
    assert out["data_as_of"] and [r["id"] for r in out["results"]] == ["pdd-2027-qz"]
    assert out["results"][0]["hint"] == "拼多多希望你去他们的招聘页逛一逛哦~"
    auto = run(capsys, "calendar", "--group", "腾讯", "--origin", "auto")["results"]
    assert auto and auto[0]["jd_status"] == "linked"

    st = run(capsys, "stats")
    assert st["calendar"]["targets"] == 3 and st["calendar"]["calendar_covered"] == 3
    assert st["calendar"]["jd_covered"] == 2 and st["jobs"]["open_jobs"] == 2
    assert st["jobs"]["with_jd_text"] == 1


def test_calendar_build_evidence_out_writes_file(home, capsys, tmp_path):
    """`--evidence-out` 曾经因为 `closing()` 顺序错而彻底不可用。

    `jobs_conn` 由 `with closing(...)` 管理，导出证据的调用写在 `with` **外面**，
    传进去的已经是关掉的连接，抛 `Cannot operate on a closed database` ——
    命令返回 0、counts 里也没有 `evidence_companies`，看着像成功（2026-10-26 修）。
    """
    import json

    out = tmp_path / "evidence.jsonl"
    cli.main(["calendar-build", "--jobs", str(home / "jobs.db"),
              "--out", str(home / "calendar.db"), "--evidence-out", str(out)])
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert "evidence_companies" in payload, "导出失败时这个键会整个缺失"
    assert out.exists(), "文件没写出来"
    # 有一家公司的岗位，就该有至少一行证据
    assert out.read_text(encoding="utf-8").strip()


def test_calendar_without_db_tells_user_to_update(home, capsys):
    with pytest.raises(SystemExit, match="jobradar update"):
        cli.main(["calendar"])
def test_text_coverage_reports_missing_rows(tmp_path):
    """正文行覆盖描述缺失情况，不直接推断快照不同代。"""
    import sqlite3
    jobs = sqlite3.connect(tmp_path / "jobs.db")
    jobs.execute("CREATE TABLE job(id TEXT, closed_at TEXT, last_seen TEXT)")
    jobs.executemany("INSERT INTO job VALUES (?,NULL,'2026-10-22T00:00:00Z')", [("a:1",), ("a:2",), ("a:3",), ("a:4",)])
    jobs.commit()
    jobs.close()
    text = sqlite3.connect(tmp_path / "jd_text.db")
    text.execute("CREATE TABLE job_text(job_id TEXT, description TEXT, requirements TEXT)")
    text.executemany("INSERT INTO job_text VALUES (?, 'd', '')", [("a:1",), ("a:2",)])
    text.commit()
    text.close()
    assert cli._text_coverage(tmp_path) == 0.5


def test_text_coverage_none_without_dbs(tmp_path):
    assert cli._text_coverage(tmp_path) is None


def test_text_coverage_does_not_sample_only_newest_jobs(tmp_path):
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(tmp_path / 'jobs.db')) as jobs:
        jobs.execute('CREATE TABLE job(id TEXT, closed_at TEXT, last_seen TEXT)')
        jobs.executemany('INSERT INTO job VALUES (?,NULL,?)', [(f'j:{i}', '2026-11-01' if i<300 else '2026-10-30') for i in range(400)])
        jobs.commit()
    with closing(sqlite3.connect(tmp_path / 'jd_text.db')) as texts:
        texts.execute('CREATE TABLE job_text(job_id TEXT, description TEXT, requirements TEXT)')
        texts.executemany("INSERT INTO job_text VALUES (?,'正文',NULL)", [(f'j:{i}',) for i in range(300,400)])
        texts.commit()
    assert cli._text_coverage(tmp_path) == .25
def test_doctor_reports_field_coverage_and_jd_match(home, capsys):
    """doctor 要告诉用户数据能不能用：字段覆盖率、JD 原文库是否对得上。"""
    cli.main(["doctor"])
    out = json.loads(capsys.readouterr().out)
    assert out["advice"]
    assert set(out["fields"]) >= {"cities", "campus_cities", "grad_year"}
    assert out["jd_text_match"] is not None


def test_doctor_warns_about_stale_source_despite_fresh_snapshot(home, capsys, monkeypatch):
    now = "2026-11-01T00:00:00Z"
    monkeypatch.setattr(cli, "now_ts", lambda: now)
    monkeypatch.setattr(local, "now_ts", lambda: now)
    monkeypatch.setattr("jobradar.core.queries.now_ts", lambda: now)
    with connect(home / "jobs.db", "jobs") as conn:
        conn.execute("UPDATE source_run SET ts=? WHERE source_id='s1'", ("2026-10-28T00:00:00Z",))
        conn.execute("UPDATE source_run SET ts=? WHERE source_id='s2'", (now,))
    out = run(capsys, "doctor")
    assert out["stale"] is False
    assert out["source_health"]["counts"]["stale"] == 1
    assert out["source_health"]["stale_sources"][0]["source_id"] == "s1"
    assert out["source_health"]["stale_sources"][0]["age_hours"] == 96
    assert "源超过 48 小时" in out["advice"]
    assert "jobradar sources --problems" in out["advice"]

def test_sources_problems_shows_only_rejected_or_stale(home, capsys):
    """排障时只想看「没跑成功」的源：rejected 会一直挂着旧岗位，不能被淹没在几百个 ok 里。"""
    from datetime import UTC, datetime

    from helpers import make_job
    from jobradar.pipeline.ingest import ingest_run
    from jobradar.store.migrate import connect

    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    path = home / "jobs.db"
    conn = connect(path, "jobs")
    ingest_run(conn, "s-ok", [make_job(1, source_id="s-ok")], ts=now)
    ingest_run(conn, "s-bad", [make_job(2, source_id="s-bad")], ts=now)
    ingest_run(conn, "s-bad", [], ts=now, ok=False, error="boom")   # 记为 failed
    conn.close()

    cli.main(["sources", "--problems"])
    out = json.loads(capsys.readouterr().out)
    assert [r["source_id"] for r in out["results"]] == ["s-bad"]

def test_update_skips_download_when_digest_unchanged(home, monkeypatch, capsys):
    """增量更新：Release 里 asset 的 sha256 没变就不下载那 20/35MB。"""
    import json as _json

    from jobradar import local
    from jobradar.store.migrate import connect

    for kind, name in (("jobs", "jobs.db"), ("text", "jd_text.db"), ("calendar", "calendar.db")):
        con = connect(home / name, kind)
        con.close()
    digests = {"jobs.db.gz": "d1", "jd_text.db.gz": "d2", "calendar.db.gz": "d3"}
    (home / ".sync.json").write_text(_json.dumps({**digests, "_verified_assets": digests}), encoding="utf-8")
    monkeypatch.setattr(local, "remote_digests", lambda timeout=6.0: dict(digests))
    called = []
    monkeypatch.setattr(cli, "_download", lambda *a, **k: called.append(a) or "github")

    cli.main(["update"])
    out = _json.loads(capsys.readouterr().out)
    assert called == []                       # 一个都没下
    assert out["updated"] == [] and sorted(out["skipped"]) == ["calendar", "jobs", "text"]

def test_update_redownloads_when_local_db_is_corrupt(home, monkeypatch, capsys):
    """本地库损坏时不能因为 digest 没变就跳过下载——否则用户永远卡在坏库上。"""
    import json as _json

    from jobradar import local

    digests = {"jobs.db.gz": "d1", "jd_text.db.gz": "d2", "calendar.db.gz": "d3"}
    (home / ".sync.json").write_text(_json.dumps(digests), encoding="utf-8")
    connect(home / "calendar.db", "calendar").close()
    good = {name: (home / name).read_bytes() for name in ("jobs.db", "jd_text.db", "calendar.db")}
    for name in ("jobs.db", "jd_text.db", "calendar.db"):
        (home / name).write_bytes(b"not a sqlite file")      # 三个都损坏
    monkeypatch.setattr(local, "remote_digests", lambda timeout=6.0: dict(digests))

    called = []

    def fake(name, dest, client=None, prefer=None, **kwargs):
        called.append(name)
        if name in good:
            dest.write_bytes(good[name])                     # 模拟下载到好库
        return "github"

    monkeypatch.setattr(cli, "_download", fake)
    monkeypatch.setattr(cli, "_text_coverage", lambda *a, **k: None)

    cli.main(["update"])
    assert sorted(called) == ["calendar.db", "jd_text.db", "jobs.db"]   # 三个都重下

def test_doctor_reports_corrupt_db_with_advice(home, capsys):
    """库文件损坏时 doctor 要给出可执行的建议，而不是抛 sqlite3.DatabaseError。"""
    (home / "jobs.db").write_bytes(b"not a sqlite file")
    cli.main(["doctor"])
    out = json.loads(capsys.readouterr().out)
    assert out["jobs_db"] is False
    assert "--force" in out["advice"]


def test_corrupt_db_gives_actionable_error_for_every_command(home, capsys):
    """doctor 之外的命令也要给「重下」的指引，不能把 sqlite3 的 traceback 甩给用户。"""
    (home / "jobs.db").write_bytes(b"not a sqlite file")
    for argv in (["stats"], ["search", "--company", "腾讯"], ["sources"]):
        with pytest.raises(SystemExit) as exc:
            cli.main(argv)
        msg = str(exc.value)
        assert "损坏" in msg and "--force" in msg
        assert "Traceback" not in capsys.readouterr().err

def test_download_falls_back_when_parts_are_truncated(tmp_path, no_token):
    """Gitee 分片不完整（只传了一半）时不能直接失败：要退回整文件/下一个镜像。"""
    import gzip

    import httpx
    body = _sqlite_bytes(tmp_path)
    blob = gzip.compress(body)
    half = len(blob) // 2

    def handler(request):
        url = str(request.url)
        if "gitee.com" in url:
            if url.endswith("jobs.db.gz.part01"):
                return httpx.Response(200, content=blob[:half])     # 只有一半的分片
            if url.endswith("/jobs.db"):
                return httpx.Response(200, content=body)            # 整文件可用
            return httpx.Response(404)
        return httpx.Response(404)

    used = cli._download("jobs.db", tmp_path / "jobs.db", client=_client(handler), prefer="gitee")
    assert used == "gitee"
    assert (tmp_path / "jobs.db").read_bytes() == body


def test_download_error_message_is_actionable(tmp_path, no_token):
    """两个镜像都不可达时，报错要告诉用户下一步怎么做，而不是一串 httpx 异常。"""
    import httpx
    import pytest

    def handler(request):
        raise httpx.ConnectError("blocked")

    with pytest.raises(SystemExit) as ei:
        cli._download("jobs.db", tmp_path / "jobs.db", client=_client(handler))
    msg = str(ei.value)
    assert "jobradar update" in msg and "DISTRIBUTION.md" in msg
    assert "--mirror gitee" not in msg


def test_update_help_does_not_promise_unverified_mirror(capsys):
    with pytest.raises(SystemExit) as result:
        cli.main(["update", "--help"])
    assert result.value.code == 0
    help_text = capsys.readouterr().out
    assert "国内网络建议 gitee" not in help_text
    assert "镜像状态" in help_text

def test_commands_without_data_give_actionable_error(tmp_path, monkeypatch, capsys):
    """全新环境第一次跑查询：要告诉用户「先 update」，而不是 KeyError/SQL 报错。"""
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path / "empty"))
    for argv in (["search", "--company", "腾讯"], ["calendar", "--group", "腾讯"], ["stats"]):
        with pytest.raises(SystemExit) as ei:
            cli.main(argv)
        assert "jobradar update" in str(ei.value)


def test_every_subcommand_help_renders():
    """每个子命令的 `--help` 都必须能渲染出来。

    回归背景（2026-10-27 实测）：`--dedupe` 的 help 里写了裸的「9.2%」，
    argparse 会把它当 `%` 格式串去插值，`jobradar search --help` 直接
    `ValueError: unsupported format character`——用户查帮助反而看到 traceback。
    这类问题跑功能测试发现不了，只能挨个渲染一遍 help。
    """
    parser = cli.build_parser()
    subs = next(a for a in parser._actions if a.__class__.__name__ == "_SubParsersAction")
    assert subs.choices, "没有任何子命令"
    for name, sp in subs.choices.items():
        text = sp.format_help()
        assert text.strip(), f"{name}: help 是空的"
        assert name in text or sp.description, f"{name}: help 里没有说明"
