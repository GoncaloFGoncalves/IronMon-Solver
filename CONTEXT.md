# CONTEXT.md — Mon

Contexto persistente do projeto. Estado atual, objetivo, e o que separa um do outro.

---

## 0. North Star

> Estou a jogar **Kaizo IronMON em FireRed**. Quero um **guide** que me diga, em geral, coisas
> como *"um Snorlax que rolou physical e não é frágil, com STAB, bate em média um Alakazam
> special, porque tem melhores matchups contra o pool"*. E quando apanho o mon no lab, quero
> estreitar isso até ao caso concreto: **quão bom é este mon**, em que categoria cai, e **qual o
> impacto de ter ou não ter um determinado move**.

É um **solver**, não uma tabela: uma core strategy sobre ranges largos, refinada à medida que a
informação chega. Ver §1.2. Se uma funcionalidade não contribui para isto, está fora de âmbito.

---

## 1. Contexto de jogo: Kaizo IronMON, não FireRed vanilla

Isto não é uma run normal, e a diferença condiciona todo o design:

- **Um só mon.** Usa-se um Pokémon de cada vez; se morre, a run acaba. A análise é
  genuinamente de **um atacante contra um pool**, não de equipas.
- **Tudo randomizado.** Encontros, equipas de treinadores, movesets, abilities, evoluções, TMs.
  Não se sabe o que vem a seguir — **é exatamente por isso que faz sentido comparar contra o
  pool inteiro de mons possíveis**. O modelo do projeto encaixa no problema real.
- **Base stats redistribuídos ao acaso, com o BST preservado.** Não é uma permutação dos seis
  valores da espécie — é uma distribuição nova sujeita a somar o mesmo BST. Um Snorlax
  (BST 540) pode sair `160/100/20/20/110/130`. É a razão pela qual o Snorlax pode aparecer com
  Special Attack alto. Ver §3.2.
- **Os tipos das espécies mantêm-se.** Um Snorlax é sempre NORMAL. A análise de type chart
  assenta em terreno firme.
- **Level boost de +50%** nos treinadores face ao vanilla.
- **Forced fully evolved** a partir de um certo nível (~30, a confirmar): o pool adversário
  encolhe para **só evoluções finais**.
- **Cap de BST 551 no teu mon, verificado no momento em que o apanhas.** Não podes apanhar um
  mon com BST > 551. Mas o cap **não é permanente**: com forced evolution ligado e evoluções
  randomizadas, o teu mon pode evoluir para lá de 551 e continua a ser jogável. O pool atacante
  é portanto `{BST <= 551} + {destinos de evolução desses}`.
- Como **defensores, todos os mons estão disponíveis**, sem cap. Os dois pools são diferentes
  — ver §1.2.
- **Regras de rota** que fixam a ordem dos checkpoints: Misty imediatamente após o Nugget da
  Nugget Bridge; Erika antes de entrar no Rocket Hideout; Rival no S.S. Anne antes de qualquer
  outro treinador; Rival obrigatório para sair de Lavender Town na primeira visita.

**Versão: FireRed.**

### 1.1 O que sobrevive à randomização

Por espécie, o que é invariante entre runs:

| Propriedade | Invariante? |
|---|---|
| Tipos | **sim** |
| BST | **sim** |
| Distribuição dos stats pelos 6 slots | não — sorteada por run |
| Moveset (quais os moves) | não — sorteados do pool inteiro |
| **Calendário de aprendizagem** | **sim** — vanilla, nível 1 preenchido até 4 (validado, 386/386) |
| Compatibilidade de TMs | não — 50/50 por mon, ~25 TMs |
| Linha evolutiva | não — randomizada |

**O calendário sobrevive, os moves não.** Se o Snorlax aprende um move ao nível 9 no vanilla,
aprende um move ao nível 9 na run — mas sorteado. Logo o *número* de moves que uma espécie já
aprendeu a um dado nível é invariante, e varia muito: ao checkpoint do Erika (nível 43) o Abra
tem **1** move de level-up e o Medicham tem **16**.

Isso importa porque o moveset são os **4 melhores de N sorteios**: mais sorteios, melhor
moveset. Com qualidade uniforme, a média dos percentis dos 4 melhores passa de 0.50 (N=4) para
0.85 (N=16). O mon com 16 sorteios não é um pouco melhor — joga num campeonato diferente.

**Consequência na chave:** a chave passa a `(tipos, BST, curva de aprendizagem)`, e sobe de
330 para **375** entradas (+14%). Continua abaixo das 386 espécies, logo o colapso mantém-se,
só que menor.

A consequência **não** é que uma tier-list estática seja inútil. É que **a unidade da tier-list
não é a espécie — é a espécie mais o tipo de roll**. "Snorlax-physical-não-frágil" e
"Snorlax-special" são linhas diferentes da mesma tabela, e é entre linhas dessas que a
comparação do §1.2 faz sentido.

### 1.2 Modelo: solver, não tabela

O sistema funciona por **camadas de range**, como um solver de poker. A camada base dá a *core
strategy* sobre ranges largos; cada informação nova estreita o range e refina a resposta. É
sempre **o mesmo motor de scoring**, parameterizado por uma especificação de range.

| Camada | O que se sabe | Range do adversário | Range do próprio | Resposta típica |
|---|---|---|---|---|
| **0. Core** | nada | pool inteiro | 27 perfis de roll | "Snorlax-physical com STAB bate Alakazam-special em média" |
| **1. Checkpoint** | onde estás na run | só evoluções finais, níveis fixos | 27 perfis | "e depois do Erika, muda para..." |
| **2. Roll** | os teus stats reais | idem | **1** (lido no tracker) | "o teu Snorlax concreto vale isto" |
| **3. Moveset** | os teus moves reais | idem | 1, moveset fixo | "e com estes 4 moves, isto" |
| **4. Encontro** | o que tens à frente | 1 espécie | 1 | matchup único |

A camada 0 é o produto principal — o "guide". As camadas 2-4 são o mesmo cálculo com o range
colapsado. Nada disto precisa de motores diferentes.

**A introdução de dados é opcional.** As camadas 0-1 respondem sem input nenhum: abres, procuras
um mon, lês. As camadas 2-4 desbloqueiam-se se — e só se — quiseres introduzir os dados reais da
run (stats rolados, moveset). O modo por omissão é **consulta**; introduzir uma entrada é uma
ação deliberada, nunca um passo obrigatório antes de obter resposta.

**Chave da tabela core.** Como só `(tipos, BST, curva de aprendizagem)` sobrevivem ao roll, duas
espécies que coincidam nos três são a mesma linha — são **375** (medido). O nome da espécie passa a ser um *índice* para a linha
(`Snorlax -> NORMAL, 540`), não a chave. Continuas a perguntar "e o Snorlax?" e a resposta vem
por baixo de uma tabela muito mais compacta que 386 espécies.

**Sem buckets de BST — indexa-se pelo valor exato.** O espaço *possível* de chaves é
`171 combinações de tipo x gama de BST`, o que dá milhares. Mas o espaço *ocupado* é **330**
(medido), porque cada espécie mapeia para exatamente uma chave. Agrupar BST em intervalos não
reduz nada abaixo disso e só perde resolução — logo indexa-se pelo BST exato.

**Os dois pools não são o mesmo.** O cap de 551 aplica-se só ao teu mon, e só na aquisição:

| Lado | Pool | Espécies | Chaves `(tipos, BST)` | x 27 perfis |
|---|---|---|---|---|
| Atacante (o teu mon) | `BST <= 551` (+ destinos de evolução) | 359 | **307** `(tipos, BST)` | 8 289 |
| Defensor | todos | 386 | **330** `(tipos, BST)` | 8 910 |

Com a curva de aprendizagem na chave do **atacante** (§1.1), esse lado sobe para 375 entradas.
O defensor não precisa dela — o que interessa nele é aguentar, não o moveset.

*Números reais, medidos sobre os dados do veekun (§2.1).* O colapso da chave é de ~15%: 48 chaves
são partilhadas por mais de uma espécie — por exemplo `FIGHTING / BST 455` cobre Primeape,
Hitmonlee, Hitmonchan e Hitmontop de uma vez, e `NORMAL / BST 490` cobre Kangaskhan, Tauros,
Miltank e Exploud.

São duas tabelas separadas, ambas pequenas. **A camada 0 não é a parte cara do projeto** — a
parte cara continua a ser a seleção de moveset (§4.3).

---

## 2. Estado do código

### 2.1 Os módulos

Construído com TDD, sem dependências além do numpy.

```
mon/
  stats.py      stat_at_level(base, nivel, iv, is_hp)      formula de Gen 3
  skew.py       profiles(bst) -> 27 StatProfile            modelo de 3 pares (3.2)
  typechart.py  TypeChart.effectiveness(atk, defs)         chart Gen 2-5 (corrige 5.7)
  dex.py        build_species(...) -> list[Species]        parsing puro dos CSVs
  veekun.py     load_species() -> 386 especies             I/O + cache em data/veekun/
  damage.py     probability_of_ko(dano, hp, golpes)        distribuicao dos 16 rolls (3.6)
  formula.py    damage_before_roll(...)                    formula de dano de Gen 3
  battle.py     win_probability(me, them)                  desfecho da troca (3.6)
  moves.py      build_moves(...) -> list[Move]             208 moves, filtros do GRUPOS.md
  learnset.py   learn_schedule / moves_known_at            calendario de aprendizagem
  tms.py        tms_available_at(checkpoint)               recolha de TMs pela run
  checkpoints.py CHECKPOINTS, kaizo_levels(...)            os 9 splits da run (3.3)
  status.py     paralysed / burned / poisoned / ...        efeitos de status de Gen 3
  abilities.py  utilization(ability, ctx) -> swing          aproveitamento (3.5b, 3.6b)
  conditional.py turns_per_hit / focus_punch                moves com condicao (3.6b)
  dungeons.py   mandatory_battles(section)                  orcamento sem cura (3.6b)
  sequence.py   resolve / run_section -> Outcome            estados encadeados (3.6b)
  ivs.py        BANDS, band_of(iv)                          bandas do atacante (3.4)
  vector.py     ko_table / win_block / win_probabilities    score vectorizado (3.7)
  upside.py     scenarios / value -> swing do efeito        upside real (3.5b)
  batch.py      partitions / pending / run                  camada 0 retomavel (3.7)
  firered.py    load_species_info() -> expYield, curva       disassembly de Gen 3
  exp.py        thresholds / level_at / exp_from_defeating   curvas de EXP (3.3)
  trainers.py   load_trainers / trainers_before              345 treinadores (3.3)
  levels.py     expected_levels() -> nivel por curva         simulacao de EXP (3.3)
  pool.py       DefenderPool.damage_matrix(...)              defensores em arrays
  orderstat.py  expected_best / subset_weights               melhor de N aleatorios
  variants.py   variants(especie, nivel, iv) -> 27           especie -> numeros
  score.py      score_variant(...) -> Cell                   o kernel
  breakpoints.py chains_by_type(...) -> {tipo: [Rung]}        onde cai a linha de morte
  matchups.py   worst_matchups(...) -> [Matchup]              o ranking por defensor
  gauntlet.py   gauntlet(checkpoint, trainers) -> [int]       a sala inteira antes do lider
  stall.py      resolve(Wall) -> Stall                       a parede: resolve-se a PP
  foe.py        nullify_chance(tipo) -> float                 as habilidades DELE, na tabela
  stages.py     at_stage(fighter, n) -> Fighter               stat stages: so o Atk, so o Intimidate
  run.py        python -m mon.run                            a camada 0, retomavel
  export.py     build_payload(...) -> 1.5 MB                 empacota a camada 0
  viewer.py     python -m mon.viewer                         constroi docs/index.html
viewer/
  template.html a pagina                                     ranking + lookup + ao vivo
  engine.js     port do kernel para JS                       movesets concretos, <20 ms
tests/          340 testes, todos verdes
```

Notas:

- Os três módulos são **puros**: sem I/O, sem prints, sem estado global. Nenhum depende
  das decisões ainda abertas no §5.
- `skew.profiles` devolve stats em **vírgula flutuante** (frações exatas de BST), para
  preservar a garantia de conservação do BST. **A conversão para inteiro acontece em
  `stats.stat_at_level`**, que arredonda o base stat antes de aplicar a fórmula — no jogo
  um base stat é sempre inteiro. Há teste de regressão.
- `damage.probability_of_ko` recebe o dano **antes do roll** (o valor máximo), não a média.
  O parâmetro chamava-se `average_damage` e estava a induzir em erro; agora é `base_damage`.
