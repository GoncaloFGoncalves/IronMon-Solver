"""Todo o filho directo de um painel tem de ter recuo lateral.

Os paineis nao tem padding proprio -- cada filho poe o seu, 14px de lado,
como o `.panel > h2`. Acrescentar um elemento novo e esquecer a regra cola-o
a borda, e e invisivel em revisao de codigo porque o CSS esta noutro sitio
do ficheiro. Aconteceu com os tres paineis novos de uma vez.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parent.parent / "viewer" / "template.html"
VOID = {"input", "br", "img", "hr", "meta", "link", "source"}
# Tabelas ocupam a largura toda de proposito; o h2 poe o seu proprio recuo.
EXEMPT = {"h2", "table", "scroll", "chart"}


def _sideways(body: str) -> bool:
    """A regra poe algum espaco a esquerda ou a direita?"""
    for _, side, value in re.findall(
            r"\b(padding|margin)(-inline|-left|-right)?\s*:\s*([^;]+)", body):
        parts = value.split()
        if side or len(parts) == 1:
            lateral = parts[0]
        else:
            lateral = parts[1]
        if lateral not in ("0", "0px", "auto"):
            return True
    return False


class _Children(HTMLParser):
    """Os filhos directos de cada <section class="panel">, em ordem."""

    def __init__(self):
        super().__init__()
        self.panels: list[tuple[str, list[tuple[str, str]]]] = []
        self.depth = None

    def handle_starttag(self, tag, attrs):
        classes = dict(attrs).get("class", "")
        if tag == "section" and "panel" in classes.split():
            self.panels.append((classes, []))
            self.depth = 0
            return
        if self.depth is None:
            return
        if self.depth == 0:
            self.panels[-1][1].append((tag, classes))
        if tag not in VOID:
            self.depth += 1

    def handle_endtag(self, tag):
        if self.depth is None:
            return
        if tag == "section" and self.depth == 0:
            self.depth = None
            return
        self.depth -= 1


@pytest.fixture(scope="module")
def page():
    text = TEMPLATE.read_text(encoding="utf-8")
    css = "\n".join(re.findall(r"<style>(.*?)</style>", text, re.S))
    padded = set()
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if not _sideways(body):
            continue
        for part in selector.split(","):
            target = part.strip().split()[-1]
            padded.add(target.lstrip(".").split(":")[0])
    parser = _Children()
    parser.feed(text)
    return parser.panels, padded


def test_the_parser_actually_found_the_panels(page):
    # Sem isto o teste passa vazio: a primeira versao deste parser contava a
    # pilha de tags desde o inicio do documento e nao achava filho nenhum.
    panels, _ = page
    assert len(panels) >= 6
    assert all(children for _, children in panels)
    assert sum(len(children) for _, children in panels) >= 25


def test_every_panel_child_has_sideways_padding(page):
    panels, padded = page
    missing = []
    for classes, children in panels:
        for tag, cls in children:
            names = set(cls.split())
            if tag in EXEMPT or names & EXEMPT or names & padded:
                continue
            missing.append((classes, tag, cls or "(sem classe)"))
    assert missing == [], missing


def test_the_note_rule_is_not_scoped_to_one_panel(page):
    # Era `.moveset .note`, logo os paineis novos ficavam sem padding. Agora
    # e `.panel > .note` e apanha todos.
    text = TEMPLATE.read_text(encoding="utf-8")
    assert ".panel > .note" in text
    assert ".moveset .note" not in text
    assert text.count('class="note"') >= 4
