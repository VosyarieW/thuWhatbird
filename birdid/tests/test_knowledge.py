"""Tests that load the real enriched species data."""
from pathlib import Path

import pytest

from birdid.knowledge import load_species
from birdid.domain import bayes


def test_species_load():
    species = load_species()
    assert len(species) == 208
    ids = {s.id for s in species}
    assert len(ids) == 208  # no id collisions


def test_groups_present():
    species = load_species()
    groups = {s.group for s in species}
    assert "wild" in groups
    assert "domestic_or_introduced" in groups


def test_posterior_over_real_data():
    species = load_species()
    ranked = bayes.posterior(species, {"colors": ["黑", "白"]})
    assert len(ranked) == 208
    assert abs(sum(p for _, p in ranked) - 1.0) < 1e-9


def test_domestic_species_marked():
    species = load_species()
    dom = [s for s in species if s.group == "domestic_or_introduced"]
    assert len(dom) == 11