- **A ordem de ataque sai do perfil**: `Speed = BST/6` (híbrido), `BST/4` (fast), `BST/12`
  (bulky). Com dois mons híbridos, o de BST maior ataca primeiro, por construção. Os "mais
  buckets" do futuro são mais variantes de tempo, sem mexer no resto.
- **`moves.py` dá 208 moves utilizáveis** dos 354 de Gen 3: 195 por BP, 8 status com dano,
  2 de dano fixo, 2 de dano igual ao nível, 1 por fração de HP. A categoria física/especial
  sai do **tipo**, nunca do `damage_class` do veekun (que é Gen 4+).
- **`learnset.py` — regra do calendário, validada contra um log real do randomizer.**
  O calendário é o do **FRLG vanilla, com o nível 1 preenchido até pelo menos 4 moves**
  (o Kaizo garante 4 moves à saída do lab). Bate em **386 de 386 espécies**.
  Duas armadilhas de dados que só apareceram na validação: o Deoxys guarda o learnset
  sob uma *forma* e não sob o número base (cada jogo de Gen 3 usa uma forma diferente),
  e fundir as formas soma os calendários — tem de se escolher uma.
- **`checkpoints.py` guarda a derivação, não os valores finais.** Os níveis vanilla de FRLG
  são a fonte e os do Kaizo saem de `LEVEL_BOOST = 1.5` — se o ruleset mudar, muda um número.
  O mesmo para `FORCED_FULLY_EVOLVED_AT = 30`, que decide a partir de que checkpoint o pool
  adversário encolhe (o Erika, porque é onde o nível mínimo passa os 30).
  Os nomes dos checkpoints estão duplicados em `tms.py`; há um teste que falha se divergirem.
- **O pool real de candidatos é metade do que eu tinha estimado.** Medido sobre as 386
  espécies, combinando level-up e TMs disponíveis:

  | Checkpoint | Nível | Level-up (mediana) | TMs | Utilizáveis (50%) | **N** |
  |---|---|---|---|---|---|
  | Brock | 21 | 7 | 3 | 1.5 | **8.5** |
  | Erika | 43 | 11 | 11 | 5.5 | **16.5** |
  | Koga | 64 | 12 | 15 | 7.5 | **19.5** |
  | Elite 4 | 94 | 12 | 25 | 12.5 | **24.5** |

  Não são ~50 candidatos por mon — são **8.5 no início e 24.5 no fim**. Isso derruba o custo
  da seleção exaustiva de 2 085 h para **74 h**, e o guloso para **1.2 h**.
- **O motor cobre agora turnos perdidos e dano residual.** `Combatant` ganhou
  `action_chance` (paralisia, flinch, freeze) e `residual` (burn, poison, leech seed).
  Turnos decorridos deixaram de ser golpes acertados: a probabilidade de KO soma-se sobre
  quantos golpes o atacante chegou a dar, ponderado pela binomial. Com `action_chance = 1`
  reduz-se exatamente ao cálculo anterior.
- **O swing de cada efeito, medido em troca equilibrada** (pontos percentuais de vitória):

  | Efeito | Atacante lento | Igual | Rápido |
  |---|---|---|---|
  | paralisia | **+70.7** | +39.5 | **+8.2** |
  | burn (vs físico) | +81.2 | +50.0 | +18.8 |
  | freeze | +78.6 | +48.3 | +18.0 |
  | confusion | +63.3 | +38.7 | +14.1 |
  | poison | +56.2 | +37.5 | +18.8 |

  Confirma o §3.5b em números: **o mesmo efeito vale 9x mais a um mon lento que a um rápido**.
  A paralisia é a de maior spread (70.7 → 8.2), porque é a única cujo valor é quase todo
  ordem de ataque; o poison é a de menor (56.2 → 18.8), porque o dano por turno vale o mesmo
  a quem quer que seja. Nenhuma tabela de "paralisia vale X" apanharia isto. Há regressão.
  (Tabela recalculada depois do bug de truncagem do §5 — os valores anteriores estavam todos
  2 a 8 pp abaixo.)
- **O `moves.csv` do veekun guarda os valores ATUAIS, não os de Gen 3.** 90 dos 354 moves
  de Gen 3 diferem. Resolvido com `gen_3_value()` + `move_changelog.csv`: a mudança mais
  antiga posterior à Gen 3 guarda o valor que vigorava na Gen 3. **60 dos 208 moves
  utilizáveis estavam errados** — giga-drain 75→60 BP e 10→5 PP, leech-life 80→20,
  petal-dance 120→70, future-sight 120→80, high-jump-kick 130→85, knock-off 65→20.
  Terceira vez que a mesma armadilha aparece (depois do `damage_class` e das abilities):
  **tudo o que vem do veekun é moderno até prova em contrário.**
- **`Move` ganhou `pp` e `drain`** — os dois recursos que a dungeon põe em causa (3.6b).
- **`abilities.py` implementa a opção (c)**: só as habilidades com mecânica modelada
  produzem swing (`guts`, `truant`, `intimidate`, `rock-head`); as restantes valem **zero**
  em vez de valerem um palpite. O swing é `score(efeito sempre) − score(efeito nunca)`
  sobre o motor do `battle.py`, e o `utilization()` desconta a acessibilidade da condição
  dentro da dungeon. Medido numa troca a 0.417 de base:

  | Habilidade | Swing bruto | Aproveitamento | Porquê |
  |---|---|---|---|
  | intimidate | +0.583 | +0.583 | incondicional, se ele bater por Atk |
  | rock-head | +0.417 | +0.417 | incondicional, se eu tiver move de recuo |
  | guts | **+0.052** | **+0.013** | 1.5x de Atk menos 1/8 do HP por turno |
  | truant | −0.365 | −0.365 | metade dos turnos perdidos |

  **O Guts quase não vale nada, e é um resultado, não uma limitação do modelo.** O status
  que o liga custa 1/8 do HP por turno e não há cura dentro da dungeon: o 1.5x paga o
  próprio custo. A `GUTS_WINDOW_TURNS = 8` (não 16 — burn e poison são ambos 1/8 em Gen 3)
  e o `guts_feasibility(mons)` descontam o resto, porque o status tem de ser *oferecido*
  pelo adversário: auto-inflingir exigiria itens ou um mon selvagem, os dois fora das regras.
  E porque a mesma janela de 8 turnos que paga o 1.5x é a que mata numa fila longa — ver §3.5c.
- **16 dos 207 moves batem mais do que uma vez por turno** e estavam a ser pontuados pelo BP de
  um golpe só. Com a truncagem a acontecer golpe a golpe (§4), isto não é um detalhe de escala:

  | Move | BP nominal | Dano/turno real |
  |---|---|---|
  | bonemerang | 50 | **100** (2 golpes fixos) |
  | bone-rush, rock-blast | 25 | **75** (2-5 golpes) |
  | double-kick | 30 | **60** |
  | spike-cannon | 20 | 60 |
  | bullet-seed, icicle-spear | 10 | 30 |

  Em Gen 3 a contagem de 2-5 sorteia-se **em cada turno**, com 3/8, 3/8, 1/8, 1/8 — e por isso o
  total de golpes é uma soma aleatória, não a média vezes os turnos. Contra 120 de HP em 3 turnos,
  o `double-kick` passava de 0.000 (ingénuo) para **1.000** (real).
  O `triple-kick` é caso à parte: escala 10/20/30 e vale 60 no total, mas o veekun guarda 10, que
  é só o primeiro golpe. Entra como 20 de BP x 3 golpes.
- **`vector.py` é o caminho que faz a camada 0 correr.** Medido: 1.5x10^7 avaliações/s contra
  33 mil/s em Python puro. A tabela indexa `(dano antes do roll, turnos, hp)`, constrói-se em
  0.34 s e ocupa 18 MB, e **confere com o `damage.py`** — há teste, porque foi uma divergência
  entre dois caminhos que apanhou o bug do §4. Os moves multi-golpe entram como uma tabela
  própria por distribuição de golpes; só há 4 distribuições em todo o pool.

  O débito depende da forma do acesso, e isso decide como o batch é escrito:

  | Caminho | Débito | Camada 0 |
  |---|---|---|
  | `win_probabilities`, índices aleatórios | 7.1x10^6/s | 51 h |
  | **`win_block`, atacante fixo por bloco** | **1.5x10^7/s** | **24 h** |

  Com o atacante fixo a tabela colapsa numa fatia de 7x701 que cabe em cache. **O batch tem de
  iterar por atacante, não por célula** — é a diferença entre 51 h e 24 h, e sai de borla porque
  a partição do §3.7 já é por espécie.
- **`upside.py` mede o swing do efeito secundário**, com as chances do `move_meta` (58 dos 207
  moves têm efeito). A probabilidade usada é a de **ter disparado ao menos uma vez na troca**,
  `1-(1-p)^turnos`, e não `p`. Confirma o §3.5b, e em dois sentidos opostos:

  | Move | Efeito | Swing num mon lento | Swing num mon rápido |
  |---|---|---|---|
  | thunderbolt | paralisia 10% | **+0.175** | +0.011 |
  | thunder, body-slam | paralisia 30% | **+0.423** | +0.027 |
  | sacred-fire | burn 50% | **+0.590** | +0.062 |
  | headbutt, rock-slide | flinch 30% | **0.000** | **+0.047** |
  | extrasensory | flinch 10% | **0.000** | +0.019 |

  O status vale até **16x mais** a um mon lento. O flinch vale **exactamente zero** a um mon
  lento — quem ataca em segundo não tira turno a ninguém — e é o único upside que prefere o mon
  rápido. Era isto que a pergunta do serene grace levantava, agora com número.
- O chart de `typechart.py` foi **validado contra `veekun/pokedex`**, revertendo as
  mudanças da Gen 6. As 17 linhas batem certo.
- **O `base_experience` do veekun é moderno: 375 das 386 espécies diferem**, e os valores atuais
  rondam o dobro (Blissey 255 em Gen 3, 635 hoje). Usá-lo inflacionaria todo o EXP e com ele
  todos os níveis esperados. A fonte passou a ser a **disassembly `pret/pokefirered`**, que é o
  próprio jogo (`firered.py`). Sexta instância da armadilha, e a de maior impacto até agora.
  As curvas de crescimento, essas, estão certas no veekun — conferidas contra os totais
  canónicos ao nível 100 (1 000 000 / 800 000 / 1 250 000 / 1 059 860 / 600 000 / 1 640 000).
- **Fonte de dados: CSVs de `veekun/pokedex` via `raw.githubusercontent.com`**, e não a
  PokéAPI — a PokéAPI está bloqueada neste ambiente (403) e os CSVs são um ficheiro por
  tabela em vez de 386 chamadas. Substitui a decisão do §3.1.


## 3. Objetivo — especificação

### 3.1 Fontes de dados

| Dado | Fonte | Estado |
|---|---|---|
| Espécies, tipos, base stats, learnsets | **CSVs veekun/pokedex** | decidido (§2.1) |
| Moves (tipo, BP, efeito secundário) | **CSVs veekun/pokedex** | ver §3.5b |
| **Abilities** | **CSVs veekun/pokedex** | ver §3.5b |
| Type chart Gen 2-5 | `mon/typechart.py` | **feito e validado** |
| Níveis por checkpoint | **tabela manual** (§3.3) | estimativa feita, por calibrar |
| Regras Kaizo (boost, forced evo, BST) | ruleset IronMON | parcialmente levantado |

- **Pool: a dex de FRLG + a de Emerald**, ou seja Kanto + Hoenn = os **386 mons de Gen 3**.
- **TMs: compatibilidade 50/50 por mon**, medido no log real (49.9%). **Os HMs ficam fora
  do modelo.** Quais os TMs e onde se apanham não muda entre runs (só os moves que ensinam),
  logo o número disponível por checkpoint é invariante — tabela em `mon/tms.py`.
- **Cap de BST: 550 ou 551 é indiferente.** Nenhuma espécie de Gen 3 tem BST entre 541 e 554,
  por isso os dois valores dão exatamente o mesmo conjunto: **359 espécies, 307 chaves**.
- **Âmbito: Gen 2 para cima.** Gen 1 fica de fora (Special único quebra o modelo de skew).
- **Type chart é um dado do jogo:** Gen 2-5 (FRLG) sem FAIRY e com STEEL a resistir DARK/GHOST;
  Gen 6+ com FAIRY e sem essas resistências.

> **Lacuna 1:** a PokéAPI **não tem dados de treinadores nem de ginásios**. A tabela do §3.3 é
> mantida à mão. É a única parte do §3 sem fonte automática.

