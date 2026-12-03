from __future__ import annotations

from typing import Self

from entpy.framework.descriptor import Descriptor
from entpy.framework.fields.core import Field


class EdgeField(Field):
    edge_class: type[Descriptor]
    should_generate_example: bool = True
    is_nullable_on_read: bool = False

    def __init__(self, name: str, edge_class: type[Descriptor]):
        super().__init__(name=name, actual_name=name + "_id")
        self.edge_class = edge_class

    @property
    def reads_as_nullable(self) -> bool:
        return self.nullable or self.is_nullable_on_read

    def nullable_on_read(self) -> Self:
        """The edge is required, but its target may not be readable by the viewer."""
        if self.nullable:
            raise ValueError(
                f"Edge {self.original_name} is nullable: only a not_null() edge "
                + "can be nullable on read."
            )
        self.is_nullable_on_read = True
        return self

    def get_python_type(self) -> str:
        return "UUID"

    def get_edge_type(self) -> str:
        classname = self.edge_class.__name__
        if classname.endswith("Pattern"):
            return "I" + classname.removesuffix("Pattern")
        return classname.removesuffix("Schema")

    def no_example(self) -> Self:
        self.should_generate_example = False
        return self
