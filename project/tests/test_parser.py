from pathlib import Path

import pytest

from project.core.exceptions import ParseError
from project.law.parser import _parse_label, parse_law_html

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def test_parse_law_name():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "284025")
    assert info.law_name == "형법"


def test_parse_articles():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "284025")
    assert len(info.articles) >= 3


def test_parse_article_number():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "284025")
    numbers = [a.number for a in info.articles]
    assert "제1조" in numbers
    assert "제2조" in numbers


def test_parse_article_title():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "284025")
    article1 = next(a for a in info.articles if a.number == "제1조")
    assert article1.title == "범죄의 성립과 처벌"


def test_parse_article_text():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "284025")
    article1 = next(a for a in info.articles if a.number == "제1조")
    assert "범죄의 성립과 처벌은" in article1.text


def test_parse_lsi_seq():
    html = (FIXTURE_DIR / "law_info.html").read_text()
    info = parse_law_html(html, "284025")
    assert info.lsi_seq == "284025"


def test_parse_label_with_title():
    number, title = _parse_label("제1조(범죄의 성립과 처벌)")
    assert number == "제1조"
    assert title == "범죄의 성립과 처벌"


def test_parse_label_without_title():
    number, title = _parse_label("제2조")
    assert number == "제2조"
    assert title == ""


def test_parse_raises_on_empty_html():
    with pytest.raises(ParseError):
        parse_law_html("<html><body></body></html>", "99999")