> **Lacuna 2 — armadilha de dados:** o campo `damage_class` da PokéAPI é a classificação
> **Gen 4+, por move**. Em Gen 3 o split físico/especial é **por tipo**, não por move. Usar
> `damage_class` diretamente dá a resposta errada para FRLG (ex.: classificaria um Hyper Beam
> como especial, quando em Gen 3 NORMAL é físico). O split tem de vir da lista de tipos físicos
> (`moves.PHYSICAL_TYPES`).

### 3.2 Modelo de skew — redistribuição soma-zero

Modela o **shuffle de base stats** do Kaizo. Transferência dentro de cada par, somando ao
maior metade do menor:

```
skew  = min(par) / 2
X     = max(par) + skew
resto = total - X   ( = min(par) / 2,  sempre >= 0 )

par defensivo (Def, SpD)          par ofensivo (Atk, SpA)
  físico    -> Def := X, SpD := resto     físico    -> Atk := Y, SpA := resto
  especial  -> SpD := X, Def := resto     especial  -> SpA := Y, Atk := resto
  híbrido   -> Def := SpD := total / 2    híbrido   -> Atk := SpA := total / 2
```

**Exemplo (Def 100, SpD 50):** skew = 25, X = 125, resto = 25 -> variantes **125/25**,
**25/125**, **75/75**.

**Snorlax** (Atk 110, Def 65, SpA 65, SpD 110): ambos os pares dão skew 32.5, X 142.5,
resto 32.5 -> `142.5/32.5`, `32.5/142.5`, `87.5/87.5`.

Verificado sobre Snorlax, Alakazam, Gengar, Onix e Shuckle: **o total é sempre preservado e o
residual nunca é negativo** (é `min/2` por construção). O problema de stats negativos da versão
anterior desapareceu.

#### O que a fórmula consome, e o problema que isso levanta

A fórmula precisa de um par `(Def, SpD)` para trabalhar. Nas camadas 2-4 (§1.2) isso é trivial:
lês os stats reais no tracker. Na **camada 0** não há stats reais — a distribuição foi sorteada.
**Que números se alimentam à fórmula?**

- **(a) Proxy vanilla** — usar os stats da espécie no jogo original. Snorlax: `Def 65 / SpD 110`.
- **(b) Neutro por BST** — se o roll redistribui o BST livremente pelos 6 slots, cada slot vale
  `BST/6` em esperança. Snorlax (BST 540): `Def 90 / SpD 90`.

| Base | Par defensivo | Variantes resultantes (fís. / resid. / híb.) |
|---|---|---|
| **Snorlax** (BST 540) | | |
| a. vanilla | 65 / 110 | 142.5 / 32.5 / 87.5 |
| b. BST/6 | 90 / 90 | 135.0 / 45.0 / 90.0 |
| **Alakazam** (BST 500) | | |
| a. vanilla | 45 / 95 | 117.5 / 22.5 / 70.0 |
| b. BST/6 | 83.3 / 83.3 | 125.0 / 41.7 / 83.3 |

**Decidido: (b).** O `Def 65 / SpD 110` do Snorlax **não existe na tua run** — foi substituído
por um sorteio. O que sobrevive é `BST = 540`, e daí a esperança de 90 por slot. Com (a)
estarias a sub-avaliar sistematicamente o Alakazam como defensor (bulk total 140 vs 166.7 — 19%
de diferença), quando em Kaizo um Alakazam tem exatamente a mesma probabilidade de rolar tanque
que qualquer outro mon de BST 500. (b) é também o que faz a chave `(tipos, BST)` do §1.2 fechar.

#### Forma fechada dos 3 ranges

Aplicando a fórmula a um par neutro `(BST/6, BST/6)`, tudo colapsa em frações do BST:

```
skew   = BST/12          def tank    ->  Def = BST/4  ,  SpD = BST/12
tank   = BST/4           híbrido     ->  Def = SpD    =  BST/6
resto  = BST/12          spdef tank  ->  Def = BST/12 ,  SpD = BST/4
                         (soma do par = BST/3, correto para 2 dos 6 slots)
```

| Mon | BST | def tank | híbrido | spdef tank |
|---|---|---|---|---|
| Onix | 385 | 96.2 / 32.1 | 64.2 / 64.2 | 32.1 / 96.2 |
| Alakazam | 500 | 125.0 / 41.7 | 83.3 / 83.3 | 41.7 / 125.0 |
| Snorlax | 540 | 135.0 / 45.0 | 90.0 / 90.0 | 45.0 / 135.0 |
| Dragonite | 600 | 150.0 / 50.0 | 100.0 / 100.0 | 50.0 / 150.0 |

Os 3 perfis são **ranges**, não estimativas pontuais: na camada 0 não se escolhe um, agrega-se
sobre os três. O mesmo se aplica ao par ofensivo `(Atk, SpA)`.

Consequência prática: **os ranges derivam-se só do BST**. Nenhum dado por espécie é preciso
além de `(tipos, BST)`, o que confirma a chave do §1.2. E como a redistribuição é livre, não há
um conjunto pequeno de rolls para enumerar exatamente — os 3 ranges são a aproximação.

#### Três pares, mesma fórmula

`(HP, Speed)` é tratado como **terceiro par**, com a mesma fórmula dos outros dois. O modelo
fica simétrico: nenhum stat fica de fora e o arquétipo "rápido" do §3.8 volta a funcionar na
camada 0.

| Par | Variante A | Híbrido | Variante B |
|---|---|---|---|
| `(Atk, SpA)` | Atk `BST/4`, SpA `BST/12` | ambos `BST/6` | SpA `BST/4`, Atk `BST/12` |
| `(Def, SpD)` | Def `BST/4`, SpD `BST/12` | ambos `BST/6` | SpD `BST/4`, Def `BST/12` |
| `(HP, Speed)` | HP `BST/4`, Speed `BST/12` | ambos `BST/6` | Speed `BST/4`, HP `BST/12` |

Cada par soma `BST/3` em todas as variantes, **logo os 27 perfis somam sempre exatamente o BST**.
O modelo é internamente consistente por construção.

Os três pares têm o **mesmo estatuto**: nenhum é "do atacante" ou "do defensor". Um mon é
descrito pelos três em conjunto, seja qual for o lado em que está (§3.5).

### 3.3 Níveis por checkpoint — MEDIDO

Fonte: **`kelseyyoung/FRLGIronmonMap`**, 345 treinadores com área e party. Os níveis do mapa
**já são os do Kaizo**, não os do vanilla — o Brock vem `18/18/18/18/21`, não `12/14`. Não se
aplica o `LEVEL_BOOST` por cima, seria contar o boost duas vezes.

Isso **valida a estimativa antiga** (`vanilla x 1.5`) para o adversário: Brock 18-21 e Giovanni
63-75 batem exactamente. O que faltava era o nível **do jogador**.

#### O nível do jogador — CALIBRADO contra runs reais

**O randomizer padroniza a curva de crescimento de todos os mons para FLUCTUATING.** A dimensão
das 6 curvas existia no modelo e não existe no jogo; saiu.

EXP de Gen 3, que **não escala com a diferença de níveis**: `exp = base x L / 7`, x1.5 em
treinador. O que conta é o nível de quem cai, e os adversários são randomizados, logo o exp yield
é um sorteio do pool. Daí sai a banda: **135.6** de média no pool todo, **172.5** se o treinador
traz mons já evoluídos.

Duas observações de runs reais do Gonçalo — "no Brock ronda 18-19" e "21 é o máximo com mons já
evoluídos" — saem do modelo **sem nada ajustado**:

| | Brock |
|---|---|
| yield médio do pool (135.6) | **19** |
| yield de espécies sem pré-evolução (172.5) | **21** |

Isso fixou também o conjunto de treinadores: as runs reais limpam as áreas da rota, não só os
inevitáveis. Há teste de calibração para as duas.

| Split | Adversário (o líder) | Jogador | Vantagem |
|---|---|---|---|
| Brock | 18 | 19 | **+1** |
| Misty | 27 | 36 | +9 |
| Surge | 27 | 46 | +19 |
| Erika | 36 | 58 | **+22** |
| Koga | 56 | 70 | +14 |
| Sabrina | 56 | 75 | +19 |
| Blaine | 63 | 82 | +19 |
| Giovanni | 68 | 83 | +15 |
| Elite 4 | 80 | 86 | **+6** |

**A vantagem sobe e depois fecha, e isso está confirmado em jogo.** É a forma que valida o
modelo, e diz onde a tabela tem de estar certa: chegas ao Brock em paridade, abres até +22 na
Erika e o Elite 4 volta a fechar para +6. **Os dois extremos são os pontos de perigo** — e são
precisamente o primeiro e o último checkpoint, onde a margem para um matchup mau é zero. Há teste
que falha se a forma deixar de subir-e-descer.

O nível do adversário é o do **líder**, não a mediana da rota: o que importa é a parede. O Brock
vem 18/18/18/18/21, e os bug catchers de nível 9 do caminho não baixam o que é preciso para o
vencer.

O `unavoidable()` fica no código — spinners e walkers do mapa, mais líderes e rival, 116 dos 345 —
porque é o conjunto que serve para perguntar "e se eu fugir a tudo". Dá o jogador 3 a 5 níveis
**abaixo** do adversário durante toda a run, e é por isso que não é o default: não é assim que a
run corre.

### 3.4 IVs — DECIDIDO

- **Defensor:** IV 31.
- **Atacante: três bandas**, com um valor representativo cada (`mon/ivs.py`):

  | Banda | Representativo |
  |---|---|
  | `sub-10` | 5 |
  | `sub-20` | 15 |
  | `20+` | 27 |

- EVs: 0. Nature: Serious (neutra).

A banda alta é **20+** e não 25+: com 25+ os IVs 20 a 24 não caíam em banda nenhuma, e um mon
real com IV 22 não tinha linha na tabela.

### 3.5 Matriz de variantes

Os três pares do §3.2 são simétricos — mesma fórmula, mesmo estatuto — e **os três juntos formam
o perfil de um mon**. Isto vale igualmente para o atacante e para o defensor: o perfil do teu mon
inclui o par `(HP, Speed)` e o par defensivo, não só o ofensivo.

```
perfil = (variante de Atk/SpA) x (variante de Def/SpD) x (variante de HP/Speed)
       =        3              x           3           x           3          = 27
```

O atacante precisa dos três pares porque os três entram no resultado: o ofensivo decide o dano
que dá, o defensivo e o HP decidem se sobrevive, o Speed decide se ataca primeiro.

| | Cardinalidade |
|---|---|
| perfis do atacante | 27 |
| bandas de IV do atacante | 3 |
| perfis do defensor | 27 |
| **células por par (atacante, defensor)** | **2 187** |

Multiplicado pelos 9 checkpoints do §3.3.

**Custo da camada 0** (agregado sobre o pool, ~386 chaves por lado):

```
linhas de atacante : 386 x 27 perfis x 3 IV  =  31 266
células de defensor: 386 x 27 perfis         =  10 422
avaliações totais  : 31 266 x 10 422         =  3.3 x 10^8
```

3.3x10^8 operações aritméticas triviais: **~30 s vetorizado (numpy), ~6 min em loops de Python**.
É um batch offline perfeitamente viável, mas **tem de ser vetorizado** — é a diferença entre
correr durante o pequeno-almoço e não correr de todo quando se lhe juntarem os movesets.

### 3.5b Moves e abilities

**Moves.** Importam-se todos, com dois filtros de exclusão:

- **Setup moves** (Swords Dance, Calm Mind, Dragon Dance, Agility, ...) — fora.
- **OHKO moves** (Fissure, Horn Drill, Guillotine, Sheer Cold) — fora.

Contagem real do pool de Gen 3 (moves 1-354, via veekun/pokedex):

| | Nº |
|---|---|
| Total de moves em Gen 3 | 354 |
| Status (sem dano) | 102 |
| Com dano | 252 |
| Com valor de `power` definido | **217** |

**O BP é O parâmetro de score. O efeito secundário conta como *upside*.**

O valor do upside **não é uma constante do move — depende do perfil**. É a mesma lógica dos 27
perfis: o mesmo efeito vale coisas diferentes em mons diferentes.

| Situação | Valor do upside |
|---|---|
| Thunderbolt num Snorlax special, bulky e lento | **alto** — a paralisia converte-o num bulky que passa a atacar primeiro |
| Flame Wheel num mon já rápido, a ganhar speed | **nulo** — não altera nada que já não tivesse |

Logo o upside avalia-se contra `(efeito, perfil do atacante, perfil do defensor)`, e entra
naturalmente na matriz do §3.5 em vez de ser uma tabela à parte.

