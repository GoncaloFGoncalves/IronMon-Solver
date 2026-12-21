"""As habilidades DELES, do lado do que eu lhes faco.

Sao randomizadas e uniformes sobre as 73 nao banidas, logo cada defensor tem
1/73 de ter a que anula um tipo. O efeito nao e "menos 1,4% de dano": e 1,4%
de **nenhum** dano, e isso passa pela distribuicao de KO de outra maneira.
"""

import pytest

from mon.foe import (FOE_ABILITIES, HALVED, NULLIFIED, halve_chance,
                     nullify_chance)


def test_the_pool_is_the_non_banned_abilities():
    # Huge Power, Pure Power e Wonder Guard saem; a ultima fica so no
    # Shedinja, que tem tratamento proprio no `stall.py`.
    assert FOE_ABILITIES == 73


def test_only_four_abilities_nullify_a_type_outright():
    assert NULLIFIED == {"GROUND": "levitate", "ELECTRIC": "volt-absorb",
                         "WATER": "water-absorb", "FIRE": "flash-fire"}


def test_thick_fat_halves_two_types_and_nothing_else():
    assert HALVED == {"FIRE": "thick-fat", "ICE": "thick-fat"}


def test_a_nullified_type_has_one_in_seventy_three():
    assert nullify_chance("GROUND") == pytest.approx(1 / 73)
    assert nullify_chance("ELECTRIC") == pytest.approx(1 / 73)


def test_a_type_nobody_nullifies_has_zero():
    for kind in ("NORMAL", "PSYCHIC", "DRAGON", "STEEL", "DARK"):
        assert nullify_chance(kind) == 0.0


def test_fire_is_both_nullified_and_halved_but_not_at_once():
    # A Flash Fire anula e a Thick Fat corta a metade. Sao habilidades
    # diferentes, logo os dois casos excluem-se: 1/73 cada.
    assert nullify_chance("FIRE") == pytest.approx(1 / 73)
    assert halve_chance("FIRE") == pytest.approx(1 / 73)
    assert nullify_chance("FIRE") + halve_chance("FIRE") < 1.0


def test_ice_is_halved_but_never_nullified():
    assert halve_chance("ICE") == pytest.approx(1 / 73)
    assert nullify_chance("ICE") == 0.0


def test_an_unknown_type_is_an_error():
    # Melhor rebentar do que devolver zero e esconder um tipo mal escrito.
    with pytest.raises(KeyError):
        nullify_chance("FAIRY")
    with pytest.raises(KeyError):
        halve_chance("fairy")


def _setup():
    from mon.pool import DefenderPool
    from mon.veekun import load_moves, load_species
    from mon.variants import variants
    species = load_species()
    moves = [m for m in load_moves() if m.kind == "power" and m.power]
    pool = DefenderPool([v for o in species for v in variants(o, 56, 31)])
    return species, moves, pool


def _wins(me, chosen, pool, moves):
    from mon.score import blend
    return blend(me, chosen, pool, threat_moves=moves)[0]


def _raw_trade(me, move, pool, moves, mons=7):
    """A troca sem o factor das habilidades dele, para comparar.

    Aplica o desconto do Intimidate, que o `blend` tambem aplica: sem isso o
    teste comparava um move fisico descontado com um nao descontado e
    atribuia a diferenca a anulacao.
    """
    import numpy as np
    from mon.incoming import incoming_profile, lethal_cap
    from mon.vector import defender_curves, ko_table, trade
    table = ko_table()
    share, safe = incoming_profile(me, moves, pool)
    letal = np.full(len(pool.hp), float(lethal_cap(me.hp)))
    first = np.where(me.speed > pool.speed, 1.0,
                     np.where(me.speed < pool.speed, 0.0, 0.5))
    from mon.moves import PHYSICAL_TYPES
    from mon.stages import queue_multiplier
    damage = pool.damage_matrix(me, [move])[0]
    if move.type in PHYSICAL_TYPES:
        damage = (damage * queue_multiplier(mons)).astype(np.int64)
    out = np.zeros(len(pool.hp))
    for incoming, weight in ((letal, share), (safe, 1.0 - share)):
        curves = defender_curves(me.hp, incoming, table)
        out += weight * trade(damage, me.hp, incoming, pool.hp, first,
                              table, curves=curves)[0]
    return out, damage


def test_a_nullified_type_loses_exactly_one_in_seventy_three_of_its_win():
    # Com dano zero a troca perde-se sempre, logo o cenario vale zero e o
    # efeito e um factor exacto. Confere-se contra a troca crua.
    import numpy as np
    from mon.foe import nullify_chance
    from mon.variants import variants
    species, moves, pool = _setup()
    one = [s for s in species if s.name == "blissey"][0]
    me = [v for v in variants(one, 70, 27)
          if v.profile == ("physical", "def_tank", "fast")][0]
    terra = next(m for m in moves if m.type == "GROUND")
    neutro = next(m for m in moves if m.type == "PSYCHIC")

    wins = _wins(me, [terra, neutro], pool, moves)
    cru_terra, _ = _raw_trade(me, terra, pool, moves)
    cru_neutro, _ = _raw_trade(me, neutro, pool, moves)

    # O GROUND perde exactamente 1/73 da vitoria crua.
    factor = 1.0 - nullify_chance("GROUND")
    assert np.allclose(wins[0], cru_terra * factor, atol=1e-12)
    # O PSYCHIC nao perde nada: ninguem o anula.
    assert nullify_chance("PSYCHIC") == 0.0
    assert np.allclose(wins[1], cru_neutro, atol=1e-12)
    # E o factor nao e zero nenhum: ha vitorias que ele corta de facto.
    assert cru_terra.max() > 0.5


def test_a_halved_type_sits_strictly_between_full_and_half_damage():
    # A Thick Fat corta a metade, nao anula: a vitoria tem de cair entre a do
    # dano inteiro e a do dano a metade, e muito mais perto da primeira,
    # porque so acontece 1/73 das vezes.
    import numpy as np
    from mon.foe import halve_chance
    from mon.variants import variants
    from mon.incoming import incoming_profile, lethal_cap
    from mon.vector import defender_curves, ko_table, trade
    species, moves, pool = _setup()
    one = [s for s in species if s.name == "gyarados"][0]
    me = [v for v in variants(one, 70, 27)
          if v.profile == ("special", "def_tank", "fast")][0]
    gelo = next(m for m in moves if m.type == "ICE" and m.power >= 90)

    wins = _wins(me, [gelo], pool, moves)[0]
    inteiro, damage = _raw_trade(me, gelo, pool, moves)

    table = ko_table()
    share, safe = incoming_profile(me, moves, pool)
    letal = np.full(len(pool.hp), float(lethal_cap(me.hp)))
    first = np.where(me.speed > pool.speed, 1.0,
                     np.where(me.speed < pool.speed, 0.0, 0.5))
    metade = np.zeros(len(pool.hp))
    for incoming, weight in ((letal, share), (safe, 1.0 - share)):
        curves = defender_curves(me.hp, incoming, table)
        metade += weight * trade(damage // 2, me.hp, incoming, pool.hp,
                                 first, table, curves=curves)[0]

    soft = halve_chance("ICE")
    assert np.allclose(wins, inteiro * (1 - soft) + metade * soft, atol=1e-12)
    # O fixture tem de distinguir: metade do dano tem de valer menos.
    assert metade.mean() < inteiro.mean() - 0.01
    # E o resultado fica no meio, encostado ao inteiro.
    assert metade.mean() < wins.mean() < inteiro.mean()
    assert inteiro.mean() - wins.mean() < 0.01
