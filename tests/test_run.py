import json

from mon.run import (ABILITIES, OUT_DIR, SPECIES_PER_BLOCK, all_partitions,
                     migrate, status)
from mon.trainers import SPLITS


def test_the_curve_is_not_a_dimension_because_the_randomizer_fixes_it():
    # Todos os mons sao FLUCTUATING: ha uma curva, nao seis.
    chaves = {p.key for p in all_partitions()}
    assert not any(len(k) > 2 for k in chaves)


def test_the_ability_is_a_dimension_and_none_is_one_of_its_values():
    # 9 checkpoints x 5 fatias. `none` e a base contra a qual as outras se
    # comparam, logo e uma fatia e nao a ausencia de fatia.
    chaves = {p.key for p in all_partitions()}
    assert ("brock", "none") in chaves
    assert ("elite-4", "guts") in chaves
    assert len(chaves) == len(SPLITS) * len(ABILITIES) == 45
    # So as que tem mecanica modelada; as outras 69 dariam a fatia `none`.
    assert set(ABILITIES) == {"none", "guts", "truant", "intimidate",
                              "rock-head"}


def test_only_the_modelled_abilities_are_in_the_axis():
    from mon.abilities import _EFFECTS
    assert set(ABILITIES) - {"none"} == set(_EFFECTS)


def test_the_slice_path_puts_none_in_its_own_folder(tmp_path):
    # E o que faz as 40 h ja pagas contarem: o estado do batch e o conjunto
    # de ficheiros em disco, e `brock/000.json` passa a `brock/none/000.json`.
    parte = next(p for p in all_partitions()
                 if p.key == ("brock", "none") and p.index == 0)
    assert parte.path(tmp_path).parts[-3:] == ("brock", "none", "000.json")


def test_migrate_moves_the_old_files_into_the_none_slice(tmp_path):
    antigo = tmp_path / "brock"
    antigo.mkdir()
    (antigo / "000.json").write_text(json.dumps({"rows": []}))
    (antigo / "020.json").write_text(json.dumps({"rows": []}))
    assert migrate(tmp_path) == 2
    assert (tmp_path / "brock" / "none" / "000.json").exists()
    assert not (antigo / "000.json").exists()
    # Idempotente: correr outra vez nao mexe no que ja esta na subpasta.
    assert migrate(tmp_path) == 0


def test_no_species_is_left_out_or_repeated():
    blocos = sorted({p.index for p in all_partitions()})
    assert blocos[0] == 0
    assert len(blocos) * SPECIES_PER_BLOCK >= 386


def test_status_counts_what_is_on_disk(tmp_path):
    assert status(tmp_path) == (0, len(all_partitions()))
    part = all_partitions()[0]
    part.path(tmp_path).parent.mkdir(parents=True, exist_ok=True)
    part.path(tmp_path).write_text(json.dumps({}))
    feito, falta = status(tmp_path)
    assert feito == 1 and falta == len(all_partitions()) - 1


def test_the_default_output_lives_under_data():
    assert OUT_DIR.name == "camada0"
