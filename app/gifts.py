import re
from datetime import date
from pathlib import Path
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    field_validator,
    model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Tag = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)]

INTERESTS = {"coffee", "journaling", "hiking"}
KINDS = {"dripper", "decanter", "brewer", "notebook", "planner", "bottle"}
PRODUCT_LINKS = {
    "Hario USA": r"https://www\.hario-usa\.com/products/(?:v60-plastic-coffee-dripper-02|v60-ceramic-coffee-dripper-01|v60-drip-decanter)(?:\?variant=[0-9]+)?",
    "AeroPress": r"https://aeropress\.com/products/(?:aeropress-coffee-maker|aeropress-go-travel-coffee-press)",
    "Field Notes": r"https://fieldnotesbrand\.com/products/(?:original-kraft|national-parks|56-week-planner)",
    "Nalgene": r"https://nalgene\.com/product/32oz-wide-mouth-bottle/",
}


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interests: list[Tag] = Field(min_length=1, max_length=8)
    max_cents: int = Field(strict=True, ge=0)
    avoid: list[Tag] = Field(max_length=8)

    @field_validator("interests", "avoid")
    @classmethod
    def distinct_tags(cls, tags: list[str]) -> list[str]:
        return list(dict.fromkeys(tags))


class Gift(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Text
    title: Text
    merchant: Text
    url: Text
    price_cents: int = Field(strict=True, gt=0)
    checked_on: date
    reason: Text


class Product(Gift):
    interests: set[Tag] = Field(min_length=1)
    kinds: set[Tag] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_record(self):
        pattern = PRODUCT_LINKS.get(self.merchant)
        if not pattern or not re.fullmatch(pattern, self.url):
            raise ValueError("Unrecognized merchant product URL")
        if not self.interests <= INTERESTS or not self.kinds <= KINDS:
            raise ValueError("Unrecognized catalog tags")
        if self.checked_on > date.today():
            raise ValueError("Future catalog check date")
        return self


def load_catalog() -> list[Product]:
    data = Path(__file__).with_name("catalog.json").read_bytes()
    products = TypeAdapter(list[Product]).validate_json(data, strict=True)
    if len({p.id for p in products}) != len(products):
        raise ValueError("Duplicate catalog ID")
    if len({p.url for p in products}) != len(products):
        raise ValueError("Duplicate catalog URL")
    return products


CATALOG = load_catalog()


def recommend(query: Query) -> dict:
    wanted, excluded = set(query.interests), set(query.avoid)
    if excluded - (INTERESTS | KINDS):
        return {"status": "unsupported", "gifts": []}
    picks = [
        p for p in CATALOG
        if p.price_cents <= query.max_cents
        and p.interests & wanted
        and not (p.interests | p.kinds) & excluded
    ]
    picks.sort(key=lambda p: (-len(p.interests & wanted), p.price_cents, p.id))
    gifts = [p.model_dump(include=set(Gift.model_fields)) for p in picks[:3]]
    return {"status": "ok" if gifts else "no_matches", "gifts": gifts}
