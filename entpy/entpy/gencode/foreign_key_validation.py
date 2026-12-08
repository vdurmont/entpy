from entpy import CompositeForeignKey, Pattern, Schema
from entpy.framework.descriptor import Descriptor

_BASE_COLUMNS = {"id", "created_at", "updated_at", "soft_deleted_at"}


def validate_composite_foreign_keys(descriptor: Descriptor) -> None:
    owner = type(descriptor).__name__
    for foreign_key in descriptor.get_composite_foreign_keys():
        label = f"{owner}: composite foreign key {foreign_key.field_names}"
        if isinstance(descriptor, Pattern):
            raise ValueError(
                f"{label} is declared on a pattern; declare it on each schema."
            )
        if len(foreign_key.field_names) != len(foreign_key.target_field_names):
            raise ValueError(
                f"{label} has {len(foreign_key.field_names)} columns but "
                f"{len(foreign_key.target_field_names)} target columns."
            )
        if len(foreign_key.field_names) < 2:
            raise ValueError(f"{label} has a single column; use an EdgeField instead.")
        _validate_columns(label, descriptor, foreign_key.field_names)

        target = foreign_key.target
        if not issubclass(target, Schema):
            raise ValueError(
                f"{label} targets {target.__name__}, which is not a schema."
            )
        _validate_columns(label, target(), foreign_key.target_field_names)
        _validate_target_index(label, foreign_key)


def _validate_columns(label: str, descriptor: Descriptor, names: list[str]) -> None:
    columns = _BASE_COLUMNS | {field.name for field in descriptor.get_all_fields()}
    for name in names:
        if name not in columns:
            raise ValueError(
                f"{label}: {type(descriptor).__name__} has no column '{name}'."
            )


def _validate_target_index(label: str, foreign_key: CompositeForeignKey) -> None:
    referenced = set(foreign_key.target_field_names)
    for index in foreign_key.target().get_all_composite_indexes():
        if (
            index.unique
            and index.where is None
            and set(index.field_names) == referenced
        ):
            return
    raise ValueError(
        f"{label}: {foreign_key.target.__name__} needs a unique index over "
        f"{foreign_key.target_field_names} covering every row: "
        f"CompositeIndex(field_names={foreign_key.target_field_names}, "
        "unique=True, where=None). A partial index, which is CompositeIndex's "
        "default, cannot back a foreign key."
    )
