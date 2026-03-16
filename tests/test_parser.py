from pathlib import Path

import pytest

from project.core.exceptions import ParseError
from project.law.parser import parse_law_html

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_law_name():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "61603")
    assert info.law_name == "형법"


def test_parse_articles():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "61603")
    assert len(info.articles) >= 3


def test_parse_article_content():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "61603")
    article1 = next((a for a in info.articles if a.number == "제1조"), None)
    assert article1 is not None
    assert (
        "범죄의 성립과 처벌" in article1.text
        or article1.title == "범죄의 성립과 처벌"
    )


def test_parse_lsi_seq():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "61603")
    assert info.lsi_seq == "61603"


def test_parse_raises_on_empty_html():
    with pytest.raises(ParseError):
        parse_law_html("<html><body></body></html>", "99999")
