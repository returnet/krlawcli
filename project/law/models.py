from dataclasses import dataclass, field


@dataclass
class SearchResult:
    law_name: str
    lsi_seq: str
    law_type: str  # 법률, 시행령, 시행규칙 etc.

    def to_dict(self) -> dict:
        return {
            "law_name": self.law_name,
            "lsi_seq": self.lsi_seq,
            "law_type": self.law_type,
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
class LawInfo:
    law_name: str
    lsi_seq: str
    articles: list[Article] = field(default_factory=list)
    full_text: str = ""

    def to_dict(self) -> dict:
        return {
            "law_name": self.law_name,
            "lsiSeq": self.lsi_seq,
            "articles": [a.to_dict() for a in self.articles],
        }
