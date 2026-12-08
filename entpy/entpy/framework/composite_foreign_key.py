from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from entpy.framework.schema import Schema


@dataclass
class CompositeForeignKey:
    field_names: list[str]
    target: type["Schema"]
    target_field_names: list[str]
    name: str | None = None
