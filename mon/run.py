"""Camada 0: o batch. `python -m mon.run`.

Ctrl+C a qualquer momento. Cada particao escreve ao acabar, e uma corrida
nova salta as que ja estao no disco -- o estado e o conjunto de ficheiros,
nao um ficheiro de progresso que se possa perder (CONTEXT.md 3.7).
"""

import argparse
import sys
import time
from pathlib import Path

from mon.batch import Partition, partitions, pending, run
from mon.dex import GEN_3
from mon.ivs import BANDS
from mon.levels import expected_levels, opponent_levels
from mon.learnset import moves_known_at
from mon.pool import DefenderPool
from mon.progress import Screen, fmt_duration
from mon.score import score_variant
from mon.tms import COMPATIBILITY, tms_available_at
from mon.gauntlet import checkpoint_mons
from mon.trainers import SPLITS, load_trainers
from mon.vector import ko_table
from mon.variants import variants

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "camada0"
SPECIES_PER_BLOCK = 20
# O eixo das habilidades. `none` e uma fatia como as outras e **e a base**:
# e contra ela que as restantes se comparam. So entram as que tem mecanica
# modelada; as outras 69 dariam uma fatia identica a `none` (CONTEXT.md 4d).
ABILITIES = ("none", "guts", "truant", "intimidate", "rock-head")
# O `checkpoints.py` e o `tms.py` usam o nome por extenso; os splits usam slug.
_CHECKPOINT_NAMES = {"brock": "Brock", "misty": "Misty", "surge": "Lt. Surge",
                     "erika": "Erika", "koga": "Koga", "sabrina": "Sabrina",
                     "blaine": "Blaine", "giovanni": "Giovanni",
                     "elite-4": "Elite 4"}


def all_partitions(abilities=ABILITIES) -> list[Partition]:
    """A chave e `(checkpoint, ability)`: 9 x 5 x blocos de especies.

    A curva de crescimento **nao** entra: o randomizer padroniza todos os mons
    para FLUCTUATING, logo ha uma curva e nao seis.

    A chave era `(checkpoint,)` e passou a levar a habilidade -- era para isso
    que ela era uma tupla. O caminho e `out_dir / *chave / NNN.json`, logo a
    fatia `none` cai em `brock/none/000.json`: mover os ficheiros antigos de
    `brock/` para `brock/none/` faz as 40 h ja pagas contarem, porque o estado
    do batch e o conjunto de ficheiros em disco. Ver `python -m mon.run
    --migrate`.
    """
    return partitions([(checkpoint, ability)
                       for checkpoint in SPLITS for ability in abilities],
                      list(range(0, len(GEN_3), SPECIES_PER_BLOCK)))


def migrate(out_dir=OUT_DIR) -> int:
    """Move `<ckpt>/NNN.json` para `<ckpt>/none/NNN.json`.

    Os ficheiros antigos **sao** a fatia sem habilidade: foram calculados com
    o `score_variant` a nao receber `ability`, que e o mesmo que `none`. A
    unica diferenca e o pool de 194 moves em vez de 193 (CONTEXT.md 4c), que
    vale <= 0.0003.
    """
    moved = 0
    for checkpoint in SPLITS:
        folder = Path(out_dir) / checkpoint
        if not folder.is_dir():
            continue
        destino = folder / "none"
        for path in sorted(folder.glob("*.json")):
            destino.mkdir(parents=True, exist_ok=True)
            path.replace(destino / path.name)
            moved += 1
    return moved


