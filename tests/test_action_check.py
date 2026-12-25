import importlib.util
import subprocess
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "faultline_check", Path(__file__).resolve().parents[1] / "action" / "faultline_check.py"
)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

SCORES = """package,as_of,status,score,release_recency_days,is_archived,is_inactive,open_advisories,possibly_stable
old-lib,2026-12-17,scored,10.0,900,false,false,0,false
gone,2026-12-17,scored,50.0,10,true,false,0,false
requests,2026-12-17,scored,38.7,216,false,false,0,true
fine,2026-12-17,scored,80.0,10,false,false,0,false
"""


def scores(tmp_path):
    path = tmp_path / "scores.csv"
    path.write_text(SCORES, encoding="utf-8")
    return check.load_scores(str(path))


def test_requirements_pyproject_and_lock_files():
    assert check.parse(
        "requirements.txt", "Requests==2.31\nflask>=2 # web\n-r x.txt\nuvicorn[standard]\n"
    ) == {
        "requests",
        "flask",
        "uvicorn",
    }
    pyproject = '[project]\nname="a"\ndependencies=["httpx[http2]>=0.27", "click==8.1"]\n[tool.poetry.dependencies]\npython="^3.11"\nDjango="^5"\n'
    assert check.parse("pyproject.toml", pyproject) == {"httpx", "click", "django"}
    lock = '[[package]]\nname="app"\nsource={editable="."}\n[[package]]\nname="Six"\nversion="1"\n'
    assert check.parse("uv.lock", lock) == {"six"}


def test_findings_follow_the_site_rules(tmp_path):
    s = scores(tmp_path)
    assert [c for c, _ in check.findings(s["old-lib"])] == ["low-activity", "low-activity"]
    assert [c for c, _ in check.findings(s["gone"])] == ["archived"]
    assert check.findings(s["requests"]) == []  # quiet but possibly stable
    assert check.findings(s["fine"]) == []


def test_report_counts_what_it_could_not_check(tmp_path):
    result = check.scan({"app": {"old-lib", "fine", "my-private-pkg"}}, scores(tmp_path))
    assert (result["total"], result["tracked"], len(result["worth"])) == (3, 2, 1)
    text = check.markdown(result, "2026-12-17", "Faultline dependency check")
    assert "old-lib" in text
    assert "1 of the 3 packages here were not checked" in text
    assert "a reason to look, not proof" in text


def test_fail_on_only_fails_for_the_named_findings(tmp_path):
    (tmp_path / "requirements.txt").write_text("gone\nfine\n", encoding="utf-8")
    csv_path = tmp_path / "s.csv"
    csv_path.write_text(SCORES, encoding="utf-8")
    run = lambda *extra: subprocess.run(
        [
            "python",
            str(Path(check.__file__)),
            "--root",
            str(tmp_path),
            "--data",
            str(csv_path),
            *extra,
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert run().returncode == 0
    assert run("--fail-on", "advisory").returncode == 0
    assert run("--fail-on", "archived").returncode == 1
    assert run("--fail-on", "nonsense").returncode == 2


def test_pull_request_mode_reports_only_packages_added(tmp_path):
    git = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (tmp_path / "requirements.txt").write_text("gone\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    (tmp_path / "requirements.txt").write_text("gone\nold-lib\n", encoding="utf-8")
    (tmp_path / "svc").mkdir()
    (tmp_path / "svc" / "requirements.txt").write_text("fine\n", encoding="utf-8")
    projects = check.collect(tmp_path, "HEAD")
    assert projects == {".": {"old-lib"}, "svc": {"fine"}}


def test_optional_and_group_dependencies_count():
    text = (
        '[project]\nname="a"\ndependencies=["httpx"]\n'
        '[project.optional-dependencies]\ndev=["pytest>=8","Ruff"]\n'
        '[dependency-groups]\nlint=["mypy==1.10"]\n'
    )
    assert check.parse("pyproject.toml", text) == {"httpx", "pytest", "ruff", "mypy"}


def test_chat_message_only_when_something_stands_out():
    row = {"package": "oldlib", "score": "20", "status": "inactive", "as_of": "2026-12-17"}
    quiet = check.scan({".": {"oldlib"}}, {})
    assert check.chat_message(quiet, "2026-12-17") == ""
    result = check.scan({".": {"oldlib"}}, {"oldlib": row})
    msg = check.chat_message(result, "2026-12-17", "me/repo")
    assert "oldlib" in msg and "not proof" in msg and "me/repo" in msg


def test_webhook_refuses_plain_http_and_never_raises():
    assert check.post_webhook("http://example.com/x", "hi") is False
    assert check.post_webhook("https://localhost:9/none", "hi") is False


def test_only_new_findings_are_news(tmp_path, capsys, monkeypatch):
    table = scores(tmp_path)

    def report(*names, as_of="2026-12-17"):
        return check.markdown(check.scan({".": set(names)}, table), as_of, "Check")

    first = report("old-lib", "fine")
    assert check.news(first, report("old-lib", "fine", as_of="2026-12-24")) == ""
    text = check.news(first, report("old-lib", "gone"))
    assert "`gone`" in text and "archived on GitHub" in text and "old-lib" not in text
    assert check.news(report("gone"), report("fine")) == ""  # a finding that went away
    assert "`gone`" in check.news(report("fine"), report("gone"))
    assert check.news("a report from before this existed", first) == ""

    (tmp_path / "a.md").write_text(first, encoding="utf-8")
    (tmp_path / "b.md").write_text(report("gone"), encoding="utf-8")
    argv = ["x", "--compare", str(tmp_path / "a.md"), str(tmp_path / "b.md")]
    monkeypatch.setattr("sys.argv", argv)
    assert check.main() == 0
    assert "New since the last check" in capsys.readouterr().out
