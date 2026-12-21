"""As habilidades do adversario, do lado do que eu lhe faco.

As habilidades sao totalmente randomizadas (CONTEXT.md 3.5b), logo cada
defensor tem `1/73` de ter qualquer uma das nao banidas. Do ponto de vista
do meu dano so contam seis, e dividem-se em dois grupos com sitios
diferentes no modelo:

**Anulam um tipo** -- Levitate, Volt Absorb, Water Absorb, Flash Fire. O
meu move daquele tipo faz **zero**. Nao e "menos 1,4% de dano": e 1,4% de
nenhum dano, e isso passa pela distribuicao de KO de outra maneira. Como
com dano zero a troca se perde sempre, o efeito na vitoria daquele move e
exactamente `x (1 - 1/73)` -- e barato e exacto.

**Cortam a metade** -- Thick Fat, nos tipos FIRE e ICE. Esse precisa da
troca resolvida duas vezes, com dano inteiro e com metade.

Fora daqui ficam, de proposito:

- **Wonder Guard**, que e so do Shedinja e tem o `stall.py`;
- **Sturdy**, que so para moves de OHKO, e esses nao estao no pool;
- **Marvel Scale**, que precisa de status no proprio e o modelo nao
  acompanha status do adversario.

O que **nao** esta aqui e o **Intimidate**: baixa o meu Atk um stage por
cada mon que entra, logo acumula ao longo da fila de um treinador e
persiste. Isso e estado que atravessa embates e pertence ao `sequence.py`,
nao a uma celula, que e uma troca isolada.
"""

# 76 habilidades em Gen 3, menos Huge Power, Pure Power e Wonder Guard. A
# Wonder Guard fica so no Shedinja, que nao passa por aqui.
FOE_ABILITIES = 73

NULLIFIED = {
    "GROUND": "levitate",
    "ELECTRIC": "volt-absorb",
    "WATER": "water-absorb",
    "FIRE": "flash-fire",
}

HALVED = {
    "FIRE": "thick-fat",
    "ICE": "thick-fat",
}

_TYPES = frozenset({
    "NORMAL", "FIGHTING", "FLYING", "POISON", "GROUND", "ROCK", "BUG",
    "GHOST", "STEEL", "FIRE", "WATER", "GRASS", "ELECTRIC", "PSYCHIC",
    "ICE", "DRAGON", "DARK",
})


def _check(move_type: str) -> str:
    """Levanta `KeyError` num tipo que nao existe.

    Devolver zero escondia um tipo mal escrito, e o preco disso era uma
    habilidade silenciosamente ignorada em toda a tabela.
    """
    if move_type not in _TYPES:
        raise KeyError("tipo desconhecido: %r" % (move_type,))
    return move_type


def nullify_chance(move_type: str) -> float:
    """P(o defensor ter a habilidade que anula este tipo)."""
    return 1 / FOE_ABILITIES if _check(move_type) in NULLIFIED else 0.0


def halve_chance(move_type: str) -> float:
    """P(o defensor ter a habilidade que corta este tipo a metade)."""
    return 1 / FOE_ABILITIES if _check(move_type) in HALVED else 0.0