def status(out_dir=OUT_DIR) -> tuple[int, int]:
    todas = all_partitions()
    falta = len(pending(todas, out_dir))
    return len(todas) - falta, falta


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="mon.run", description=__doc__)
    parser.add_argument("--checkpoint", help="correr so um checkpoint")
    parser.add_argument("--ability", help="correr so uma fatia do eixo",
                        choices=ABILITIES)
    parser.add_argument("--migrate", action="store_true",
                        help="mover os ficheiros antigos para a fatia `none`")
    parser.add_argument("--status", action="store_true",
                        help="dizer quanto falta e sair")
    parser.add_argument("--out", default=OUT_DIR, type=Path)
    args = parser.parse_args(argv)

    if args.migrate:
        moved = migrate(args.out)
        print("%d ficheiros movidos para a fatia `none`." % moved)
        return 0

    if args.status:
        feito, falta = status(args.out)
        print("%d particoes feitas, %d por fazer" % (feito, falta))
        return 0

    todas = all_partitions()
    if args.checkpoint:
        todas = [p for p in todas if p.key[0] == args.checkpoint]
        if not todas:
            parser.error("checkpoint desconhecido: %s" % args.checkpoint)
    if args.ability:
        todas = [p for p in todas if p.key[1] == args.ability]

    falta = len(pending(todas, args.out))
    print("%d particoes por fazer. Ctrl+C para parar; retoma-se daqui." % falta)
    started = time.perf_counter()
    screen = Screen(total=falta)

    def on_start(part, feitas):
        checkpoint, ability = part.key
        fim = min(part.index + SPECIES_PER_BLOCK, 386)
        screen.partition(
            "%s / %s" % (checkpoint, ability), feitas, cells_in(part),
            note="espécies %d-%d · nível %d vs %d"
                 % (part.index + 1, fim,
                    expected_levels()[SPLITS.index(checkpoint)],
                    opponent_levels()[SPLITS.index(checkpoint)]))
        return screen.cell

    try:
        run(todas, _compute, args.out, on_start=on_start)
    except KeyboardInterrupt:
        feitas = falta - len(pending(todas, args.out))
        screen.finish("\nparado. %d particoes escritas em %s. Corre outra vez "
                      "para continuar."
                      % (feitas, fmt_duration(time.perf_counter() - started)))
        return 130
    screen.finish("acabou em %s." % fmt_duration(time.perf_counter() - started))
    return 0


def cells_in(part: Partition) -> int:
    """Quantas celulas tem esta particao -- o denominador da barra de dentro."""
    from mon.dex import GEN_3
    from mon.skew import profiles
    especies = len(range(part.index,
                         min(part.index + SPECIES_PER_BLOCK, len(GEN_3))))
    return especies * len(BANDS) * len(profiles(600))


def _compute(part: Partition, on_cell=None) -> dict:
    """Uma particao: um bloco de especies contra o pool, num checkpoint.

    `on_cell(n)` recebe quantas celulas ja estao feitas. Uma particao leva ~14
    min, logo sem isto o ecra ficava parado um quarto de hora de cada vez.
    """
    from mon.veekun import load_moves, load_schedules, load_species, load_upside
    species = load_species()
    moves = [move for move in load_moves() if move.kind == "power" and move.power]
    upsides = load_upside()
    schedules = load_schedules()
    checkpoint, ability = part.key
    split = SPLITS.index(checkpoint)
    level = expected_levels()[split]
    # O adversario esta ao nivel que o mapa diz, nao ao meu: no Brock estou 8
    # niveis abaixo dele, e e dai que vem a dificuldade (3.3).
    their_level = opponent_levels()[split]
    table = ko_table()
    tms = len(tms_available_at(_CHECKPOINT_NAMES[checkpoint])) * COMPATIBILITY
    # `none` e a ausencia, e o relogio da fila conta para as que dependem de
    # status (3.9c): 7 mons no Brock, 30 no Elite 4.
    wanted = "" if ability == "none" else ability
    mons = checkpoint_mons(checkpoint, load_trainers())

    pool = DefenderPool([variant for other in species
                         for variant in variants(other, their_level, 31)])
    block = species[part.index:part.index + SPECIES_PER_BLOCK]

    rows = []
    for one in block:
        # Quantos moves o mon conhece: os do calendario mais os TMs que ja
        # apanhei, metade dos quais compativeis (3.5b).
        known = int(moves_known_at(schedules[one.number], level) + tms)
        for band, iv in BANDS:
            for attacker in variants(one, level, iv):
                cell = score_variant(attacker, moves, pool, known=known,
                                     ability=wanted, mons=mons,
                                     upsides=upsides, table=table)
                if on_cell is not None:
                    on_cell(len(rows) + 1)
                rows.append({"species": one.number, "band": band,
                             "profile": list(attacker.profile),
                             "win": round(cell.win, 4),
                             "hp_left": round(cell.hp_left, 4),
                             "risk": round(cell.risk, 4),
                             "swing": round(cell.swing, 4),
                             "contested": round(cell.contested, 4),
                             "known": cell.known})
    return {"checkpoint": checkpoint, "ability": ability, "level": level,
            "opponent_level": their_level, "rows": rows}


if __name__ == "__main__":
    sys.exit(main())
