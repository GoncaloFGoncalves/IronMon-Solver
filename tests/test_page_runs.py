"""A pagina construida tem de **correr**, nao so compilar.

Um erro em runtime num painel rebenta o script todo e a pagina fica em
branco sem dizer nada. Aqui monta-se um DOM minimo em node, corre-se o
`init()` e conta-se o que ficou desenhado.
"""

import json
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parent.parent / "docs" / "index.html"

SHIM = """
class El {
  constructor(tag) {
    this.tagName = (tag || "div").toUpperCase();
    this.children = []; this.dataset = {}; this.style = {}; this.classList = {
      toggle: () => {}, add: () => {}, remove: () => {},
      contains: () => false };
    this._text = ""; this.className = ""; this.hidden = false; this.options = [];
  }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() {
    return this._text + this.children.map(c => c.textContent).join("");
  }
  set innerHTML(v) { this._html = v; this.children = []; }
  get innerHTML() { return this._html || ""; }
  append(...kids) {
    for (const k of kids) this.children.push(typeof k === "string" ? new El("text") : k);
  }
  appendChild(k) { this.append(k); }
  setAttribute() {} getAttribute() { return null; }
  querySelectorAll() { return []; }
  querySelector() { return null; }
  closest() { return null; }
  addEventListener() {}
  get rows() { return this.children; }
}
const REG = new Map();
globalThis.Option = function (label, value) {
  const o = new El("option"); o._text = label; o.value = value; return o;
};
globalThis.document = {
  getElementById(id) {
    if (!REG.has(id)) REG.set(id, new El("div"));
    return REG.get(id);
  },
  createElement: (tag) => new El(tag),
  querySelectorAll: () => [],
  addEventListener: () => {},
};
globalThis.performance = { now: () => 0 };
globalThis.atob = (s) => Buffer.from(s, "base64").toString("binary");
globalThis.window = globalThis;
globalThis.__rows = (id) => {
  const el = REG.get(id);
  // Um elemento que ninguem tocou ainda nao tem linhas, que e zero -- nao e
  // um erro: e o estado antes de o painel calcular.
  return el ? el.children.length : 0;
};
"""


@pytest.fixture(scope="module")
def script():
    if shutil.which("node") is None:
        pytest.skip("node nao esta instalado")
    if not PAGE.exists():
        pytest.skip("a pagina nao esta construida")
    html = PAGE.read_text(encoding="utf-8")
    match = re.search(r"<script>(.*?)</script>", html, re.S)
    assert match, "a pagina nao tem o bloco de script"
    return match.group(1)


def _run(script, tail, tmp_path):
    path = tmp_path / "page.mjs"
    path.write_text(SHIM + "\n" + script + "\n" + tail, encoding="utf-8")
    # O node escreve UTF-8; sem isto o Windows decodifica em cp1252 e um
    # travessao na pagina chega aqui como caractere de substituicao.
    result = subprocess.run(["node", str(path)], capture_output=True,
                            text=True, encoding="utf-8", timeout=600)
    assert result.returncode == 0, result.stderr[-3000:]
    return json.loads(result.stdout)


def test_init_draws_every_panel(script, tmp_path):
    got = _run(script, textwrap.dedent("""
        init();
        console.log(JSON.stringify({
          rank: __rows("rankBody"),
          run: __rows("runBody"),
          moveset: __rows("msBody"),
          breakpoints: __rows("bpBody"),
          worst: __rows("wmBody"),
          win: document.getElementById("msWin").textContent,
          risk: document.getElementById("msRisk").textContent,
        }));
    """), tmp_path)
    assert got["rank"] == 40, got
    assert got["run"] == 9, got
    assert got["moveset"] == 4, got
    # 17 tipos com pelo menos um move de dano.
    assert got["breakpoints"] == 17, got
    assert got["worst"] == 15, got
    assert re.fullmatch(r"0\.\d{4}|1\.0000", got["win"]), got["win"]
    assert re.fullmatch(r"0\.\d{4}|1\.0000", got["risk"]), got["risk"]


def test_the_wounded_slider_makes_more_types_lethal(script, tmp_path):
    got = _run(script, textwrap.dedent("""
        init();
        const conta = () => document.getElementById("bpBody").children
          .filter(r => r.className !== "quiet").length;
        const cheio = conta();
        state.bpHp = 10;
        renderBreak();
        const ferido = conta();
        console.log(JSON.stringify({ cheio, ferido }));
    """), tmp_path)
    assert got["ferido"] > got["cheio"], got


def test_the_custom_panel_waits_for_the_button(script, tmp_path):
    # Os nove checkpoints custam ~0.43 s: nada corre sozinho.
    got = _run(script, textwrap.dedent("""
        init();
        const antes = __rows("cuBody");
        const aviso = document.getElementById("cuStale").textContent;
        renderCustom();
        console.log(JSON.stringify({
          antes, aviso, depois: __rows("cuBody"),
          limpo: document.getElementById("cuStale").textContent,
        }));
    """), tmp_path)
    assert got["antes"] == 0, got
    assert got["aviso"], "tem de avisar que ha mudancas por calcular"
    assert got["depois"] == 9, got
    assert got["limpo"] == "", got