**Quantificação: 3 cenários por moveset**, e aproximar a partir deles o valor esperado:

| Cenário | Efeito secundário |
|---|---|
| pior caso | **nunca** ativa |
| melhor caso | ativa **sempre** |
| esperado | ativa à **probabilidade real** do move |

Os dois extremos são as balizas, o terceiro é a estimativa. A saída é um *range*, não um número
— coerente com o modelo de solver do §1.2: um move de 30% de freeze lê-se de forma diferente de
um fiável, mesmo que o valor esperado calhe igual. Custo: **x3** sobre a avaliação de moveset.

**Abilities — entram na geração do perfil, não no fim.** Cada combinação de perfil e ability é
uma **entrada distinta** na tabela: `Snorlax / bulky physical / ability 1`, depois
`Snorlax / bulky physical / ability 2`, e assim por diante.

Não podem ser um modificador aplicado ao score no fim, porque muitas alteram o *input* do
cálculo:

| Ability | Onde entra |
|---|---|
| Truant | age em metade dos turnos — **obsoleta o mon por completo** |
| Wonder Guard | só leva dano super-efetivo — inverte a análise defensiva |
| Levitate | imunidade a GROUND — **altera o type chart daquele mon** |
| Huge Power | duplica o Atk — **altera o par ofensivo** |

**As abilities são totalmente randomizadas** — não são os 2 slots vanilla da espécie. O eixo é
portanto sobre **todas** as abilities de Gen 3.

**Banidas pelo ruleset: Huge Power, Pure Power e Wonder Guard — esta última em todos os mons
menos o Shedinja.** Restam 73 de 76 para o eixo geral, e a Huge/Pure Power desaparecem de vez.

Mas a Wonder Guard **não** desaparece: fica no Shedinja, e faz dele o único mon do jogo a quem
só os super-efetivos tocam. É um caso especial a sério e tem módulo próprio (§3.6h).

**Agrupar por equivalência é obrigatório, não opcional:**

| Hipótese | Entradas/espécie | Camada 0 (x3 cenários) |
|---|---|---|
| as 73 disponíveis, individuais | 1 971 | **145 h** |
| ~30 individuais + 1 classe residual | 837 | 26 h |
| ~15 individuais + 1 classe residual | 432 | **7 h** |

Esboço de classes (**a verificar contra a lista real**, foi montado de memória):

| Classe | Onde entra no pipeline | Exemplos |
|---|---|---|
| altera o type chart | antes do cálculo de efetividade | Levitate, Flash Fire, Water/Volt Absorb, Lightning Rod, Thick Fat |
| altera stats efetivos | antes do cálculo de dano | Intimidate, Guts, Speed Boost, Marvel Scale, Overgrow/Blaze/Torrent/Swarm |
| **altera o upside** | dentro do modelo de efeito secundário | Serene Grace (dobra a probabilidade); Immunity, Limber, Insomnia, Water Veil, Own Tempo, Vital Spirit (anulam o efeito) |
| altera turnos | multiplica o output | Truant |
| meteorologia | condicional | Drizzle, Drought, Sand Stream, Chlorophyll, Swift Swim |
| contacto / passivo | dano residual | Static, Poison Point, Flame Body, Rough Skin, Effect Spore |
| sem efeito material | não entra | Illuminate, Run Away, Honey Gather, Pickup, ... |

Duas notas que caem deste esboço:

- **Sturdy torna-se no-op.** Em Gen 3 só bloqueia OHKO moves, e esses estão excluídos do pool
  (§3.5b). Vai para a classe residual.
- **A classe "altera o upside" não é independente do modelo de efeitos secundários.** Serene Grace
  dobra a probabilidade do cenário "esperado"; as abilities de imunidade a status anulam o upside
  de moves que dependem dele. Os dois sistemas têm de ser calculados juntos, não em sequência.

### 3.5c Guts: o status que o habilita é o que o mata

O `DUNGEON_SELF_STATUS = 0.25` era um palpite, e estava errado na **unidade**
antes de estar errado no valor: era por dungeon, quando a quantidade é por
mon adversário. Derivado do pool (há teste que o re-deriva):

```
dos 193 moves de dano aprendíveis, 27 dão status que o Guts aproveita
  P(ter >=1 nos 4 slots)  = 1 - C(166,4)/C(193,4) = 0,4555
  P(acertar em 3 turnos)  = média de 1-(1-c)^3    = 0,5065
  --> STATUS_PER_MON = 0,2307
```

Mas usar `1-(1-p)^mons` como viabilidade — a hipótese de **chegar a ter**
status — inverte o sinal do modelo. Burn e poison tiram 1/8 do HP por turno e
dentro de uma dungeon não há cura: a janela são 8 turnos, ou ~2,7 mons.

```
queimado ao 1.º mon de uma fila de 6, sem OHKOs:
  depois de 1 mon  ( 3 turnos):  62,5% do HP
  depois de 2 mons ( 6 turnos):  25,0%
  depois de 3 mons ( 9 turnos):  morto
```

Se o status cai no primeiro mon, morre-se em **11 das 12 secções** — só a
S.S. Anne, com 2 mons, sobrevive. Logo a viabilidade é `P(o status cair tarde
o suficiente para se chegar ao fim)`, e isso **decresce** com a fila:

| secção | mons | P(ter status) | P(tarde o bastante) |
|---|---|---|---|
| ss-anne | 2 | 0,407 | **0,407** |
| pewter-gym | 7 | 0,839 | 0,110 |
| silph-co | 12 | 0,956 | 0,030 |
| viridian-gym | 30 | 1,000 | **0,0003** |

O status é **exógeno** — acontece com Guts ou sem ele — por isso a habilidade
nunca é um passivo; o que ela não faz é salvar quem já morreu. Daí a
viabilidade nunca ser negativa, só pequena.

Fora dos ginásios o `dungeons.py` diz quantos embates a rota obriga mas não
**quais**, logo os mons estimam-se por `embates × tamanho médio de equipa` da
área. O `DEFAULT_MONS` é 7, a sala mais curta: um mon que só se aproveita numa
fila longa não deve parecer bom por omissão.

### 3.6g O limite de 6 turnos: decidido, e já implementado

Fica em 6. Uma troca que não resolve em 6 turnos conta como **derrota**, e é
o que o `vector.trade` já fazia: o `won` só acumula massa onde eu derrubo
dentro da tabela. Não houve nada a mudar.

O 4b resolveu a preocupação de caminho. Com o dano recebido a dobrar, os
combates resolvem-se muito mais depressa — pares (move, defensor) com massa
não resolvida acima de 1%:

```
brock 0,0%   misty 0,4%   erika 1,8%   koga 0,1%   elite-4 0,0%
```

Eram 221-307 por checkpoint com o golpe neutro de 80. Ressalva: na Erika a
justificação ("6 turnos sem resolver = estou a um cabelo de morrer") é a que
menos se aplica — lá é impasse por estar 22 níveis acima, não por estar a
morrer. Mas contar como derrota **subestima**, e é 1,8% num checkpoint onde o
`win` já é 0,964. Nos dois sítios onde se perde é zero.

---

### 3.5d O eixo das abilities: construído, e os dois números que ele dá

A chave da grelha passou de `(checkpoint,)` a **`(checkpoint, ability)`** —
era para isso que era uma tupla. Cinco fatias: `none`, `guts`, `truant`,
`intimidate`, `rock-head`. As outras 69 habilidades dariam uma fatia
idêntica à `none`, logo não entram.

**O swing mede-se nos disputados** (`0,02 < win < 0,98`), não no mediano. O
atalho antigo dava zero para três das quatro, porque contra o mediano a
vitória já está saturada (§4d).

**E compõe-se pesado pela fracção de disputados**, que é o ponto fácil de
errar. A célula é a média de `P(ganhar)` sobre os 10 422; a habilidade só
mexe nos disputados, que são ~1%. Logo:

```
Δ(célula) = swing_médio_nos_disputados × (disputados / vistos)
```

Somar o swing cru seria dizer que ele se aplica aos 10 422. É a diferença
entre +0,04 e +0,002:

| | | swing cru | disputados | Δ célula |
|---|---|---|---|---|
| brock | blissey + intimidate | **+0,1966** | 12/1489 | **+0,0016** |
| brock | blissey + truant | −0,4490 | 12/1489 | −0,0036 |
| koga | gyarados + guts | 0,0000 | **0/1489** | 0,0000 |
| elite-4 | blissey + guts | +0,0001 | 14/1489 | 0,0000 |

**Por isso a célula guarda os dois.** O `win` composto responde a "quanto
muda a célula" — pouco. O `swing` responde a "quanto vale a habilidade onde
ela se aplica" — muito mais, e é esse que compara a melhor versão de um mon
com a base. Guardar ambos não custa nada: o cru já é calculado para compor.

**Custo: 1,02× por célula** — o `contested_swing` reutiliza o `damage` e o
`incoming` que o `blend` já produziu, e a chamada ao `utilization` só acontece
nos disputados, que são ~1%.

**Mas o total é 165 h, não 121.** Medido numa partição a sério: 827 s, contra
os ~810 s da partição sem habilidade depois do 4b. As 121 h vinham de
extrapolar uma célula do Brock, que é a mais barata da tabela — nível 19,
cinco moves conhecidos. A média real por célula é ~510 ms, não 387.

| | partições | horas |
|---|---|---|
| uma fatia | 180 | 41,4 |
| 4 fatias novas (com `--migrate`) | 720 | **165** |
| 5 fatias (sem migrar) | 900 | **207** |

### As 40 h já pagas contam

O caminho é `out_dir / *chave / NNN.json`, logo a fatia `none` cai em
`brock/none/000.json`. Como o estado do batch é o conjunto de ficheiros em
disco, mover os antigos faz as 180 partições já feitas contarem:

```
python -m mon.run --migrate     # brock/000.json -> brock/none/000.json
python -m mon.run --status
python -m mon.run               # só as 4 fatias novas
```

A ressalva: esses ficheiros foram calculados com o pool de 194 moves, que
incluía o Struggle (§4c), e não têm os campos `swing`/`contested`. Como fatia
`none` estão certos — sem habilidade não há swing — mas ficam ≤0,0003
desalinhados das novas. Quem quiser a tabela toda coerente não migra e
recomputa as cinco.

---

### 3.5e As habilidades do adversário

São randomizadas e uniformes sobre as 73 não banidas: **1/73 cada**. Do que
me interessa contam seis, e vão a dois sítios diferentes porque uma delas
atravessa embates e as outras não.

**Na tabela — `mon/foe.py`.** Por defensor, não atravessam nada:

| | efeito |
|---|---|
| Levitate, Volt Absorb, Water Absorb, Flash Fire | anulam um tipo |
| Thick Fat | corta FIRE e ICE a metade |

A anulação é **exacta e de graça**: com dano zero a troca perde-se sempre,
logo o cenário vale zero e o efeito na vitória daquele move é um factor,
`× (1 − 1/73)`. A Thick Fat precisa da troca resolvida duas vezes, porque
meia dose não é dose nenhuma.

Efeito medido na célula: **−0,0001 a −0,0017**, sempre negativo.

Ficam de fora de propósito: **Wonder Guard** (só Shedinja, §3.6h), **Sturdy**
(só moves de OHKO, que não estão no pool) e **Marvel Scale** (precisa de
status no próprio, que o modelo não acompanha).

**O Intimidate está nos dois.** É o único que acumula: baixa o Atk um stage
por cada mon que entra, e numa run de um mon nunca se troca, logo os stages
somam-se até ao fim daquele treinador. Em Gen 3 o stage −N multiplica por
`2/(2+N)`, portanto ao sexto o Atk está a 1/4.

*No motor de estados* (`sequence.py`) a conta é exacta: os stages viajam na
distribuição ao lado do `State` e são marginalizados no fim.

*Na tabela* entra como **escalar por checkpoint**. Uma célula é uma luta
genérica da fila — não sabe em que posição está — portanto o que cabe é a
média sobre as posições: ao lutar o k-ésimo já levei `Binomial(k, 1/73)`
stages, e medeia-se sobre `k = 1..N`.

| checkpoint | mons | multiplicador no Atk |
|---|---|---|
| brock | 7 | 0,9820 |
| erika | 24 | 0,9458 |
| elite-4 | 30 | **0,9337** |

**E só corta moves físicos** — o Intimidate baixa o Atk, não o SpA. É isso
que torna o eixo útil em vez de um factor global: distingue uma build física
de uma especial.

| | físico | especial |
|---|---|---|
| brock | −0,0001 | −0,0000 |
| elite-4 | **−0,0058** | −0,0022 |

