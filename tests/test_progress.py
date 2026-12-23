"""O ecrã do batch: o que está a ser feito, e as duas barras."""

import io

import pytest

from mon.progress import Screen, bar, eta, fmt_duration


def test_an_empty_bar_and_a_full_one():
    assert bar(0, 10, width=10) == "[" + "·" * 10 + "]"
    assert bar(10, 10, width=10) == "[" + "█" * 10 + "]"


def test_a_half_bar_rounds_down():
    # Arredondar para cima mostrava a barra cheia antes de o trabalho acabar,
    # que e a mentira que mais custa numa corrida de 200 h.
    assert bar(5, 10, width=10).count("█") == 5
    assert bar(9, 10, width=10).count("█") == 9
    assert bar(99, 100, width=10).count("█") == 9


def test_a_bar_with_no_total_is_empty_not_a_crash():
    assert bar(0, 0, width=6) == "[" + "·" * 6 + "]"


def test_a_bar_never_overflows():
    assert len(bar(999, 10, width=10)) == 12
    assert bar(999, 10, width=10).count("█") == 10


def test_durations_read_in_the_unit_that_matters():
    assert fmt_duration(0) == "0s"
    assert fmt_duration(45) == "45s"
    assert fmt_duration(90) == "1m 30s"
    assert fmt_duration(3600) == "1h 00m"
    assert fmt_duration(3600 * 51 + 60 * 7) == "51h 07m"


def test_the_eta_is_none_until_there_is_something_to_extrapolate_from():
    assert eta(0, 100, elapsed=10.0) is None
    assert eta(5, 100, elapsed=0.0) is None


def test_the_eta_extrapolates_from_what_is_done():
    # 10 de 100 em 10 s -> 1 s cada -> faltam 90.
    assert eta(10, 100, elapsed=10.0) == pytest.approx(90.0)


def test_the_screen_says_what_is_being_done_and_shows_both_bars():
    out = io.StringIO()
    screen = Screen(stream=out, tty=True, total=720, min_interval=0.0)
    screen.partition("brock / guts", 3, cells=1620, note="nível 19 vs 18")
    screen.cell(551)
    texto = out.getvalue()
    assert "brock / guts" in texto
    assert "nível 19 vs 18" in texto
    # Duas barras: a da particao e a do total.
    assert "partição" in texto and "total" in texto
    assert texto.count("[\u2588") + texto.count("[\u00b7") >= 2
    assert "551/1620" in texto
    assert "3/720" in texto


def test_without_a_tty_each_partition_is_one_line():
    # Para um log: o que interessa e saber onde vai, sem barras a redesenhar.
    out = io.StringIO()
    screen = Screen(stream=out, tty=False, total=720)
    screen.partition("brock / guts", 3, cells=1620, note="nível 19 vs 18")
    for n in (1, 500, 1620):
        screen.cell(n)
    linhas = out.getvalue().strip().splitlines()
    assert len(linhas) == 1, linhas
    assert "[4/720]" in linhas[0]
    assert "brock / guts" in linhas[0] and "nível 19 vs 18" in linhas[0]


def test_without_a_tty_nothing_clears_the_screen():
    # Correr com nohup ou a redirigir para um log nao pode encher o ficheiro
    # de sequencias de escape.
    out = io.StringIO()
    screen = Screen(stream=out, tty=False, total=10)
    screen.partition("brock / none", 1, cells=100)
    screen.cell(50)
    assert "\033" not in out.getvalue()


def test_with_a_tty_the_screen_is_cleared_before_each_frame():
    out = io.StringIO()
    screen = Screen(stream=out, tty=True, total=10, min_interval=0.0)
    screen.partition("brock / none", 1, cells=100)
    assert "\033[H\033[2J" in out.getvalue()


def test_frames_are_throttled_so_the_terminal_keeps_up():
    out = io.StringIO()
    screen = Screen(stream=out, tty=True, total=10, min_interval=3600.0)
    screen.partition("brock / none", 1, cells=100)
    antes = len(out.getvalue())
    for n in range(1, 50):
        screen.cell(n)
    # O primeiro desenho passa; os seguintes esperam pelo intervalo.
    assert len(out.getvalue()) == antes


def test_the_final_frame_is_never_throttled():
    # Senao a barra fica parada nos 98% quando o trabalho acabou.
    out = io.StringIO()
    screen = Screen(stream=out, tty=True, total=10, min_interval=3600.0)
    screen.partition("brock / none", 1, cells=100)
    antes = len(out.getvalue())
    screen.cell(100)
    assert len(out.getvalue()) > antes


def test_a_stream_that_cannot_take_blocks_falls_back_to_ascii():
    # O stdout do Python em Windows e cp1252 por omissao: a primeira moldura
    # rebentava com UnicodeEncodeError e levava a corrida de 200 h atras dela.
    import io as _io
    bruto = _io.BytesIO()
    cp1252 = _io.TextIOWrapper(bruto, encoding="cp1252", newline="")
    # Sem `reconfigure` disponivel nao ha como salvar o stream.
    cp1252.reconfigure = lambda **kw: (_ for _ in ()).throw(OSError())
    screen = Screen(stream=cp1252, tty=True, total=10, min_interval=0.0)
    assert screen.ascii_only is True
    screen.partition("elite-4 / intimidate", 3, cells=1620,
                     note="espécies 141-160 · nível 86 vs 80")
    screen.cell(551)
    cp1252.flush()
    texto = bruto.getvalue().decode("cp1252")
    # Desenhou, e sem nada que o cp1252 nao aguente.
    assert "#" in texto and "\u2588" not in texto
    assert "especies" in texto and "nivel" in texto
    assert "particao" in texto


def test_a_utf8_stream_keeps_the_blocks():
    import io as _io
    bruto = _io.BytesIO()
    utf8 = _io.TextIOWrapper(bruto, encoding="utf-8", newline="")
    screen = Screen(stream=utf8, tty=True, total=10, min_interval=0.0)
    assert screen.ascii_only is False
    screen.partition("brock / none", 0, cells=100, note="espécies 1-20")
    screen.cell(50)
    utf8.flush()
    texto = bruto.getvalue().decode("utf-8")
    assert "\u2588" in texto and "espécies" in texto
