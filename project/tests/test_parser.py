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


def test_parse_annexes():
    html = """
    <div id="conTop"><h2>근로기준법</h2></div>
    <div id="conScroll">
      <input type="hidden" id="lsBdyChrCls" value="010202" />
      <a name="byl"></a>
      <ul class="pconfile pb30 pcf_sec01">
        <li style="position: relative;">
          <span class="pcf_cover">
            <a name="J17667641" id="J17667641"></a>
            <a class="blu" onclick="javascript:bylInfoDiv('17667641');" href="#AJAX">
              [별표 1] 신체장해등급과 재해보상표(제80조 관련)
            </a>
            <a
              href="flDownload.do?gubun=&amp;flSeq=156820459&amp;bylClsCd=110201"
              target="_blank"
            >
              <img alt="HWP파일 다운로드" />
            </a>
            <a
              href="flDownload.do?gubun=&amp;flExt=hwpx&amp;flSeq=156820459&amp;bylClsCd=110201"
              target="_blank"
            >
              <img alt="HWP파일 다운로드" />
            </a>
            <a
              href="flDownload.do?gubun=&amp;flSeq=156820461&amp;bylClsCd=110201"
              target="_blank"
            >
              <img alt="PDF파일 다운로드" />
            </a>
          </span>
          <div class="byl_pop">
            <a
              href="flDownload.do?gubun=&amp;flSeq=156820459&amp;bylClsCd=110201"
              target="_blank"
            >
              <div>.hwp</div>
            </a>
            <a
              href="flDownload.do?gubun=&amp;flSeq=156820461&amp;bylClsCd=110201"
              target="_blank"
            >
              <div>.pdf</div>
            </a>
            <textarea>https://www.law.go.kr/법령별표서식/(근로기준법,20251023,별표1)</textarea>
          </div>
        </li>
      </ul>
    </div>
    """

    info = parse_law_html(html, "265959")

    assert len(info.annexes) == 1
    annex = info.annexes[0]
    assert annex.seq == "17667641"
    assert annex.kind == "별표"
    assert annex.number == "1"
    assert annex.title == "신체장해등급과 재해보상표(제80조 관련)"
    assert annex.hwp_url.endswith("flSeq=156820459&bylClsCd=110201")
    assert annex.hwpx_url.endswith("flExt=hwpx&flSeq=156820459&bylClsCd=110201")
    assert annex.pdf_url.endswith("flSeq=156820461&bylClsCd=110201")
    assert annex.share_url.endswith("별표1)")