O especial ainda perde alguma coisa porque a estatística de ordem pode
escolher um move físico de entre os que o mon conhece, mesmo com SpA alto.
A diferença entre os dois é 2,6× no Elite 4.

**A probabilidade salva-te, não a mecânica.** Com 1/73 por mon:

| fila | E[intimidates] | P(≥1) | P(≥3) | Atk esperado |
|---|---|---|---|---|
| treinador de 6 | 0,08 | 0,079 | 0,00000 | ×0,973 |
| erika (24) | 0,33 | 0,282 | 0,0042 | ×0,899 |
| elite-4 (30) | 0,41 | 0,339 | 0,0079 | **×0,876** |

Três seguidos são 2,6×10⁻⁶ — não acontece. Mas **um só numa fila de 6 são
7,9%**, e corta 33% do dano físico para o resto do embate.

### A poda, e o limiar que saiu de uma curva

O Intimidate multiplica o espaço de estados por 7 **e** impede o HP de
colapsar na grelha, porque o dano passa a diferir por ramo. Numa fila de 30
eram **56 s**, contra 0,05 s sem ele — 1122×.

A massa podada conta como não-sobrevivência, logo o resultado é um **limite
inferior**. O limiar saiu da curva medida, não de um palpite — os dados
guardam-se a 4 casas, logo a resolução é 1e-4:

```
1e-9   13,0 s   erro +1,4e-8
1e-7    6,8 s   erro −6,0e-6     <- escolhido: 1/16 da resolução
1e-6    5,0 s   erro −5,3e-5     <- já pode virar o último dígito
1e-4    1,4 s   erro −7,7e-3
```

**A poda mexe sempre, não só com Intimidate** — eu tinha escrito que sem ele
não havia ramos para podar e é falso: uma fila de 6 sem habilidade nenhuma
desce 0,994102680 → 0,994102301. Há sempre ramos finos; o que importa é a
ordem de grandeza, e essa fica três abaixo do representável.

---

### 3.6 Score — desfecho da batalha, por distribuições

**A métrica não é "quanto dano dou", é "ganho a troca".** Percentagem de dano não chega: a
paralisia e o flinch não alteram o dano de um golpe nenhum, logo seriam invisíveis, e o upside
(§3.5b) deixaria de ser calculável.

```
turnos para eu derrubar o defensor  = HP_def / dano_meu_por_turno
turnos para ele me derrubar         = HP_meu / dano_dele_por_turno
quem ataca primeiro                 = comparacao de Speed
```

Os efeitos entram sozinhos: o flinch tira-lhe um turno, a paralisia corta-lhe a Speed a 1/4 e
falha 25% dos turnos, o burn corta-lhe o Atk a metade, o freeze tira-o do combate.

#### Resolução: analítica com distribuições, não valor esperado nem Monte Carlo

