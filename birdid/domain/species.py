"""Species data model and feature container."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from . import ontology


class Features(BaseModel):
    size: str = ""
    colors: list[str] = Field(default_factory=list)
    part_colors: dict[str, str] = Field(default_factory=dict)
    behavior: list[str] = Field(default_factory=list)
    habitat: list[str] = Field(default_factory=list)
    diet: list[str] = Field(default_factory=list)
    voice: str = ""
    marks: list[str] = Field(default_factory=list)

    @field_validator("colors")
    @classmethod
    def _colors_in_vocab(cls, v):
        return ontology.validate_color_list(v)

    @field_validator("behavior")
    @classmethod
    def _behavior_in_vocab(cls, v):
        return ontology.validate_behavior_list(v)

    @field_validator("habitat")
    @classmethod
    def _habitat_in_vocab(cls, v):
        return ontology.validate_habitat_list(v)

    @field_validator("part_colors")
    @classmethod
    def _normalize_parts(cls, v):
        normalized = {}
        for k, val in v.items():
            canon = ontology.PART_ALIASES.get(k, k)
            if canon not in ontology.CANONICAL_PARTS:
                continue
            if isinstance(val, list):
                val = "".join(val)
            val = str(val)
            if canon in normalized:
                normalized[canon] = "".join(dict.fromkeys(normalized[canon] + val))
            else:
                normalized[canon] = val
        return normalized

    @field_validator("size")
    @classmethod
    def _size_in_vocab(cls, v):
        return v if ontology.is_valid_size(v) else ""


class Species(BaseModel):
    id: str
    name_cn: str
    name_en: str = ""
    name_sci: str = ""
    aliases: list[str] = Field(default_factory=list)
    group: str = "wild"
    nfga: str = ""
    iucn: str = ""
    residency: str = ""
    commonness: str = ""
    record_count: int = 0
    observed_seasons: list[str] = Field(default_factory=list)
    observed_years: list[int] = Field(default_factory=list)
    features: Features = Field(default_factory=Features)
    similar_species: list[str] = Field(default_factory=list)
    confidence: dict = Field(default_factory=dict)

    @field_validator("group")
    @classmethod
    def _group_valid(cls, v):
        if v not in ontology.GROUPS:
            raise ValueError(f"invalid group {v!r}")
        return v

    @property
    def is_wild(self) -> bool:
        return self.group == "wild"

    @property
    def protected(self) -> bool:
        return self.nfga in ("I", "II")

    def all_names(self) -> list[str]:
        names = [self.name_cn, self.name_en, self.name_sci]
        names += self.aliases
        return [n for n in names if n]
