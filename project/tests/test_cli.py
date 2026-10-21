import json
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from project.cli.main import app
from project.law.models import (
    Article,
    ArticleMatch,
    ArticleSearchResult,
    LawInfo,
    SearchResponse,
    SearchResult,
)

runner = CliRunner()


def _mock_search_response():
    return SearchResponse(
        results=[
            SearchResult(law_name="형법", lsi_seq="61603", law_type="법률"),
            SearchResult(law_name="형사소송법", lsi_seq="12345", law_type="법률"),
        ],
        total_count=2,
        page=1,
        has_next=False,
    )


def _mock_article_search_response():
    return SearchResponse(
        results=[
            ArticleSearchResult(
                law_name="형법",
                lsi_seq="284025",
                law_type="법령",
                matched_articles=[
                    ArticleMatch(
                        article_number="제250조",
                        article_title="살인, 존속살해",
                    ),
                ],
            ),
        ],
        total_count=101,
        page=1,
        has_next=True,
    )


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
    with patch(
        "project.cli.commands.search_laws", return_value=_mock_search_response()
    ):
        result = runner.invoke(app, ["search", "형법", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert "results" in data
    assert data["results"][0]["law_name"] == "형법"


def test_search_command_human():
    with patch(
        "project.cli.commands.search_laws", return_value=_mock_search_response()
    ):
        result = runner.invoke(app, ["search", "형법"])
    assert result.exit_code == 0
    assert "형법" in result.output


def test_search_command_section_body():
    with patch(
        "project.cli.commands.search_laws",
        return_value=_mock_article_search_response(),
    ):
        result = runner.invoke(app, ["search", "살인", "-s", "body"])
    assert result.exit_code == 0
    assert "형법" in result.output


def test_search_command_section_body_json():
    with patch(
        "project.cli.commands.search_laws",
        return_value=_mock_article_search_response(),
    ):
        result = runner.invoke(app, ["search", "살인", "-s", "body", "--json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["total_count"] == 101
    assert data["has_next"] is True
    assert data["results"][0]["law_name"] == "형법"
    assert data["results"][0]["matched_articles"][0]["article_number"] == "제250조"


def test_search_command_page_option():
    with patch(
        "project.cli.commands.search_laws", return_value=_mock_search_response()
    ) as mock:
        result = runner.invoke(app, ["search", "형법", "--page", "2"])
    assert result.exit_code == 0
    _, kwargs = mock.call_args
    assert kwargs.get("page") == 2


def test_search_command_pagination_footer():
    response = _mock_article_search_response()  # has_next=True
    with patch("project.cli.commands.search_laws", return_value=response):
        result = runner.invoke(app, ["search", "살인", "-s", "body"])
    assert result.exit_code == 0
    assert "101" in result.output  # total_count shown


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
    empty = SearchResponse(results=[], total_count=0, page=1, has_next=False)
    with patch("project.cli.commands.search_laws", return_value=empty):
        result = runner.invoke(app, ["search", "존재하지않는법령"])
    assert result.exit_code == 0


def test_search_command_help():
    result = runner.invoke(app, ["search", "--help"])
    assert result.exit_code == 0
    assert "--section" in result.output or "-s" in result.output
    assert "--page" in result.output or "-p" in result.output


def test_annex_command_json():
    mock_info = MagicMock()
    mock_info.law_name = "근로기준법"
    mock_info.lsi_seq = "265959"
    mock_annex = MagicMock()
    mock_annex.to_dict.return_value = {
        "seq": "17667641",
        "kind": "별표",
        "number": "1",
        "title": "신체장해등급과 재해보상표(제80조 관련)",
    }
    mock_info.annexes = [mock_annex]

    with patch(
        "project.cli.commands.fetch_annexes",
        return_value=mock_info,
        create=True,
    ):
        result = runner.invoke(app, ["annex", "근로기준법", "--json"])

    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["law_name"] == "근로기준법"
    assert data["annexes"][0]["kind"] == "별표"


def test_annex_command_detail_json():
    mock_annex = MagicMock()
    mock_annex.to_dict.return_value = {
        "seq": "17667641",
        "kind": "별표",
        "number": "1",
        "title": "신체장해등급과 재해보상표(제80조 관련)",
        "text": "제1급 1,340일분",
    }

    with patch(
        "project.cli.commands.fetch_annex",
        return_value=mock_annex,
        create=True,
    ):
        result = runner.invoke(
            app,
            ["annex", "근로기준법", "별표 1", "--json"],
        )

    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data["kind"] == "별표"
    assert "1,340일분" in data["text"]


def test_invalid_search_section_does_not_silently_use_name():
    from project.core.exceptions import InvalidArgsError

    with patch("project.cli.commands._make_client") as make_client:
        result = runner.invoke(app, ["search", "법", "-s", "typo"])
    assert isinstance(result.exception, InvalidArgsError)
    make_client.assert_not_called()


def test_run_preserves_error_codes_and_stderr():
    import pytest

    from project.cli.main import run
    from project.core.exceptions import (
        InvalidArgsError,
        KlawError,
        LawNotFoundError,
        NetworkError,
        ParseError,
    )

    for error, code, label in (
        (NetworkError, 1, "네트워크 오류"),
        (ParseError, 2, "파싱 오류"),
        (LawNotFoundError, 3, "법령 없음"),
        (InvalidArgsError, 4, "인수 오류"),
        (KlawError, 1, "오류"),
    ):
        with (
            patch("project.cli.main.app", side_effect=error("test")),
            patch("project.cli.main.typer.echo") as echo,
            pytest.raises(SystemExit) as exc,
        ):
            run()
        assert exc.value.code == code
        echo.assert_called_once_with(f"[{label}] test", err=True)
