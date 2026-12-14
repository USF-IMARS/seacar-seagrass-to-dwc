"""Taxonomy lookup, sourced from the Ref_Species sheet SEACAR ships in every
program's SEACAR_Metadata.xlsx.

SEACAR staff already reconcile every SpeciesID against the World Register of
Marine Species (WoRMS) or the Florida Plant Atlas and record the accepted
higher classification (see the sheet's own preamble). Using that beats a live
WoRMS API lookup: it's authoritative for what SEACAR means by each
CommonIdentifier, offline, and matches every dataset exactly (no rate limits,
no ambiguous-match guessing).

Not every SpeciesID is a real taxon. A handful are aggregate/placeholder
codes SEACAR uses within a quadrat read -- e.g. "Total seagrass" (sum across
species), "No grass in quadrat" (nothing found), "Drift algae" (unidentified
drift material). These have no ScientificName in Ref_Species; `is_taxon`
flags them so transform/occurrence.py can route their rows to event-level
measurements instead of fabricating an Occurrence with no scientific name.

Some codes without a ScientificName are still real taxa at a higher rank, and
the GOOS seagrass EOV schema (Duffy et al. 2026) wants every observed organism
as an Occurrence with a WoRMS LSID:

- the CommonIdentifier is itself a classification value ("Porifera" is the
  Phylum, "Avrainvillea" the GenusName): the taxon at that rank;
- a non-seagrass, non-macroalgae code with a classification ("Unknown barrel
  sponge", Phylum Porifera; "Octocorallia", Class Anthozoa): the taxon at its
  lowest filled rank, with the CommonIdentifier kept as a remark.

What is left are seagrass and macroalgae aggregates ("Total seagrass", "Drift
algae", "Other red algae"), which stay event-level facts (percentCover for
seagrass, macroalgaeCover for macroalgae).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

_HEADER_ROW = 7  # rows above the header are sheet title/preamble text, see tests/test_taxonomy.py

_RENAME = {
    "SpeciesID": "SpeciesID",
    "CommonIdentifier": "commonIdentifier",
    "Group1": "group",
    "ScientificName": "scientificName",
    "GenusName": "genus",
    "CommonName": "vernacularName",
    "Family": "family",
    "Order": "order",
    "Class": "class_",
    "Phylum": "phylum",
    "Kingdom": "kingdom",
    "Source": "taxonSource",
}


def load_species_reference(metadata_xlsx: Path) -> pd.DataFrame:
    df = pd.read_excel(metadata_xlsx, sheet_name="Ref_Species", skiprows=_HEADER_ROW)
    df = df.rename(columns=_RENAME)[list(_RENAME.values())]
    df["SpeciesID"] = df["SpeciesID"].astype("Int64")
    df = df.drop_duplicates(subset="SpeciesID", keep="first").set_index("SpeciesID")

    df["is_taxon"] = df["scientificName"].notna()
    # genus-only identifications ("Halophila sp.", "Caulerpa spp.") carry a
    # scientificName equal to the CommonIdentifier but no species epithet
    df["taxonRank"] = pd.NA
    df.loc[df["is_taxon"], "taxonRank"] = "species"
    df.loc[df["is_taxon"] & df["scientificName"].str.endswith((" sp.", " spp."), na=False), "taxonRank"] = "genus"

    df["higherRank"] = False
    for sid in df.index[~df["is_taxon"]]:
        name, rank = higher_rank_taxon(df.loc[sid].to_dict())
        if name:
            df.loc[sid, ["scientificName", "taxonRank", "is_taxon", "higherRank"]] = [name, rank, True, True]
    df["is_taxon"] = df["is_taxon"].astype(bool)
    df["higherRank"] = df["higherRank"].astype(bool)
    return df


# Ref_Species classification columns, lowest rank first
_RANKS = [("genus", "genus"), ("family", "family"), ("order", "order"),
          ("class_", "class"), ("phylum", "phylum")]
AGGREGATE_GROUPS = {"seagrass", "macroalgae"}


def higher_rank_taxon(row: dict) -> tuple[str | None, str | None]:
    """(scientificName, taxonRank) for a code with no ScientificName that is
    still a taxon at a higher rank, else (None, None). See the module docstring."""
    def text(key):
        value = row.get(key)
        return "" if value is None or pd.isna(value) else str(value).strip()

    common = text("commonIdentifier")
    for column, rank in _RANKS:
        if common and common == text(column):
            return common, rank
    if text("group").lower() in AGGREGATE_GROUPS:
        return None, None
    for column, rank in _RANKS:
        if text(column):
            return text(column), rank
    return None, None


def lookup(species_ref: pd.DataFrame, species_id) -> dict:
    """Return the taxonomy row for `species_id` as a dict, or an empty/non-taxon dict if absent."""
    try:
        row = species_ref.loc[int(species_id)]
    except (KeyError, ValueError):
        return {"is_taxon": False}
    return row.to_dict()


def worms_query_name(taxon: dict) -> str | None:
    """The name to hand WoRMS for this taxon: genus alone for genus-rank IDs
    ("Caulerpa spp." isn't a WoRMS-matchable string; "Caulerpa" is), the full
    scientificName otherwise."""
    if not taxon.get("is_taxon"):
        return None
    if taxon.get("taxonRank") == "genus":
        return taxon.get("genus")
    return taxon.get("scientificName")