def test_the_custom_panel_draws_the_whole_run(script, tmp_path):
    got = _run(script, textwrap.dedent("""
        init();
        renderCustom();
        console.log(JSON.stringify({
          linhas: __rows("cuBody"),
          sliders: __rows("cuSliders"),
          orcamento: document.getElementById("cuBudget").textContent,
        }));
    """), tmp_path)
    assert got["linhas"] == 9, got
    assert got["sliders"] == 6, got
    assert "desalinhado" not in got["orcamento"], got["orcamento"]


def test_the_sliders_only_mark_stale(script, tmp_path):
    got = _run(script, textwrap.dedent("""
        init();
        renderCustom();
        const depois = __rows("cuBody");
        state.custom.bases[1] += 10;
        fixBudget(1);
        markStale();
        console.log(JSON.stringify({
          depois, aviso: document.getElementById("cuStale").textContent,
          linhas: __rows("cuBody"),
        }));
    """), tmp_path)
    assert got["depois"] == 9
    assert got["aviso"], got
    # A tabela antiga fica no ecra, nao se apaga: so deixa de estar actual.
    assert got["linhas"] == 9, got


def test_the_sliders_always_preserve_the_bst(script, tmp_path):
    # O invariante do modelo: em Kaizo os stats redistribuem-se, nao se
    # inventam. Qualquer slider em qualquer extremo tem de somar o BST.
    got = _run(script, textwrap.dedent("""
        init();
        const bst = () => DATA.species[state.custom.s][3];
        const soma = () => state.custom.bases.reduce((a, b) => a + b, 0);
        const falhas = [];
        for (const sp of [142, 0, 150]) {
          state.custom.s = sp;
          state.custom.bases = null;
          customBases();
          for (let i = 0; i < 6; i++) {
            for (const v of [1, 50, 200, bst() - 5]) {
              state.custom.bases[i] = v;
              fixBudget(i);
              if (soma() !== bst()) falhas.push([sp, i, v, soma(), bst()]);
              if (Math.min(...state.custom.bases) < 1) falhas.push(["floor", sp, i, v]);
            }
          }
        }
        console.log(JSON.stringify({ falhas }));
    """), tmp_path)
    assert got["falhas"] == [], got["falhas"]


def test_the_presets_land_on_the_grid_profiles(script, tmp_path):
    got = _run(script, textwrap.dedent("""
        init();
        const out = {};
        for (const name of ["hybrid", "physical", "special", "bulky", "fast"]) {
          loadPreset(name);
          out[name] = state.custom.bases.slice();
        }
        console.log(JSON.stringify(out));
    """), tmp_path)
    # Snorlax, BST 540: hibrido da 90 em tudo; fisico concentra em Atk.
    assert got["hybrid"] == [90, 90, 90, 90, 90, 90], got["hybrid"]
    assert got["physical"][1] == 135 and got["physical"][3] == 45, got["physical"]
    assert sum(got["bulky"]) == 540 and got["bulky"][0] > got["bulky"][5]


def test_the_sampling_stride_is_coprime_with_the_profile_count(script, tmp_path):
    # O pool esta ordenado por especie x perfil, com 27 perfis. Um passo que
    # divida 27 apanha sempre os mesmos perfis de cada especie: com passo 3 o
    # erro do `win` salta de 0.001 para 0.008. Com 7 ou 11 percorre a grelha.
    got = _run(script, textwrap.dedent("""
        init();
        const perfis = DATA.profiles.length;
        const vistos = new Set();
        const pool = customPool(0);
        for (let i = 0; i < pool.rows.length; i++) {
          vistos.add((i * CUSTOM_STRIDE) % perfis);
        }
        console.log(JSON.stringify({
          stride: CUSTOM_STRIDE, perfis, distintos: vistos.size,
          amostrados: pool.rows.length,
        }));
    """), tmp_path)
    assert got["perfis"] == 27
    # Coprimo: o passo percorre os 27 perfis, nao um subconjunto.
    assert got["distintos"] == 27, got
    import math
    assert math.gcd(got["stride"], got["perfis"]) == 1, got