O dano em Gen 3 tem **16 rolls de 85% a 100%**, e o que interessa é um limiar ("mata em 2 ou em
3"), não uma média. O valor esperado erra grosseiramente nesse limiar:

| Dano médio | Valor esperado diz | P(2HKO) real |
|---|---|---|
| 50.0% do HP | 2HKO | **0.4%** |
| 53.0% | 2HKO | 30.5% |
| 55.0% | 2HKO | 69.5% |

Monte Carlo acertaria, mas o custo escala com N e o erro com `1/sqrt(N)`: N=25 dá ±10 pp (não
distingue um matchup de 45% de um de 55%), e N=1000 põe a camada 0 em 170 dias.

**Solução adotada:** a distribuição dos 16 rolls é sempre a mesma, e `P(KO em n golpes)` depende
de um único escalar, `HP / dano_médio`. Calcula-se **uma tabela, uma vez**, e depois é um lookup
— o mesmo custo do valor esperado, com a exatidão do Monte Carlo. Os efeitos de status são
cadeias de Markov pequenas, também com solução fechada.

Implementado em `mon/damage.py` e **medido**: a referência em Python puro faz 2.4x10^5/s, a forma
vetorizada em numpy faz **8.0x10^7/s**, com zero divergências entre as duas. Confirma o débito
assumido no §3.7.

Monte Carlo fica reservado para consultas pontuais das camadas 2-4, onde um matchup isolado
suporta 10 000 simulações em meio segundo.

> **O dano trunca-se golpe a golpe, não na soma.** Cada golpe causa `floor(base * roll / 100)`.
> Isto derruba a propriedade em que esta secção se apoiava: a distribuição do dano acumulado
> **não** depende só de `hp / base_damage`, depende do `base_damage`. A tabela única pré-calculada
> passa a ser uma tabela **por `base_damage`**, em cache (`_totals`). O custo continua baixo
> porque o número de valores distintos de `base_damage` numa run é pequeno, mas a afirmação
> "uma tabela serve tudo" era falsa. Ver §5.

> **O bug de arredondamento no limiar foi resolvido**: a referência conta em aritmética inteira
> sobre os rolls, sem `ceil`. A forma vetorizada usa `ceil` mas foi verificada contra a referência
> em 9 fronteiras exatas, sem divergências. Há um teste de regressão para o caso `hp=85, dano=100`.

Fórmula de stat (Gen 3+):

```
HP     = floor((2*Base + IV + floor(EV/4)) * Nivel / 100) + Nivel + 10
outros = floor((2*Base + IV + floor(EV/4)) * Nivel / 100) + 5      # nature neutra
```

### 3.6b Terceira escalada da métrica: sobreviver à dungeon

A métrica já escalou duas vezes: **% de dano → ganhar a troca**. A regra das dungeons
força a terceira: **sobreviver à sequência**.

Dentro de uma dungeon não há cura, não há recarga de PP, e lutar com mons selvagens é
contra as regras. HP e PP deixam de ser estado de uma batalha e passam a ser **orçamentos
que atravessam várias batalhas**. Isso muda o valor dos moves de forma que o motor da
troca não consegue ver:

- **O PP é dano total, não dano por golpe.** `BP × PP` é o teto de dano que um move entrega
  antes de secar. O extrasensory (80 BP × 30 PP = 2400) é o melhor move incondicional do
  pool acima de 80 BP, e é por causa do PP, não do BP.
- **Os itens não contam** (decisão, não mecânica do jogo): são permitidos em batalha e ficam de
fora do modelo à mesma. **O dreno é a única cura.** absorb, mega-drain, giga-drain, leech-life e dream-eater curam
  50% do dano feito. Um giga-drain a recuperar 40% do HP num mon tanky pode valer mais que
  um move de 120 BP, porque o que está em causa é chegar ao fim da dungeon, não ganhar
  aquela troca. (O leaf storm não entra na comparação — **é um move de Gen 4**, não existe
  no pool de Gen 3.)
- **O custo de um status aplicado a mim é permanente.** Fora da dungeon um burn passa; dentro,
  consome 1/8 do HP por turno de um orçamento que não se repõe. É o que mata o Guts.

- **A condição de um move é turnos, e não se desconta do BP** (`conditional.py`). Um BP por
  turno seria errado: no turno morto **o adversário ataca de graça**, e às vezes o dobro do BP
  corta um golpe ao número de golpes necessários e o turno morto sai grátis. Qual dos dois
  acontece depende do HP do alvo. Medido, com 150 de dano contra o mesmo adversário:

  | | Sobrevivência | HP médio no fim |
  |---|---|---|
  | bate todos os turnos | 1.000 | **98.9** |
  | um turno morto por golpe | 1.000 | **57.6** |

  Mesmo dano, mesma troca ganha, **41 HP a menos**. É isto que um BP/turno apagava. E no mesmo
  motor, 150 BP a cada dois turnos **bate** um move incondicional de 75: o dobro do BP corta um
  golpe. Não há métrica escalar que apanhe as duas coisas — só o turno a turno.
- O `focus-punch` tem prioridade −3 e quebra com qualquer dano, logo **só sai nos turnos em que
  o adversário não age**: `action_chance = 1 − them.action_chance`. Zero contra um adversário
  saudável; 0.214 contra um paralisado, onde um extrasensory dá 0.965.

#### O orçamento: só o caminho obrigatório

As secções grandes sem cura são a S.S. Anne, o Rocket Hideout, a Pokémon Tower, o Silph Co e
os ginásios. Conta-se **só os treinadores necessários para progredir** — todos os outros são
opcionais, e o trade-off de os evitar é chegar mais fraco. Logo **a tabela de níveis do §3.3 é
o teto, não o piso**: uma run que evita tudo chega a cada checkpoint abaixo dela.

| Secção | Obrigatórias | Caminho |
|---|---|---|
| S.S. Anne | 1 | o rival na passarela |
| Rocket Hideout | 3 | o grunt da Lift Key, 1 nos spinners, o Giovanni |
| Pokémon Tower | 4 | o rival no 2F e os 3 grunts do 7F |
| Silph Co | 4 | o rival e o Giovanni no 11F, mais 2 forçados pelos warps |
| ginásios | 1 | só o líder (exceto Saffron 3 e Viridian 2, pelos warps/spinners) |

Os números estão em `dungeons.py` e são **estimativa de FRLG por verificar em jogo**.

#### O motor: distribuição de estados, não valor esperado

`sequence.py`. Uma troca deixa de devolver um número e passa a devolver **a distribuição dos
estados em que o mon ficou**. O estado é o que atravessa os embates:

```
State(hp, pp, owed)      hp e pp nao se repoem; owed = turnos que devo antes de voltar a atacar
```

O `owed` é o que liga tudo: um mon que mata com um move de dois turnos entra no embate seguinte
a dever um turno, exatamente como o Truant. Um que mate com double-edge entra com o recuo já
descontado. O trainer de 6 mons é a mesma função aplicada seis vezes, com a distribuição de
saída de um embate a ser a de entrada do seguinte.

**Valor esperado não serve**: 50% de chegar inteiro e 50% de chegar morto não é "metade do HP".

O que impede a explosão combinatória é o **agrupamento**: no fim de cada troca o HP é
arredondado a uma grelha de `BUCKETS = 20` níveis, e dois caminhos que acabam quase no mesmo HP
colapsam num estado só. **Dentro da batalha a conta é exacta** — arredondar golpe a golpe
acumulava erro e falseava o resultado (§4). Medido, uma secção contra um adversário que
sobrevive a vários golpes:

| Mons | Estados | Tempo | Sobrevivência | HP médio |
|---|---|---|---|---|
| 1 | 4 | 77 ms | 1.000 | 329 |
| 2 | 9 | 0.3 s | 1.000 | 258 |
| 3 | 16 | 0.7 s | 1.000 | 187 |
| 4 | 25 | 1.3 s | 0.999 | 115 |
| 6 | 6 | 0.9 s | **0.200** | 28 |

**O número de estados fica na ordem das dezenas** e no fim desce, porque os ramos maus morrem e
saem da distribuição. É isto que torna uma batalha de 6 mons tratável. O tempo é dominado por
reavaliar a troca para cada estado de entrada; o `_rolls` em cache cortou-o para um terço
(medido), e é aqui que se mexe se a carga do §3.7 precisar.

Uma secção contra adversários do mesmo calibre e sem cura colapsa depressa: 3 mons ainda passam,
ao 5º a sobrevivência é 11%. **O modelo diz que a resposta não é o moveset, é o nível** — e é
exactamente o trade-off de evitar os treinadores opcionais.

### 3.6c O moveset não se escolhe: calha

A selecção gulosa respondia a "qual o melhor moveset que este mon poderia ter". O jogo nunca faz
essa pergunta: os moves são **aleatórios**, e o mon conhece N (9 no Brock, 23 no Elite 4, do
calendário mais os TMs a 50%). Pontuar o melhor de 194 era pontuar um moveset que nunca lhe sai.

O modelo é o **melhor de N aleatórios, por estatística de ordem** (`orderstat.py`): se os N são
um subconjunto uniforme dos M do pool, a probabilidade de o k-ésimo pior ser o melhor dos N é
`C(k, N-1) / C(M, N)`. O valor esperado do melhor é uma soma pesada dos scores **ordenados**, com
pesos que só dependem de (M, N). Sem amostragem e sem ruído.

O subconjunto é o mesmo para todos os defensores, mas isso **não altera o valor esperado do
agregado**: a média sobre defensores é linear, logo trocar a ordem das duas é exacto. Muda a
variância entre runs, não a média — e a variância é outra pergunta.

Sai mais barato e responde melhor: **21 h** contra as 232 h do guloso sobre o pool inteiro.
O HP restante viaja com o move escolhido pelo win, não com o seu próprio máximo — escolhe-se o
move pelo que ganha, não pelo que poupa.

---

### 3.6d O que me mata: a tabela de breakpoints

A célula diz "ganho 96% das vezes". Não diz **o que me mata**, que é a pergunta que se faz a
olhar para um adversário: *o thunderbolt mata este Gyarados, mas o spark também?*

Por tipo, ordenam-se os moves desse tipo por dano e desce-se a escada até ao degrau onde a morte
deixa de ser certa. Acima do degrau é proibido levar; o primeiro que falha é a margem.

**A resposta depende do STAB, não do percentil.** Gyarados WATER/FLYING, lv70, `spd=86`, 161 de
HP, contra um atacante mediano:

| | dano | mata? |
|---|---|---|
| thunderbolt (95) | 208 | sim |
| thunder-punch (75) | 164 | **roll, 12,5%** |
| spark (65) | 144 | não |

Vindo de um mon ELECTRIC (STAB) o spark faz 216 e mata sempre. Como os moves são sorteados do
pool inteiro, um move ELECTRIC cai quase sempre num mon que não é ELECTRIC — por isso o **típico
é sem STAB** (percentil 50) e o STAB pertence ao **pior caso** (percentil 90).

No Koga, este Gyarados só tem **um tipo letal**: com `def=212` nem ROCK a 2x passa. É informação
que a média de 0,96 não contém.

**Escala:** `(espécie, perfil, split)` são 93 798 combinações, mas a cadeia só depende de
`(tipos, hp, def, spd, nível adversário)` — **26 054 chaves**, 72% de colapso, 2,7 MB.

### 3.6e Os piores matchups

O vector por defensor já existe dentro do `score.py` e só se perde no `.mean()`. Recuperá-lo
custa 4 ms com um moveset concreto.

Gyarados `physical/def_tank/fast` com waterfall/earthquake/return dá 0,96 de média e **0,000**
contra uma classe inteira de adversários — todos `special/*/bulky`, porque o perfil tem `def=212`
e `spd=86`. A média não distingue um mon sólido de um mon com um buraco.

Com moveset **sorteado** (19 moves) o pior matchup ainda ganha 5%: há quase sempre um move que
serve. Com 3 moves fixos vai a zero exacto — não é azar, é o moveset não ter resposta nenhuma.

---

### 3.6f Um ginasio e uma fila, nao um embate

O `dungeons.py` contava **batalhas obrigatorias**: Pewter = 1. Isso subestima
duas vezes -- o lider tem 5 ou 6 mons, e antes dele esta a sala. Sem cura nem
recarga de PP, o que conta e o numero de **mons seguidos**.

| checkpoint | treinadores | mons na fila | so o lider | factor |
|---|---|---|---|---|
| brock | 2 | 7 | 5 | 1,4x |
| misty | 3 | 8 | 5 | 1,6x |
| surge | 4 | 11 | 6 | 1,8x |
| erika | 8 | **24** | 6 | 4,0x |
| koga | 7 | 20 | 6 | 3,3x |
| sabrina | 8 | 21 | 6 | 3,5x |
| blaine | 8 | 22 | 6 | 3,7x |
| giovanni | 9 | **30** | 6 | 5,0x |

**Conta-se a sala toda, por regra do desafio** — dentro de um ginásio luta-se
com todos. Não se infere do mapa, e a distinção importa: o sinal que o mapa dá
é o movimento, e em Kanto só um treinador de ginásio é spinner (o Juggler
Kayden, no Koga). Por esse critério quase todos ficariam de fora, e era o que
o `dungeons.py` dizia — Pewter = 1 embate, quando são 2 e 7 mons.

São **49 treinadores e 143 mons** obrigatórios só dentro dos ginásios. O
`unavoidable()` passou a incluí-los, o que levanta o piso do cenário mínimo:

| | brock | erika | koga | elite-4 |
|---|---|---|---|---|
| mínimo antigo | 11 | 40 | 51 | 66 |
| mínimo agora | 14 | 44 | 55 | 71 |
| rota toda (o default, calibrado) | 19 | 58 | 70 | 86 |

O default não muda — já contava todos os treinadores das áreas da rota, e é
esse que está calibrado contra as runs reais (19 no Brock).

**Se a fila mata depende de se faz OHKO, nao do comprimento.** Na Erika, ao
nivel 58, contra os 24 mons:

| mon | perfil | spe | só a líder | fila |
|---|---|---|---|---|
| gyarados BST 540 | physical/def_tank/fast | 177 | 1,0000 | 1,0000 |
| wigglytuff BST 435 | physical/def_tank/**bulky** | 62 | 0,9915 | **0,4751** |
| dugtrio BST 425 | physical/def_tank/bulky | 61 | 0,0000 | 0,0000 |

Quem ultrapassa em Speed e mata de um nao leva dano nenhum e a fila nao custa
nada. Quem nao mata de um leva um golpe por mon, e e ai que 24 mons separam
0,99 de 0,48. O comprimento da fila so importa a quem ja estava a levar dano.

*Medido com o adversario mediano a cada nivel, nao com as equipas reais: e a
estrutura, nao o numero final. O numero final precisa do 4b corrigido.*

---

### 3.6h A parede: o Shedinja, e o Struggle que o resolve

É o único caso em que o número de turnos não tem limite natural — nenhum dos
dois derruba o outro — e por isso não cabe no `vector.py`, que corta aos 6.

**Dois factos de Gen 3 que invertem a intuição.** O Struggle é *typeless*
desde Gen 2: não é NORMAL, é neutro contra tudo, e **a Wonder Guard não o
bloqueia**. O recuo é 1/4 do **dano causado**, não do HP máximo (isso é Gen 4
em diante).

Logo ficar sem PP **não é perder**: o meu Struggle atinge o Shedinja e 1 de
HP morre com qualquer coisa. Quem fica sem PP primeiro resolve o embate, nos
dois sentidos — se for o dele, ele dá Struggle, leva 1/4 de recuo e morre.

**A escala do problema.** Contra BUG/GHOST com Wonder Guard, 155 dos 193
moves de dano não servem:

| moves conhecidos | P(nenhum super-efetivo) |
|---|---|
| 4 | **0,413** |
| 10 (Misty) | 0,105 |
| 19 (Koga) | 0,012 |
| 24 (Elite 4) | 0,004 |

**Mas o stall não funciona.** A conta não é a corrida de PP — é que se morre
antes dela acabar. Gyarados `physical/def_tank/fast`, a passar turnos sem
gastar PP:

| checkpoint | levo/turno | turnos que aguento | PP dele para eu ganhar |
|---|---|---|---|
| brock | 9 | 6 | 5 |
| surge | 8 | 15 | 14 |
| koga | 17 | 10 | 9 |
| elite-4 | 27 | 7 | 6 |

Os PP do pool são 1, 5, 10, 15, 20, 25, 30, 35, 40. **Um único move de dano
com 15 PP já ganha em oito dos nove checkpoints** (no Surge dá 0,21). Com os
60 PP de quatro moves a sobrevivência é 0,0000 em todos.

Portanto o desfecho real é binário e decide-se antes do embate:

- o Shedinja **não me pode tocar** (sem moves de dano, ou os que tem não me
  afectam) → stall e ganho, custe o que custar em turnos;
- o Shedinja **toca-me** → morro, a não ser que o PP de dano dele seja de um
  só move curto.

**Dungeon ou não.** Fora de uma dungeon cura-se e recarrega-se, logo a parede
é só "sobrevivo ou não". Dentro, saio com **zero PP** e o resto da secção
faz-se a Struggle — nas filas de 20 a 30 mons (§3.9c) isso é o fim. É aí que
a run acaba, não no embate: o Shedinja não te mata, esvazia-te.

*O modelo assume que passo turnos sem gastar PP, que é atirar bolas. É o
único ponto em que depende de um item, e os itens estão fora do modelo por
decisão (§4b) — anotado como inconsistência conhecida.*

---

### 3.7 As duas cargas de trabalho

**Camada 0 (batch, uma vez por ruleset)** — 24 867 linhas de atacante x 8 910 células de defensor
x 200 movesets (guloso) x 3 cenários de upside x 9 checkpoints = **1.3x10^12 avaliações**.

| Débito do numpy | Tempo |
|---|---|
| **10^7/s — MEDIDO** | **37 h** |
| 10^8/s (era o palpite otimista) | 3.7 h |

**Medido com protótipo, não estimado**: 1.0x10^7 avaliações/s, estável de 10^5 a 10^7 chamadas.
O palpite de 10^8 estava uma ordem de grandeza acima. A camada 0 é **37 h**, não 3.7 h.

Em Python puro o mesmo caminho dá 33 mil/s — 300x menos. **A vectorização não é otimização, é
a condição de isto correr**: sem ela a camada 0 leva 450 dias. A tabela de KO indexada por
`(base_damage, golpes, hp)` constrói-se em 0.1 s e ocupa 8 MB, e confere com o `damage.py` —
a "tabela por `base_damage`" do §5 não custa nada, ao contrário do que eu temia.

**Consulta (interativa)** — o custo depende do que já sabes do mon:

| O que sabes | Avaliações | Tempo |
|---|---|---|
| nada (pré-run: "se me sair um Snorlax...") | — | **0 s: é lookup na tabela core** |
| stats lidos no tracker | 4.8x10^7 | 0.5 s |
| stats + moveset | 2.4x10^5 | instantâneo |

A pergunta pré-run **não se calcula** — já está na tabela. É essa a razão de ser da camada 0: o
caso caro corre offline uma vez, e tudo o que é interativo colapsa para um lookup ou meio segundo.

#### A chave da partição é `(checkpoint,)`

9 checkpoints x 20 blocos de espécies = **180 partições**, ~9 min cada: **27 h**. A curva de
crescimento não entra, porque o randomizer a padroniza.

A chave do `Partition` é uma **tupla** e não um campo só. A curva entrou como segunda dimensão e
saiu na mensagem seguinte sem invalidar nada: é para isso que a chave é o caminho no disco.

A tabela continua a discriminar mesmo onde os números são todos baixos. No Brock, com o jogador
a nível 9 contra um pool a 18, o `win` vai de 0.013 a 0.120 — 10x entre o melhor e o pior perfil,
e a ordenação é a esperada: `def_tank` + `bulky` + IV alto no topo, `fast` + `spdef_tank` + IV
baixo no fundo. A nível 9 contra 18 a Speed não vale nada porque não se sobrevive ao primeiro
golpe; é o tipo de conclusão que a tabela existe para dar.

#### Requisito: a camada 0 corre aos pedaços

As 37 h não se correm de uma vez. **O batch tem de ser retomável**: 5 h hoje, nenhuma amanhã,
20 no dia seguinte. Isso não é uma opção de conveniência, é uma restrição de desenho:

- o espaço tem de estar **particionado** por uma chave estável e enumerável — o checkpoint é a
  partição natural (9 fatias), e dentro dele a espécie do atacante;
- cada partição **escreve o seu resultado ao acabar**, e um arranque novo salta as que já existem;
- nada de estado global entre partições — o que já está feito não pode mudar de valor por se
  retomar mais tarde, ou a tabela fica inconsistente consigo mesma.

Em compensação sai de graça o paralelismo por partição e a possibilidade de recalcular só um
checkpoint quando a tabela de níveis do §3.3 for calibrada em jogo.

### 3.8b O `win` satura no meio da run; o `hp_left` é que ordena

Medido numa partição real de cada ponta:

| Checkpoint | Jogador vs adversário | `win` (min–max, mediana) | `hp_left` (min–max) |
|---|---|---|---|
| Brock | 19 vs 18 | 0.782 – 0.991 (0.923) | 0.421 – 0.610 |
| Erika | 58 vs 36 | **1.000 – 1.000 (1.000)** | 0.752 – 0.903 |
| Elite 4 | 86 vs 80 | 0.929 – 1.000 (0.986) | 0.464 – 0.712 |

Com +22 níveis de vantagem **não se perde**, e o `win` deixa de distinguir: na Erika as 162
linhas dão todas 1.000. Não é um defeito do cálculo, é o modelo a dizer a verdade — a pergunta
deixa de ser "ganho?" e passa a ser "a que custo?". É o `hp_left` que carrega o sinal, e isso
justifica a posteriori ter pago as 3 h por ele.

Consequência para os tiers: **o critério tem de mudar com o checkpoint.** No Brock e no Elite 4
ordena-se por `win`; nos sete do meio, por `hp_left`. Uma tier-list única sobre o `win` dava
sete checkpoints em que todos os mons são S.

### 3.8 Arquétipos e tiers

Definidos por **percentis sobre o pool do jogo**, não por valores absolutos:

| Banda | Tier |
|---|---|
| >= ~90º percentil | S |
| >= ~65º percentil | A |
| abaixo | resto |

Tiers são **case-specific**: o percentil é calculado dentro do arquétipo, por isso há vários
caminhos para S (um glass cannon que OHKO 90% do pool e um bulky que faz 80-90% a 100% do pool
são ambos S, por critérios diferentes).

Arquétipos:

- **Rápido:** Speed no ~90º percentil do pool, o que cai perto de **base 100**.
  (A formulação anterior — "> 100 ao nível 100" — equivalia a base > 32, porque o stat ao nível
  100 com IV 31/EV 0/neutra é `2 x Base + 36`. Apanhava quase tudo. Substituída pelo percentil.)
  Funciona na camada 0 porque `(HP, Speed)` é um par com skew próprio (§3.2): o perfil
  Speed-heavy dá `Speed = BST/4`, distinguível do híbrido `BST/6` e do HP-heavy `BST/12`.
- **Glass cannon:** leva OHKO de um move neutro (não super-efetivo) de 80-90 BP.
  Falta definir o **atacante de referência** (nível e Atk/SpA) — sem isso o teste não é calculável.
- **Muito durável**, **dano alto mas lento**: por definir, mesma lógica de percentis.

### 3.9 Impacto de um move

```
impacto(M) = score(melhor moveset que inclui M) - score(melhor moveset sem M)
```

Reformulação, sobre movesets reais, do que `addition.py` e `substitution.py` fazem hoje sobre
tipos abstratos. Os dois módulos sobrevivem conceptualmente, não em código.

### 3.9b Painel de mon específico: distribuir o BST à mão

A tabela só tem os 27 perfis da grelha. O randomizer dá uma distribuição
qualquer que preserva o BST, logo um mon real cai quase sempre entre perfis.
O painel resolve isso com seis sliders que redistribuem o BST — o invariante
do modelo — e os 27 perfis ficam como presets.

Calcula os nove checkpoints ao vivo: `statsFromBases` em vez de
`variantStats`, e daí para baixo é o mesmo motor.

**Três coisas que isto expôs.**

**1. O swing das abilities contra o defensor mediano é sempre zero.** O kernel
mede-o assim (`score._with_ability`) porque 10 422 chamadas escalares por
célula custavam mais que a célula. Mas contra o mediano o `win_probability`
já é 1,0000 nos nove checkpoints, e contra certeza absoluta nenhuma
habilidade pode mexer. Numa consulta não há essa restrição, e medindo nos
**disputados** (0,02 < win < 0,98):

| checkpoint | disputados (de 1 489) | swing do Guts |
|---|---|---|
| brock | 70 | **+0,370** |
| koga | 2 | +0,082 |
| giovanni | 5 | +0,243 |
| elite-4 | 27 | +0,406 |
| os outros 5 | 0 | — |

*Estes números usavam o mesmo relógio de 7 mons em todos os checkpoints, e é
errado — ver §3.9c.* A habilidade só pesa onde há combates disputados, e é
zero nos cinco checkpoints do meio. Fica numa coluna sua e não somada à vitória: a camada 0 não tem
abilities, e somar tornava os dois números incomparáveis.

**2. Dois bugs no port JS que os testes diferenciais não tinham apanhado**,
ambos no caminho das habilidades, que é o único que produz valores
fraccionários:

- o `koChance` indexava o array da cauda com HP fraccionário (o residual do
  Guts é `hp/8`), e `tail[42.5]` é `undefined` → NaN. O fixture tinha
  `hp=120`, e 120/8 = 15 é inteiro, por isso passou.
- o Python faz `_totals(int(base_damage), …)`, truncando o dano base; o JS
  usava `19 × 1,5 = 28,5` tal e qual. Dava 7 pp de diferença.

**3. O passo de amostragem tem de ser coprimo com 27.** O painel amostra 1 em
7 dos 10 422 defensores (erro ~0,001 no `win`, ~0,002 no `hp`, e 2,7 s → 0,43 s).
Com passo 3 o erro do `win` salta para 0,008: o pool está ordenado por
espécie × perfil, 27/3 = 9, e apanham-se sempre os mesmos nove perfis de cada
espécie. Há teste.

O perfil de dano recebido está em cache por `(checkpoint, tipos, Def, SpD)` —
não depende do HP, do Atk, do SpA nem da Speed. Não chega para o arrastar,
porque preservar o BST faz o slider do Atk tirar pontos ao Def; daí o
debounce de 120 ms.

---

### 3.9c O relógio do status é por checkpoint, não um número só

O painel usava `CUSTOM_MONS = 7` — a sala do Brock — para os nove
checkpoints. Com isso o Guts aparecia a valer **+0,406 no Elite 4**, que é
onde ele vale menos: cinco treinadores de seguida, 30 mons, e mesmo com OHKO
em tudo são 30 turnos de burn, quase quatro vezes o HP máximo.

Agora cada checkpoint leva a sua fila, e a diferença é de duas ordens de
grandeza:

| checkpoint | mons | P(Guts aproveitável) |
|---|---|---|
| brock | 7 | **0,1103** |
| misty | 8 | 0,0849 |
| surge | 11 | 0,0388 |
| erika | 24 | 0,0013 |
| giovanni | 30 | 0,0003 |
| elite-4 | 30 | **0,0003** |

A coluna da ability no painel passou de +0,406 para **+0,0001** no Elite 4.

**O Elite 4 é uma dungeon como as outras**, e a mais longa — mas é a única
cuja contagem não sai dos dados: o FRLGIronmonMap tem a Victory Road (45 mons,
com o Pokémon Center do Plateau a seguir) e não tem os cinco do Elite 4. O
número é **dado**, 5 treinadores × 6 mons, e está marcado como tal; é o
primeiro item a verificar em jogo (§5).

### 3.9d Nada corre sozinho

Os nove checkpoints custam ~0,45 s. Mexer os sliders, trocar de espécie, de
IV ou de ability marca o painel como desactualizado e espera pelo botão
**Calcular**. A tabela antiga fica no ecrã em vez de se apagar: continua a
ser a resposta a uma pergunta válida, só não à que está nos controlos.

```
primeira render     511 ms
repetida             28 ms   (cache)
com ability          42 ms
mexer um slider     448 ms
```

---

### Diagrama alvo

```
   PokéAPI  -----------> +----------------------------------+
   (espécies, tipos,     | mons (id, nome, tipos, base stats)|
    stats, learnsets)    | learnsets (mon x jogo x move)     |  camada de dados
                         | moves (tipo, BP, categoria, acc)  |
   tabelas manuais ----->| games (dex, chart, regra de split)|
   (chart Gen2-5,        | kaizo (checkpoints, boost,        |
    níveis, regras)      |        forced-evo, bans BST)      |
                         +----------------------------------+
                                        |
                                        v
                         +----------------------------------+
                         | domínio (puro, sem I/O):          |
                         |  stats @ nível (banda IV, EV0)    |
                         |  skew soma-zero (roll Kaizo)      |
                         |  dano em % de HP (chart + STAB)   |
                         |  seleção gulosa de moveset        |
                         +----------------------------------+
                                        |
                         +--------------+---------------+
                         v                              v
               +--------------------+        +----------------------+
               | arquétipo           |        | 27 células           |
               | (percentis do pool) |        | x 13 checkpoints     |
               +--------------------+        +----------------------+
                         +--------------+---------------+
                                        v
                         +----------------------------------+
                         | tier (P90 / P65) + impacto/move   |
                         +----------------------------------+
                                        |
                         +--------------+---------------+
                         v                              v
                lookup interativo               tier-list batch
                (1 mon, rápido)                 (pool todo, offline)
                         +--------------+---------------+
                                        v
                                   CLI  /  GUI
```

---

## 4. Bugs que apareceram e foram corrigidos


**`damage.probability_of_ko` somava os rolls antes de aplicar o dano.** Em Gen 3 cada golpe causa
`floor(base * roll / 100)` e trunca **sozinho**; o código somava os 16 rolls, aplicava
`base/100` uma vez e não truncava nada. Em 3 golpes de base 36 contra 100 de HP dava 0.500
onde o valor real é 0.367 — **13 pp** — e o erro propagava-se a tudo o que corre por cima:
`win_probability`, o swing das habilidades e a tabela de swing dos status (todos os valores
estavam 2 a 8 pp abaixo).

Só apareceu porque passou a haver **dois** motores: o `sequence.py`, que anda turno a turno,
discordava do `battle.py` em 9 pp no mesmo matchup. Uma terceira implementação independente
(convolução dos danos truncados) deu exactamente o valor do `sequence.py`. Nenhum teste
unitário o apanhava — os valores esperados tinham sido tirados do próprio código.

Consequência de desenho, não só de aritmética: a distribuição do dano acumulado **deixa de
depender só de `hp / base_damage`** e passa a depender do `base_damage`, o que mata a tabela
única pré-calculada do §3.6. Fica uma tabela por `base_damage`, em cache.

**O agrupamento de HP não pode acontecer dentro de uma batalha.** A grelha de 20 níveis era
aplicada golpe a golpe e o arredondamento acumulava: numa secção de 6 mons a sobrevivência
dava 0.0006 em vez de 0.1996. O agrupamento passou a ser aplicado **só no fim de cada troca**,
que é onde serve de facto para comprimir o estado. Dentro da batalha a conta é exacta.

---

## 4b. O dano que levo: corrigido

**Era:** o defensor batia com um golpe neutro de 80, cego aos tipos. O
`pool.incoming_damage` tratava a ignorância sobre os moves dele como
*ausência de tipo* — e randomizado quer dizer com uma **distribuição
conhecida** sobre os tipos, não sem tipo. Gyarados (WATER/FLYING, 4x a
ELECTRIC) e Snorlax (NORMAL), mesmo BST e mesmo perfil, levavam exactamente o
mesmo dano em todos os checkpoints.

**É:** o [mon/incoming.py](mon/incoming.py), com o ruleset como o defines:

- o adversário tem **4 moves sorteados** dos mesmos 194;
- entre os que matam de um escolhe **à sorte**; o efeito secundário não entra
  na escolha;
- **o excesso é desperdiçado** — daqui o `lethal_cap(hp)`, o menor dano base
  que mata nos 16 rolls;
- itens em batalha: fora, por decisão.

Do corte sai a forma do cálculo: depois de cortar só há **dois cenários
distinguíveis**, e a troca resolve-se duas vezes.

```
p      = 1 - C(194-k, 4)/C(194, 4)   -- ele tirou um que me mata: levo o cap
1 - p                                -- não tirou: levo o melhor de 4 do resto
```

Um escalar único não serve: com 13% de hipótese de morrer de um golpe e 87%
de levar 40, a média dá 56, que o motor leria como "três golpes para me
matar" — e nunca são três.

**Efeito medido** (`physical/def_tank/fast`, banda 20+):

| | brock | koga | elite-4 |
|---|---|---|---|
| gyarados win | 0,879 → **0,793** | 0,997 → 0,974 | 0,972 → **0,936** |
| snorlax win | 0,941 → 0,895 | 0,998 → 0,996 | 0,978 → 0,959 |

O mon 4x fraco é sempre mais penalizado, que é o que o modelo antigo não
podia exprimir.

### O `hp_left` passou a enganar sozinho — daí o terceiro número

`hp_left` é condicional a ganhar. Com os golpes grandes a saírem para o
cenário letal, as vitórias que restam ao mon frágil são as folgadas, e o
número **sobe**:

```
koga  gyarados  hp_left 0,705 -> 0,792   (subiu)
koga  snorlax   hp_left 0,699 -> 0,639   (desceu)
```

A célula ganhou por isso um terceiro valor, `risk` — a quota de sorteios em
que ele tem um move que me mata de um. Sem ele a página, que ordena por
`hp_left` em 7 dos 9 checkpoints, diria que o mon frágil está melhor.

### Corrido

180/180 partições, 39 MB, zero células em falta. O `risk` médio faz pico nos
dois sítios com menos lead — 0,107 no Brock e 0,113 no Elite 4, contra 0,010
no Surge — e a saturação do `win` partiu-se: o Surge era 1,000 e é 0,973.

A página mostra os três números, mais dois painéis novos: **o que me mata**
(breakpoints por tipo, com cursor de HP ferido) e **piores matchups**. O port
JS dos dois está verificado contra o Python a 1e-9, e há um teste que corre a
página construída num DOM mínimo em node e conta as linhas de cada painel —
um erro em runtime rebentava o script todo e deixava a página em branco.

**Custo do painel ao vivo:** o `incomingProfile` são 194x10 422 e não depende
do meu moveset. Chamado por cada uma das seis chamadas do painel punha-o a
1 889 ms; içado e em cache por mon, trocar um slot custa 74 ms.

### Custo

1,93x a célula (254 → 490 ms), **~40 h**. Duas optimizações pelo caminho: o
STAB do defensor passou a ser uma matriz do `DefenderPool` (era uma lista
Python de 10 422 por move, 2 M iterações por célula) e o `share`/`safe`
agrupam-se pelos ~195 valores distintos de `left` em vez de chamar `comb` por
defensor.

### Armadilha que isto abriu

O pool de onde saem os 4 moves **dele** não é o meu moveset. O
`score_variant` e o `worst_matchups` levaram por isso um `threat_moves`: na
camada 0 coincidem, mas no painel de moveset concreto passo 4 moves e ele
continua a sortear dos 194. Sem o parâmetro, pedir um moveset de 1 move
tornava o adversário inofensivo — apanhado por um teste que já existia
(`test_knowing_one_move_is_the_pool_average`).

O port JS divergia 1,1 pp porque o Python truncava o `safe` ao indexar a
tabela de KO e o JS usava o float. O corte passou a ser explícito no
`incoming_profile`, nos dois lados.


## 4c. O Struggle estava no pool, e a camada 0 em disco ainda o tem

O `load_moves` devolvia **194** moves de dano e um deles era o Struggle. Não
se aprende: não pode sair num moveset meu nem nos 4 slots do adversário, logo
não pertence ao pool de onde se sorteia. E ainda por cima vinha como NORMAL
de 50, quando em Gen 3 é typeless.

Apareceu ao verificar outra coisa — se implementar o Struggle no `sequence.py`
obrigava a recomputar (não obriga: o `sequence.py` é importado só pelo
`stall.py` e pelos testes, e a camada 0 ignora PP). O pool é agora **193**,
com um `NOT_LEARNABLE` explícito e teste.

**Impacto medido**, pool de 194 contra 193:

| | win | hp_left | risk |
|---|---|---|---|
| gyarados @ brock | −0,0003 | +0,0003 | +0,0005 |
| snorlax @ elite-4 | −0,0001 | 0,0000 | +0,0001 |

**A camada 0 em disco foi calculada com os 194**, e não a recomputei: são
40 h para mexer na quarta casa decimal. Fica como inconsistência conhecida —
o motor ao vivo da página usa 193 e a tabela usa 194, e as duas divergem no
máximo 0,0003. **Corrige-se na próxima recomputação que houver por outra
razão.**

Constantes que dependiam de 194 e foram refeitas: o `STATUS_PER_MON` passou
de 0,2298 a **0,2307** (`1 - C(166,4)/C(193,4) = 0,4555`), e os números do
Shedinja de 156/194 a **155/193** e de 72/194 a **71/193**.


## 4d. As abilities saíram do produto

**Observação que as tirou:** "como é que só existem 27 blisseys? Era suposto
existir 27 blisseys para cada ability". Está certa — a chave da grelha é
`(checkpoint, espécie, banda, perfil)` e não tem eixo de ability.

Mas o eixo, como o kernel media abilities, seria quase todo degenerado. O
`_with_ability` descontava o swing contra o defensor **mediano**, e contra o
mediano a vitória já está saturada:

```
blissey, brock, physical/def_tank/fast
  nenhuma      0,9039
  guts         0,9039    <- bit a bit igual
  intimidate   0,9039    <- bit a bit igual
  rock-head    0,9039    <- bit a bit igual
  truant       0,7789    <- o único que mexia
```

Um eixo de 5 valores com **2 valores distintos**, a 363 h. E um corolário: o
`_with_ability` era **código morto** — o `_compute` chamava o `score_variant`
sem `ability`, logo nunca corria, e se corresse dava zero em três casos de
quatro.

**Medido como deve ser**, nos defensores disputados (0,02 < win < 0,98), o
sinal existe e é pequeno:

| | mediano (o do kernel) | disputados |
|---|---|---|
| custo por variante | 472 ms | 57 ms |
| swing do Guts, Blissey no Brock | **0,0000** | **+0,0398** |

E depende muito do checkpoint: +0,036 no Brock, +0,0001 no Elite 4, porque lá
a fila de 30 mons mata o Guts antes de ele servir (§3.9c).

**Decisão: sai do produto agora, volta com o cálculo.** Mostrar quatro
valores de que três são iguais é pior do que não mostrar nada. Removidos: o
parâmetro `ability=` do `score_variant`, o `_with_ability`, o bloco de
habilidades do `engine.js`, os dois selectores e as colunas da página. O
rodapé passou a dizer que abilities não entram, em vez de a lacuna ser
silenciosa.

O `mon/abilities.py` **fica**, parqueado e marcado como tal: está testado e é
a especificação do que falta, não código a correr.

**O que isto desbloqueia depois**, e é a razão de valer as 210 h: comparar a
*melhor versão* de um mon com a base — quanto valeria um Swampert com uma
habilidade que o jogo não lhe dá. É uma pergunta de upper bound, e precisa do
eixo.


## 5. Próximos passos

Nada aqui bloqueia o que está publicado: a camada 0 está calculada e a página serve-a. São os
pontos onde o modelo pode ficar melhor, e os sítios onde assumi um valor em vez de o medir.

**Precisam de dados ou de calibração em jogo:**

1. **As chances de efeito do `move_meta` são modernas** e não há `move_changelog` para elas, logo
   não há como as reverter para Gen 3 a partir dos dados. Ficam por verificar. Quinta instância
   da armadilha.
2. ~~**O eixo das abilities**~~ **Construído** (§3.5d), por correr. O `export.py` empacota uma
   fatia só (a `none`) porque as cinco punham a página em ~12 MB inline — **decisão por tomar**:
   um ficheiro por fatia carregado a pedido, ou aceitar o download.
3. **A contagem do Elite 4** (`gauntlet.ELITE_FOUR_MONS = 30`) é a única que não
   sai do mapa — 5 treinadores × 6 mons, dado e não derivado. É de lá que sai o
   relógio do status no checkpoint que mais importa (§3.9c).
4. **Verificação em jogo das contagens do `dungeons.py`** — os embates obrigatórios fora dos
   ginásios são estimativa de FRLG, não dados medidos, e é deles que sai o número de mons de
   cada secção (§3.5c). Dentro dos ginásios já não há estimativa: contam todos, por regra.
3. **Atacante de referência** para o teste de glass cannon (§3.8): nível e stats. Não bloqueia o
   cálculo, só a etiquetagem — decide-se melhor depois de ver a distribuição.
4. **Critério de S/A/B por arquétipo** além dos percentis (durável, dano alto e lento). Idem.
5. **Nível exato da forced-evo** (assumido ~30). Determina a partir de que checkpoint o pool
   encolhe para evoluções finais.

**Menores:**

6. **Limites por stat no randomizer** (mínimo/máximo por slot), se existirem. Afetariam a
   esperança de `BST/6` do §3.2.
7. Confirmar em jogo a tabela do §3.3, sobretudo o conjunto "obrigatório" — sai dos spinners e
   walkers do mapa, que é um sinal de movimento e não de obrigatoriedade.
8. Fonte dos dados da run nas camadas 2-4: input manual ou leitura do Ironmon Tracker. Não
   bloqueia — o modo por omissão é consulta sem input (§1.2).

**Resolvidas:**

- ~~Os tipos das espécies são randomizados?~~ **Não.** Mantêm-se. A análise de type chart é segura.
- ~~A fórmula do skew produz stats negativos?~~ **Não.** O residual é `min/2` por construção (§3.2).
- ~~Base do skew na camada 0?~~ **Neutro por `BST/6`** (§3.2).
- ~~Granularidade dos buckets de BST?~~ **Sem buckets** — o espaço ocupado é <= 386, indexa-se
  pelo BST exato (§1.2).
- ~~Bans de BST em Gen 3?~~ **551, verificado na aquisição**; evolução pode ultrapassar (§1).
- ~~HP e Speed ficam de fora do skew?~~ **Não.** `(HP, Speed)` é o terceiro par, mesma fórmula (§3.2).
- ~~Quantas batalhas por dungeon?~~ **Só o caminho obrigatório** (§3.6b). O resto é opcional e
  o trade-off é chegar a um nível mais baixo — a tabela do §3.3 é o teto, não o piso.
- ~~Os moves de cura pura voltam ao pool?~~ **Não.** Ficam fora (GRUPOS.md B2b). O leech-seed
  fica dentro pelo dano por turno, não pela cura.
- ~~Os moves condicionais saem do pool?~~ **Não** — entram com o custo da condição modelado como
  turnos perdidos (GRUPOS.md B4, §3.6b).
- ~~Níveis por checkpoint?~~ **Medidos** a partir do FRLGIronmonMap, por curva de crescimento
  (§3.3). Os níveis do mapa já são os do Kaizo; a estimativa `vanilla x 1.5` fica validada para
  o adversário.
- ~~`hidden-power`?~~ **Fora do pool.** O BP depende de IVs que não se leem antes da run.
- ~~Estratégia de selecção de moveset?~~ **Gulosa** (4 slots x N candidatos). É a única que torna
  o problema tratável; agrupar por cima corta mais.
- ~~Valor representativo de cada banda de IV e o intervalo 20-24?~~ **5 / 15 / 27**, com a banda
  alta redefinida como `20+` (§3.4). O buraco fecha-se.
- ~~Classes de equivalência das abilities?~~ **Não há lista para fixar.** A opção (c) colapsou-a:
  4 habilidades têm mecânica modelada, as outras valem zero por decisão (§2.1).
- ~~Mantêm-se os dois motores?~~ **Sim, os dois.** O `battle.py` é analítico e rápido e serve o
  `abilities.py` e as medições de swing; o `sequence.py` dá o estado e serve as secções. A
  condição para isto ser indiferente é concordarem, e **não concordavam** — havia 9 pp de erro
  no `battle.py` (§4). Há agora um teste de concordância sobre 16 matchups nos dois sentidos de
  Speed, a 1e-9.
- ~~Como atravessa o HP uma troca: valor esperado ou distribuição?~~ **Distribuição de estados
  agrupados** (§3.6b). O valor esperado dilui o que interessa; o agrupamento por grelha de HP
  mantém o número de estados em ~300 e torna um trainer de 6 mons tratável.
- ~~Um move de dois turnos vale metade do BP por turno?~~ **Não.** A condição é turnos, não BP,
  e resolve-se turno a turno (§3.6b, GRUPOS.md B4).
- ~~Introdução de dados é obrigatória?~~ **Não** — consulta é o modo por omissão (§1.2).

---

### Publicacao

A camada 0 sao 35 MB de JSON e 281 394 celulas. Para o browser empacota-se em **1.5 MB**: os dois
numeros de cada celula cabem em `uint16` com 4 casas decimais, e a chave nao viaja -- deriva-se da
posicao no array. A ordem do indice vai no proprio payload, para a pagina nao a adivinhar.

A pagina e **um ficheiro so**, com dados e motor la dentro: abre-se com duplo clique e nao precisa
de servidor. Vive em `docs/index.html`, que e de onde o **GitHub Pages** a serve em
<https://goncalofgoncalves.github.io/IronMon-Solver/>. O `data/` fica fora do git.

**O `engine.js` e um port de seis modulos para JavaScript**, para responder a pergunta que a
tabela nao responde: um moveset *concreto*, calculado na hora contra os mesmos 10 422 adversarios,
em menos de 20 ms. Ha teste que o corre em node e compara com o kernel Python a 1e-9 -- foi a
terceira vez neste projeto que dois caminhos para a mesma resposta apanharam bugs, e desta vez
logo dois: `2 * level // 5` nao e `2 * floor(level/5)`, e o Python arredonda meios para par
(`round(132.5) == 132`), o que divergia em todo o BST que caisse num `.5`.

## 6. Referências

- [FRLG IronMON Map](https://kelseyyoung.github.io/FRLGIronmonMap/) — mapa interativo com dados de treinadores
- [Struggle (move) — Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Struggle_(move)) — typeless desde Gen 2, recuo de 1/4 do dano causado
- [Recoil — Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Recoil) — a tabela por geração
- [Official IronMon Randomizer Settings](https://gist.github.com/UTDZac/a147c497424dfbd537d8c4b0c22b5621) — settings strings oficiais
- [Kaizo IronMON+ rules](https://github.com/Corvimae/kaizo-ironmon-plus/blob/main/rules.md) — ruleset detalhado
- [FRLG Gym Leaders & Elite Four](https://pokemondb.net/firered-leafgreen/gymleaders-elitefour) — níveis vanilla, base da tabela §3.3
