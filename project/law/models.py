from dataclasses import dataclass, field
from enum import Enum


class SearchSection(str, Enum):
    LAW_NAME = "lawNm"       # 법령명
    ARTICLE_BODY = "joBody"  # 조문내용
    ARTICLE_TITLE = "joTtl"  # 조문제목


@dataclass
class SearchResult:
    law_name: str
    lsi_seq: str
    law_type: str  # 법률, 대통령령, 고용노동부령 등
    effective_date: str = ""  # YYYYMMDD
    is_current: bool = True  # False면 시행 예정 법령

    def to_dict(self) -> dict:
        return {
            "law_name": self.law_name,
            "lsi_seq": self.lsi_seq,
            "law_type": self.law_type,
            "effective_date": self.effective_date,
            "is_current": self.is_current,
        }


@dataclass
class ArticleMatch:
    article_number: str   # "제2조"
    article_title: str    # "정의"

    def to_dict(self) -> dict:
        return {
            "article_number": self.article_number,
            "article_title": self.article_title,
        }


@dataclass
class ArticleSearchResult:
    law_name: str
    lsi_seq: str
    law_type: str
    matched_articles: list[ArticleMatch]
    effective_date: str = ""  # YYYYMMDD
    is_current: bool = True  # False면 시행 예정 법령

    def to_dict(self) -> dict:
        return {
            "law_name": self.law_name,
            "lsi_seq": self.lsi_seq,
            "law_type": self.law_type,
            "effective_date": self.effective_date,
            "is_current": self.is_current,
            "matched_articles": [a.to_dict() for a in self.matched_articles],
        }


@dataclass
class SearchResponse:
    results: list  # list[SearchResult] or list[ArticleSearchResult]
    total_count: int
    page: int
    has_next: bool

    def to_dict(self) -> dict:
        return {
            "results": [r.to_dict() for r in self.results],
            "total_count": self.total_count,
            "page": self.page,
            "has_next": self.has_next,
        }


@dataclass
class Article:
    number: str  # "제1조"
    title: str
    text: str

    def to_dict(self) -> dict:
        return {
            "article": self.number,
            "title": self.title,
            "text": self.text,
        }


@dataclass
class Annex:
    seq: str
    kind: str
    number: str = ""
    title: str = ""
    text: str = ""
    pdf_url: str = ""
    hwp_url: str = ""
    hwpx_url: str = ""
    brf_url: str = ""
    share_url: str = ""

    @property
    def label(self) -> str:
        return f"{self.kind} {self.number}".strip()

    def to_dict(self) -> dict:
        return {
            "seq": self.seq,
            "kind": self.kind,
            "number": self.number,
            "label": self.label,
            "title": self.title,
            "text": self.text,
            "pdf_url": self.pdf_url,
            "hwp_url": self.hwp_url,
            "hwpx_url": self.hwpx_url,
            "brf_url": self.brf_url,
            "share_url": self.share_url,
        }


@dataclass
class LawInfo:
    law_name: str
    lsi_seq: str
    articles: list[Article] = field(default_factory=list)
    annexes: list[Annex] = field(default_factory=list)
    full_text: str = ""
    chr_cls_cd: str = ""

    def to_dict(self) -> dict:
        return {
            "law_name": self.law_name,
            "lsiSeq": self.lsi_seq,
            "articles": [a.to_dict() for a in self.articles],
        }
