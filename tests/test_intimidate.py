"""Intimidate acumula ao longo da fila de um treinador.

E a unica habilidade do adversario que atravessa embates: baixa o meu Atk um
stage por cada mon que entra, e numa run de um mon nunca se troca, logo os
stages somam-se ate ao fim daquele treinador. Por isso nao cabe numa celula
-- que e uma troca isolada -- e vive no `sequence.py`, ao lado do HP e do PP.
"""

import pytest

from mon.sequence import Fighter, State, run_section
from mon.stages import ATTACK_STAGE, at_stage


def eu(**kwargs) -> Fighter:
    base = dict(damage=60.0, hp=200.0, speed=120.0)
    base.update(kwargs)
    return Fighter(**base)


def ele(**kwargs) -> Fighter:
    base = dict(damage=18.0, hp=120.0, speed=60.0)
    base.update(kwargs)
    return Fighter(**base)


def test_the_gen_3_stage_table():
    # O stage -N multiplica por 2/(2+N); vai ate -6.
    assert ATTACK_STAGE[0] == 1.0
    assert ATTACK_STAGE[1] == pytest.approx(2 / 3)
    assert ATTACK_STAGE[2] == pytest.approx(0.5)
    assert ATTACK_STAGE[3] == pytest.approx(0.4)
    assert ATTACK_STAGE[6] == pytest.approx(0.25)
    assert len(ATTACK_STAGE) == 7


def test_at_stage_scales_only_the_damage():
    antes = eu()
    depois = at_stage(antes, 2)
    assert depois.damage == pytest.approx(antes.damage * 0.5)
    assert depois.hp == antes.hp and depois.speed == antes.speed
    assert depois.pp == antes.pp


def test_the_stage_is_clamped_at_six():
    assert at_stage(eu(), 9).damage == pytest.approx(eu().damage * 0.25)


def test_without_intimidate_nothing_changes():
    fila = [ele()] * 4
    assert (run_section(eu(), fila).survival
            == run_section(eu(), fila, intimidate=0.0).survival)


def test_intimidate_only_costs_survival():
    # Nunca ajuda: baixar o meu Atk so pode piorar.
    fila = [ele(hp=180.0)] * 5
    limpo = run_section(eu(), fila).survival
    com = run_section(eu(), fila, intimidate=1 / 73).survival
    assert com <= limpo


def test_certain_intimidate_bites_hard_in_a_long_queue():
    # Com p=1 cada mon tira um stage: ao sexto o meu Atk esta a 1/4. O
    # fixture tem de passar limpo, senao compara-se zero com zero -- foi o
    # que aconteceu com `hp=180`, onde eu ja morria sem Intimidate nenhum.
    fila = [ele(hp=110.0, damage=12.0)] * 6
    limpo = run_section(eu(), fila).survival
    sempre = run_section(eu(), fila, intimidate=1.0).survival
    assert limpo > 0.99, "sem Intimidate esta fila passa-se"
    assert sempre < 0.01, "com o Atk a 1/4 nao se passa"


def test_a_single_opponent_cannot_stack():
    # Um mon so da no maximo um stage, logo a diferenca e pequena.
    um = [ele()]
    limpo = run_section(eu(), um).survival
    sempre = run_section(eu(), um, intimidate=1.0).survival
    assert sempre <= limpo


def test_the_outcome_still_reports_plain_states():
    # Os stages sao estado interno: quem chama (o `stall.py`) continua a ver
    # `State -> probabilidade`, sem uma dimensao nova.
    out = run_section(eu(), [ele()] * 3, intimidate=1 / 73)
    assert out.states
    assert all(isinstance(s, State) for s in out.states)
    assert abs(sum(out.states.values()) - out.survival) < 1e-9


def test_the_probability_must_be_a_probability():
    for bad in (-0.1, 1.5):
        with pytest.raises(ValueError):
            run_section(eu(), [ele()], intimidate=bad)


