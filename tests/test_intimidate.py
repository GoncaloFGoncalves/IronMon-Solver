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
    # Com p=1 cada mon tira um stage: ao sexto o meu Atk esta a 1/4.
    fila = [ele(hp=180.0)] * 6
    limpo = run_section(eu(), fila).survival
    sempre = run_section(eu(), fila, intimidate=1.0).survival
    assert sempre < limpo
    assert sempre < 0.5 * limpo, "um quarto do Atk tem de doer"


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
