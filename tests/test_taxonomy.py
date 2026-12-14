"""Ref_Species codes with no ScientificName: aggregates vs higher-rank taxa."""
from seacar_seagrass_to_dwc.taxonomy import higher_rank_taxon


def _row(common, group=None, **ranks):
    return {"commonIdentifier": common, "group": group, **ranks}


def test_common_identifier_is_a_classification_value():
    assert higher_rank_taxon(_row("Porifera", "Porifera", phylum="Porifera")) == ("Porifera", "phylum")
    assert higher_rank_taxon(_row("Avrainvillea", "Macroalgae", genus="Avrainvillea",
                                  phylum="Chlorophyta")) == ("Avrainvillea", "genus")


def test_unknown_fauna_uses_lowest_rank():
    assert higher_rank_taxon(_row("Unknown barrel sponge", "Porifera",
                                  phylum="Porifera")) == ("Porifera", "phylum")
    assert higher_rank_taxon(_row("Octocorallia", "Octocorals", class_="Anthozoa",
                                  phylum="Cnidaria")) == ("Anthozoa", "class")


def test_seagrass_and_macroalgae_aggregates_stay_non_taxa():
    assert higher_rank_taxon(_row("Total seagrass", "Seagrass", order="Alismatales",
                                  phylum="Tracheophyta")) == (None, None)
    assert higher_rank_taxon(_row("Drift algae", "Macroalgae")) == (None, None)
    assert higher_rank_taxon(_row("No grass in quadrat", "Seagrass")) == (None, None)