def test_the_search_box_filters_by_name_and_by_type(script, tmp_path):
    got = _run(script, textwrap.dedent("""
        init();
        const linhas = () => __rows("rankBody");
        const nomes = () => Array.from(
          document.getElementById("rankBody").children,
          tr => tr.children[1].textContent.trim().split(" ")[0]);

        state.bst = 780;             // sem limite, para a procura mandar
        state.q = "";  renderRank(); const todos = ranked().length;
        state.q = "snorlax"; renderRank();
        const porNome = ranked().length;
        const quaisNome = [...new Set(nomes())];
        state.q = "ghost"; renderRank();
        const porTipo = ranked().length;
        const soGhost = ranked().every(r => r.sp[2].includes("GHOST"));
        state.q = "lax"; renderRank();
        const parcial = [...new Set(nomes())];
        state.q = "SNORLAX"; renderRank();
        const maiusculas = ranked().length;
        state.q = "  snorlax  "; renderRank();
        const espacos = ranked().length;
        state.q = "zzzz"; renderRank();
        const nada = ranked().length;
        const vazio = document.getElementById("rankBody").textContent;
        console.log(JSON.stringify({
          todos, porNome, quaisNome, porTipo, soGhost, parcial,
          maiusculas, espacos, nada, vazio,
        }));
    """), tmp_path)
    # Uma espécie tem 27 perfis, e sem filtros de perfil saem os 27.
    assert got["porNome"] == 27, got
    assert got["quaisNome"] == ["snorlax"], got
    assert got["porNome"] < got["todos"], got
    # Por tipo: só Ghost, e mais do que uma espécie.
    assert got["soGhost"] is True, got
    assert got["porTipo"] > 27, got
    # Insensível a maiúsculas e a espaço em volta.
    assert got["maiusculas"] == 27 and got["espacos"] == 27, got
    # Parcial chega ao mon.
    assert "snorlax" in got["parcial"], got
    # Sem resultados, a mensagem diz o que se procurou.
    assert got["nada"] == 0, got
    assert "zzzz" in got["vazio"], got


def test_the_search_composes_with_the_other_filters(script, tmp_path):
    got = _run(script, textwrap.dedent("""
        init();
        state.bst = 780;
        state.q = "snorlax";
        state.off = "physical";
        renderRank();
        const comPerfil = ranked();
        state.bst = 100;               // nenhum mon cabe
        renderRank();
        const comBst = ranked().length;
        console.log(JSON.stringify({
          n: comPerfil.length,
          soFisico: comPerfil.every(r => r.prof[0] === "physical"),
          comBst,
        }));
    """), tmp_path)
    # 27 perfis / 3 valores de ofensivo = 9.
    assert got["n"] == 9, got
    assert got["soFisico"] is True, got
    # O BST continua a cortar mesmo com procura activa.
    assert got["comBst"] == 0, got


def test_a_number_in_the_box_finds_that_position(script, tmp_path):
    # Um numero e a POSICAO no ranking, nao a dex: "100" e o centesimo melhor.
    got = _run(script, textwrap.dedent("""
        init();
        const linha = () => {
          const tr = document.getElementById("rankBody").children[0];
          return tr ? { pos: tr.children[0].textContent,
                        nome: tr.children[1].textContent.trim() } : null;
        };
        state.q = ""; renderRank();
        const todas = ranked().length;
        const primeiras = ranked().slice(0, 3).map(r => [r.pos, r.sp[1]]);

        state.q = "1";   renderRank(); const p1 = linha();
        state.q = "100"; renderRank(); const p100 = linha();
        const umaSo = ranked().length;
        state.q = String(todas); renderRank(); const ultima = linha();
        state.q = String(todas + 1); renderRank();
        const fora = ranked().length;
        const aviso = document.getElementById("rankBody").textContent;
        state.q = "0"; renderRank(); const zero = ranked().length;
        console.log(JSON.stringify({
          todas, primeiras, p1, p100, umaSo, ultima, fora, aviso, zero,
        }));
    """), tmp_path)
    # O que o utilizador ve com o cap de 550: 359 especies x 27 perfis.
    assert got["todas"] == 9693, got
    # Um numero devolve exactamente uma linha.
    assert got["umaSo"] == 1, got
    # E a linha certa: a posicao 1 e o primeiro do ranking sem procura.
    assert got["p1"]["pos"] == "1", got
    assert got["p1"]["nome"].startswith(got["primeiras"][0][1]), got
    # A posicao mostrada e a verdadeira, nao o indice da fatia.
    assert got["p100"]["pos"] == "100", got
    # A ultima posicao existe; a seguinte nao, e a mensagem diz o limite.
    assert got["ultima"]["pos"] == "9693", got
    assert got["fora"] == 0, got
    assert "9693" in got["aviso"] and "9694" in got["aviso"], got
    # Zero nao e uma posicao.
    assert got["zero"] == 0, got


def test_positions_do_not_move_when_the_text_filter_changes(script, tmp_path):
    # O invariante que obriga a ordenar antes de filtrar: se a posicao fosse
    # atribuida depois do texto, "100" queria dizer um mon diferente conforme
    # o que estivesse escrito na caixa.
    got = _run(script, textwrap.dedent("""
        init();
        state.q = "100"; renderRank();
        const porPosicao = ranked()[0];
        state.q = porPosicao.sp[1]; renderRank();
        const porNome = ranked().find(r => r.p === porPosicao.p);
        console.log(JSON.stringify({
          mesmaVariante: porNome.s === porPosicao.s,
          posicaoPorPosicao: porPosicao.pos,
          posicaoPorNome: porNome.pos,
        }));
    """), tmp_path)
    assert got["mesmaVariante"] is True, got
    # A mesma variante tem a mesma posicao nas duas procuras.
    assert got["posicaoPorPosicao"] == got["posicaoPorNome"] == 100, got