def test_pruning_stays_an_order_of_magnitude_below_the_stored_precision():
    # A poda tira massa de ramos despreziveis, logo a sobrevivencia e um
    # limite inferior. Os dados guardam-se a 4 casas (resolucao 1e-4) e o
    # limiar escolhido mantem o erro em ~6e-6, 1/16 disso.
    import mon.sequence as sq
    assert sq.PRUNE == 1e-7
    fila = [ele(damage=3.0, hp=110.0)] * 30
    meu = eu(damage=90.0, hp=420.0, speed=140.0)
    apertado, solto = sq.PRUNE, 1e-4
    try:
        sq.PRUNE = apertado
        sq.resolve.cache_clear()
        fino = run_section(meu, fila, intimidate=1 / 73).survival
        sq.PRUNE = solto
        sq.resolve.cache_clear()
        grosso = run_section(meu, fila, intimidate=1 / 73).survival
    finally:
        sq.PRUNE = apertado
        sq.resolve.cache_clear()
    # Podar mais tira mais massa: o resultado so pode descer.
    assert grosso <= fino
    # E a diferenca entre os dois limiares e visivel, o que prova que o
    # fixture exercita mesmo a poda em vez de passar por nao ter ramos.
    assert fino - grosso > 1e-4


def test_pruning_also_bites_without_intimidate_but_far_below_precision():
    # Eu tinha escrito que sem Intimidate nao havia ramos para podar. E
    # falso: ha sempre ramos finos, e uma fila de 6 desce 0.994102680 ->
    # 0.994102301. O que importa e a ordem de grandeza, nao a ausencia.
    import mon.sequence as sq
    fila = [ele()] * 6
    meu = eu()
    apertado = sq.PRUNE
    try:
        sq.PRUNE = 0.0
        sq.resolve.cache_clear()
        exacto = run_section(meu, fila).survival
        sq.PRUNE = apertado
        sq.resolve.cache_clear()
        podado = run_section(meu, fila).survival
    finally:
        sq.PRUNE = apertado
        sq.resolve.cache_clear()
    assert podado < exacto, "ha mesmo ramos abaixo do limiar"
    # Mas o erro fica tres ordens de grandeza abaixo da resolucao de 1e-4.
    assert exacto - podado < 1e-6


# --- o Intimidate na tabela, como escalar por checkpoint ---

def test_the_queue_multiplier_is_the_mean_over_positions():
    # O Intimidate dispara quando o mon ENTRA, logo ao lutar o k-esimo da
    # fila ja levei Binomial(k, p) stages. A celula e uma luta generica,
    # portanto medeia-se sobre k = 1..N.
    from math import comb
    from mon.stages import ATTACK_STAGE, MAX_STAGE, queue_multiplier
    p = 1 / 73
    for mons in (1, 7, 30):
        esperado = sum(
            sum(comb(k, j) * p ** j * (1 - p) ** (k - j)
                * ATTACK_STAGE[min(j, MAX_STAGE)] for j in range(k + 1))
            for k in range(1, mons + 1)) / mons
        assert abs(queue_multiplier(mons, p) - esperado) < 1e-12


def test_a_longer_queue_means_a_smaller_multiplier():
    from mon.stages import queue_multiplier
    valores = [queue_multiplier(n) for n in (1, 7, 20, 30)]
    assert valores == sorted(valores, reverse=True)
    assert abs(queue_multiplier(7) - 0.9820) < 5e-4
    assert abs(queue_multiplier(30) - 0.9337) < 5e-4


def test_no_chance_means_no_discount():
    from mon.stages import queue_multiplier
    assert queue_multiplier(30, chance=0.0) == 1.0


def test_an_empty_queue_is_an_error():
    from mon.stages import queue_multiplier
    with pytest.raises(ValueError):
        queue_multiplier(0)


def test_only_physical_moves_are_discounted():
    # O Intimidate baixa o Atk, nao o SpA: uma build especial ignora-o. E
    # a distincao que torna o eixo util em vez de um factor global.
    from mon.pool import DefenderPool
    from mon.score import blend
    from mon.stages import queue_multiplier
    from mon.veekun import load_moves, load_species
    from mon.variants import variants
    species = load_species()
    moves = [m for m in load_moves() if m.kind == "power" and m.power]
    pool = DefenderPool([v for o in species for v in variants(o, 56, 31)])
    one = [s for s in species if s.name == "snorlax"][0]
    me = [v for v in variants(one, 70, 27)
          if v.profile == ("physical", "def_tank", "fast")][0]
    fisico = next(m for m in moves if m.type == "NORMAL" and m.power >= 80)
    especial = next(m for m in moves if m.type == "PSYCHIC" and m.power >= 80)

    curto = blend(me, [fisico, especial], pool, threat_moves=moves, mons=1)[0]
    longo = blend(me, [fisico, especial], pool, threat_moves=moves, mons=30)[0]
    assert queue_multiplier(30) < queue_multiplier(1)
    # O fisico perde com a fila longa; o especial fica igual.
    assert longo[0].mean() < curto[0].mean()
    assert longo[1].mean() == curto[1].mean()
