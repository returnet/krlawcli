import json
from unittest.mock import patch

from typer.testing import CliRunner

from project.cli.main import app
from project.law.models import Article, LawInfo, SearchResult

runner = CliRunner()


def _mock_search_results():
    return [
        SearchResult(law_name="형법", lsi_seq="61603", law_type="법률"),
        SearchResult(law_name="형사소송법", lsi_seq="12345", law_type="법률"),
    ]


def _mock_law_info():
    return LawInfo(
        law_name="형법",
        lsi_seq="61603",
        articles=[
            Article(
                number="제1조",
                title="범죄의 성립과 처벌",
                text="범죄의 성립과 처벌은 행위시의 법률에 의한다.",
            ),
            Article(
                number="제2조",
                title="국내범",
                text="본법은 대한민국 영역내에서 죄를 범한 내국인과 외국인에게 적용한다.",  # noqa: E501
            ),
        ],
    )


def test_help():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "klaw" in result.output.lower() or "법령" in result.output


def test_search_command_json():
    with patch("project.cli.commands.search_laws", return_value=_mock_search_results()):
        result = runner.invoke(app, ["search", "형법", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert isinstance(data, list)
    assert data[0]["law_name"] == "형법"


def test_search_command_human():
    with patch("project.cli.commands.search_laws", return_value=_mock_search_results()):
        result = runner.invoke(app, ["search", "형법"])
    assert result.exit_code == 0
    assert "형법" in result.output


def test_show_command_json():
    with (
        patch("project.cli.commands.resolve_lsi_seq", return_value="61603"),
        patch("project.cli.commands.fetch_law_info", return_value=_mock_law_info()),
    ):
        result = runner.invoke(app, ["show", "형법", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["law_name"] == "형법"
    assert data["lsiSeq"] == "61603"


def test_article_command_json():
    with (
        patch(
            "project.cli.commands.fetch_article",
            return_value=_mock_law_info().articles[0],
        ),
    ):
        result = runner.invoke(app, ["article", "형법", "제1조", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["article"] == "제1조"


def test_text_command_json():
    with (
        patch("project.cli.commands.resolve_lsi_seq", return_value="61603"),
        patch("project.cli.commands.fetch_law_info", return_value=_mock_law_info()),
    ):
        result = runner.invoke(app, ["text", "형법", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["law_name"] == "형법"


def test_search_command_no_results():
    with patch("project.cli.commands.search_laws", return_value=[]):
        result = runner.invoke(app, ["search", "존재하지않는법령"])
    assert result.exit_code == 0


def test_search_command_help():
    result = runner.invoke(app, ["search", "--help"])
    assert result.exit_code == 0
