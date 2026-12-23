"""O ecra do batch: o que esta a ser feito, e duas barras.

Uma corrida de 200 h sem mostrar nada e indistinguivel de uma corrida
encravada. O que falta saber e sempre o mesmo par: onde vai **esta** particao
e onde vai o **total**.

Desenha-se limpando o ecra e reescrevendo tudo, o que e simples e nao precisa
de contar linhas. Mas so quando ha terminal: com `nohup` ou a redirigir para
um log, as sequencias de escape enchiam o ficheiro de lixo, por isso sem tty
escreve-se uma linha por particao e mais nada.

**O stdout do Python em Windows e cp1252 por omissao**, e os blocos nao cabem
la: a primeira moldura rebentava com `UnicodeEncodeError` e levava a corrida
de 200 h atras dela. Tenta-se passar o stream a UTF-8 e, se nao der, desce-se
a um conjunto ASCII e tiram-se os acentos. Mais vale uma barra feia do que um
`Traceback` ao fim de dois dias.
"""

import sys
import time

FILLED, EMPTY = "\u2588", "\u00b7"
ASCII_FILLED, ASCII_EMPTY = "#", "-"
CLEAR = "\033[H\033[2J"

# Para quando o stream nao aguenta UTF-8.
_FOLD = str.maketrans({
    "\u00e1": "a", "\u00e0": "a", "\u00e2": "a", "\u00e3": "a",
    "\u00e9": "e", "\u00ea": "e", "\u00ed": "i", "\u00f3": "o",
    "\u00f4": "o", "\u00f5": "o", "\u00fa": "u", "\u00e7": "c",
    "\u00c1": "A", "\u00c9": "E", "\u00cd": "I", "\u00d3": "O",
    "\u00da": "U", "\u00c7": "C",
    "\u00b7": "-", "\u2014": "--", "\u2588": "#", "\u2026": "...",
})


def _utf8_ready(stream) -> bool:
    """O stream aguenta os blocos? Tenta passa-lo a UTF-8 se nao aguentar.

    Sem atributo `encoding` o stream e de texto em memoria -- um `StringIO` --
    e aguenta tudo. Tratar isso como "nao aguenta" punha o ecra em ASCII nos
    testes e escondia o caminho que interessa.
    """
    codificacao = getattr(stream, "encoding", None)
    if codificacao is None:
        return True
    try:
        "\u2588".encode(codificacao)
        return True
    except (LookupError, UnicodeEncodeError):
        pass
    try:
        stream.reconfigure(encoding="utf-8")
        return True
    except Exception:
        return False


def bar(done: int, total: int, width: int = 34, ascii_only: bool = False) -> str:
    """A barra, com o preenchido arredondado **para baixo**.

    Para cima mostrava-a cheia antes de o trabalho acabar, que e a mentira
    que mais custa quando faltam 150 h.
    """
    cheia, vazia = ((ASCII_FILLED, ASCII_EMPTY) if ascii_only
                    else (FILLED, EMPTY))
    if total <= 0:
        return "[" + vazia * width + "]"
    cheio = min(width, int(width * done / total))
    return "[" + cheia * cheio + vazia * (width - cheio) + "]"


def fmt_duration(seconds: float) -> str:
    """Segundos ate um minuto, minutos ate uma hora, depois `h` e `m`."""
    seconds = max(0, int(seconds))
    if seconds < 60:
        return "%ds" % seconds
    if seconds < 3600:
        return "%dm %02ds" % divmod(seconds, 60)
    return "%dh %02dm" % (seconds // 3600, seconds % 3600 // 60)


def eta(done: int, total: int, elapsed: float):
    """Segundos que faltam, ou `None` quando nao ha de onde extrapolar.

    Sem nada feito ou sem tempo decorrido nao ha ritmo, e inventar um numero
    e pior que nao mostrar nenhum.
    """
    if done <= 0 or elapsed <= 0 or total <= done:
        return None
    return elapsed / done * (total - done)


class Screen:
    """Desenha o estado da corrida. Sem tty, uma linha por particao."""

    def __init__(self, total: int, stream=None, tty=None,
                 min_interval: float = 0.12, width: int = 34):
        self.total = total
        self.stream = sys.stdout if stream is None else stream
        self.tty = (getattr(self.stream, "isatty", lambda: False)()
                    if tty is None else tty)
        self.min_interval = min_interval
        self.width = width
        self.ascii_only = not _utf8_ready(self.stream)
        self.started = time.monotonic()
        self.done = 0
        self.label = ""
        self.note = ""
        self.cells = 0
        self.cells_done = 0
        self._last = 0.0

    # -- o que esta a ser feito -------------------------------------------

    def partition(self, label: str, done: int, cells: int, note: str = ""):
        """Comeca uma particao. `done` sao as ja acabadas antes desta."""
        self.label = label
        self.note = note
        self.cells = cells
        self.cells_done = 0
        self.done = done
        if self.tty:
            self._draw(force=True)
        else:
            self._line()

    def cell(self, done: int):
        """Quantas celulas desta particao ja estao feitas."""
        self.cells_done = done
        if self.tty:
            self._draw(force=done >= self.cells)

    def finish(self, message: str = ""):
        if self.tty:
            self._draw(force=True)
        if message:
            self._write(message)

    # -- o desenho --------------------------------------------------------

    def _write(self, text: str):
        print(text if not self.ascii_only else text.translate(_FOLD),
              file=self.stream, flush=True)

    def _line(self):
        self._write("%s  %s%s" % (self._progress_text(), self.label,
                                  " · " + self.note if self.note else ""))

    def _progress_text(self) -> str:
        return "[%d/%d]" % (self.done + 1, self.total)

    def _draw(self, force: bool = False):
        agora = time.monotonic()
        if not force and agora - self._last < self.min_interval:
            return
        self._last = agora
        decorrido = agora - self.started
        # O ritmo mede-se em celulas, nao em particoes: com particoes de ~14
        # min, contar so as acabadas dava um ETA parado durante um quarto de
        # hora de cada vez.
        feitas = self.done * self.cells + self.cells_done
        todas = self.total * self.cells
        restam = eta(feitas, todas, decorrido)

        linhas = [
            CLEAR,
            "Camada 0 \u2014 %d partições" % self.total,
            "",
            "  a fazer   %s%s" % (self.label,
                                  " · " + self.note if self.note else ""),
            "  partição  %s  %3d%%   %d/%d células"
            % (bar(self.cells_done, self.cells, self.width, self.ascii_only),
               100 * self.cells_done // max(1, self.cells),
               self.cells_done, self.cells),
            "  total     %s  %3d%%   %d/%d partições"
            % (bar(self.done, self.total, self.width, self.ascii_only),
               100 * self.done // max(1, self.total),
               self.done, self.total),
            "",
            "  decorrido %s%s" % (
                fmt_duration(decorrido),
                "        resta ~%s" % fmt_duration(restam) if restam else ""),
        ]
        self._write("\n".join(linhas))
