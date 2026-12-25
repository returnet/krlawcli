import json

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from project.law.models import (
    Annex,
    Article,
    ArticleSearchResult,
    LawInfo,
    SearchResponse,
    SearchResult,
)

console = Console()


def display_search_results(response: SearchResponse) -> None:
    results: list[SearchResult] = response.results
    if not results:
        console.print("[yellow]검색 결과가 없습니다.[/yellow]")
        return
    table = Table(title="법령 검색 결과", show_header=True, header_style="bold blue")
    table.add_column("법령명", style="cyan", no_wrap=True)
    table.add_column("유형", style="green")
    table.add_column("시행일")
    table.add_column("lsiSeq", style="dim")
    for r in results:
        table.add_row(r.law_name, r.law_type, _effective_label(r), r.lsi_seq)
    console.print(table)
    _print_pagination_footer(response)


def display_article_search_results(response: SearchResponse) -> None:
    results: list[ArticleSearchResult] = response.results
    if not results:
        console.print("[yellow]검색 결과가 없습니다.[/yellow]")
        return
    for r in results:
        articles_text = "\n".join(
            f"  [cyan]{m.article_number}[/cyan]"
            + (f" [bold]{m.article_title}[/bold]" if m.article_title else "")
            for m in r.matched_articles
        )
        header = (
            f"[bold]{r.law_name}[/bold]  "
            f"[dim](시행일: {_effective_label(r) or '-'}, lsiSeq: {r.lsi_seq})[/dim]"
        )
        console.print(Panel(articles_text or "(매칭 조문 없음)", title=header))
    _print_pagination_footer(response)


def _effective_label(result: SearchResult | ArticleSearchResult) -> str:
    suffix = "" if result.is_current else " (시행 예정)"
    return result.effective_date + suffix


def _print_pagination_footer(response: SearchResponse) -> None:
    parts = [f"[dim]총 {response.total_count}건 | 페이지 {response.page}[/dim]"]
    if response.has_next:
        parts.append("[dim]다음 페이지: --page 옵션 사용[/dim]")
    console.print("  ".join(parts))


def display_law_info(info: LawInfo) -> None:
    header = f"[bold]{info.law_name}[/bold]  [dim](lsiSeq: {info.lsi_seq})[/dim]"
    if not info.articles:
        console.print(Panel(info.full_text or "(내용 없음)", title=header))
        return
    console.print(Panel("", title=header, expand=False))
    for article in info.articles[:20]:  # 최대 20개 미리보기
        _print_article(article)
    if len(info.articles) > 20:
        console.print(f"[dim]... 외 {len(info.articles) - 20}개 조문[/dim]")


def display_article(article: Article) -> None:
    title_line = f"[bold]{article.number}[/bold]"
    if article.title:
        title_line += f" ({article.title})"
    console.print(Panel(article.text, title=title_line))


def display_full_text(info: LawInfo) -> None:
    console.print(f"[bold]{info.law_name}[/bold]\n")
    if info.full_text:
        console.print(info.full_text)
    else:
        for article in info.articles:
            _print_article(article)


def display_annexes(info: LawInfo) -> None:
    header = f"[bold]{info.law_name}[/bold]  [dim](lsiSeq: {info.lsi_seq})[/dim]"
    if not info.annexes:
        console.print(Panel("(별표 없음)", title=header))
        return

    table = Table(title=header, show_header=True, header_style="bold blue")
    table.add_column("구분", style="cyan", no_wrap=True)
    table.add_column("제목", style="green")
    table.add_column("파일", style="magenta")
    table.add_column("seq", style="dim")
    for annex in info.annexes:
        files = ", ".join(
            label
            for label, url in (
                ("PDF", annex.pdf_url),
                ("HWP", annex.hwp_url),
                ("HWPX", annex.hwpx_url),
                ("BRF", annex.brf_url),
            )
            if url
        )
        table.add_row(annex.label, annex.title, files or "-", annex.seq)
    console.print(table)


def display_annex(annex: Annex) -> None:
    title_line = f"[bold]{annex.label}[/bold]"
    if annex.title:
        title_line += f" ({annex.title})"

    body_parts = [annex.text or "(추출 가능한 텍스트 없음)"]
    links = [
        ("PDF", annex.pdf_url),
        ("HWP", annex.hwp_url),
        ("HWPX", annex.hwpx_url),
        ("BRF", annex.brf_url),
        ("공유", annex.share_url),
    ]
    link_lines = [f"{label}: {url}" for label, url in links if url]
    if link_lines:
        body_parts.append("")
        body_parts.extend(link_lines)

    console.print(Panel("\n".join(body_parts), title=title_line))


def display_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _print_article(article: Article) -> None:
    title_line = f"[bold cyan]{article.number}[/bold cyan]"
    if article.title:
        title_line += f" [bold]({article.title})[/bold]"
    console.print(title_line)
    console.print(f"  {article.text}\n")
