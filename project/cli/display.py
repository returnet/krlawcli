import json

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from project.law.models import Article, LawInfo, SearchResult

console = Console()


def display_search_results(results: list[SearchResult]) -> None:
    if not results:
        console.print("[yellow]검색 결과가 없습니다.[/yellow]")
        return
    table = Table(title="법령 검색 결과", show_header=True, header_style="bold blue")
    table.add_column("법령명", style="cyan", no_wrap=True)
    table.add_column("유형", style="green")
    table.add_column("lsiSeq", style="dim")
    for r in results:
        table.add_row(r.law_name, r.law_type, r.lsi_seq)
    console.print(table)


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


def display_json(data: object) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _print_article(article: Article) -> None:
    title_line = f"[bold cyan]{article.number}[/bold cyan]"
    if article.title:
        title_line += f" [bold]({article.title})[/bold]"
    console.print(title_line)
    console.print(f"  {article.text}\n")
