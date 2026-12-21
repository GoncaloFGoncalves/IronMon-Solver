"""Stat stages de Gen 3, e o unico que o modelo acompanha.

Em Gen 3 o stage -N multiplica o stat por `2 / (2 + N)`, ate -6. O modelo so
usa o lado negativo do Atk, e so por causa do **Intimidate**: e a unica
habilidade do adversario cujo efeito atravessa embates.

Porque atravessa: o Intimidate dispara quando o mon entra, e o debuff fica no
meu mon ate ele sair. Numa run de um so mon nunca se sai, logo os stages de
cada adversario da fila **somam-se** ate ao fim daquele treinador. Daqui vem
nao caber numa celula da tabela, que e uma troca isolada a stats cheios.

Tudo o resto que mexe em stages -- os moves de buff e debuff -- fica de fora
pela mesma razao de sempre (GRUPOS.md B): sem mecanica modelada vale zero em
vez de valer um palpite.
"""

from dataclasses import replace

MAX_STAGE = 6

# `2 / (2 + N)`, com N de 0 a 6.
ATTACK_STAGE = tuple(2 / (2 + n) for n in range(MAX_STAGE + 1))


def at_stage(fighter, stages: int):
    """O mesmo lutador com o Atk descido `stages` degraus.

    So o dano muda: o HP, a Speed e o PP sao outros eixos. O valor fica
    fraccionario de proposito -- o `_rolls` do `sequence.py` trabalha em
    vírgula flutuante e truncar aqui perdia a diferenca entre -1 e -2 em
    danos pequenos.
    """
    if stages <= 0:
        return fighter
    return replace(fighter,
                   damage=fighter.damage * ATTACK_STAGE[min(stages, MAX_STAGE)])
