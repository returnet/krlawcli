import sys

import typer

from project.cli.commands import (
    annex_command,
    article_command,
    search_command,
    show_command,
    text_command,
)
from project.core.exceptions import (
    InvalidArgsError,
    KlawError,
    LawNotFoundError,
    NetworkError,
    ParseError,
)

app = typer.Typer(
    name="klaw",
    help="대한민국 법령 조회 CLI — law.go.kr 기반",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
)

app.command("search")(search_command)
app.command("show")(show_command)
app.command("article")(article_command)
app.command("text")(text_command)
app.command("annex")(annex_command)


@app.callback()
def main_callback() -> None:
    """KLAW — 대한민국 법령 조회 Agent Skill + CLI."""


def run() -> None:
    try:
        app()
    except NetworkError as e:
        typer.echo(f"[네트워크 오류] {e}", err=True)
        sys.exit(1)
    except ParseError as e:
        typer.echo(f"[파싱 오류] {e}", err=True)
        sys.exit(2)
    except LawNotFoundError as e:
        typer.echo(f"[법령 없음] {e}", err=True)
        sys.exit(3)
    except InvalidArgsError as e:
        typer.echo(f"[인수 오류] {e}", err=True)
        sys.exit(4)
    except KlawError as e:
        typer.echo(f"[오류] {e}", err=True)
        sys.exit(e.exit_code)
    except typer.Exit:
        raise
    except Exception as e:
        typer.echo(f"[예상치 못한 오류] {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    run()
