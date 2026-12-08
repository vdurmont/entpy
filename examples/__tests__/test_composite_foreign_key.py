import ast
from collections.abc import AsyncIterator

import pytest
from entpy import (
    Action,
    AllowAll,
    CompositeForeignKey,
    CompositeIndex,
    EdgeDelegate,
    EdgeField,
    Field,
    Pattern,
    PrivacyRule,
    Schema,
    StringField,
)
from entpy.framework.database import db
from entpy.gencode.foreign_key_validation import validate_composite_foreign_keys
from entpy.gencode.model_generator import generate as generate_model
from evc import ExampleViewerContext
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from generated.ent_grand_parent import EntGrandParentExample
from generated.ent_lineage import EntLineage, EntLineageExample
from generated.ent_parent import EntParentExample


@pytest.fixture
async def foreign_keys() -> AsyncIterator[None]:
    await db.session.execute(text("PRAGMA foreign_keys=ON"))
    yield
    await db.session.rollback()
    await db.session.execute(text("PRAGMA foreign_keys=OFF"))


@pytest.mark.usefixtures("foreign_keys")
async def test_rejects_a_reference_outside_the_parent(
    vc: ExampleViewerContext,
) -> None:
    grand_parent = await EntGrandParentExample.gen_create(vc)
    parent = await EntParentExample.gen_create(vc)

    await EntLineageExample.gen_create(
        vc, grand_parent_id=grand_parent.id, parent_id=parent.id
    )

    with pytest.raises(IntegrityError):
        await db.session.commit()


@pytest.mark.usefixtures("foreign_keys")
async def test_accepts_a_reference_inside_the_parent(
    vc: ExampleViewerContext,
) -> None:
    parent = await EntParentExample.gen_create(vc)

    parent_id = parent.id
    lineage = await EntLineageExample.gen_create(
        vc, grand_parent_id=parent.grand_parent_id, parent_id=parent_id
    )
    lineage_id = lineage.id
    await db.session.commit()

    reloaded = await EntLineage.genx(vc, lineage_id)
    assert (await reloaded.genx_parent()).id == parent_id


@pytest.mark.usefixtures("foreign_keys")
async def test_accepts_a_null_reference(vc: ExampleViewerContext) -> None:
    lineage_id = (await EntLineageExample.gen_create(vc, parent_id=None)).id
    await db.session.commit()

    assert await (await EntLineage.genx(vc, lineage_id)).gen_parent() is None


class _Base(Schema):
    def get_privacy_config(self, action: Action) -> list[EdgeDelegate | PrivacyRule]:
        return [AllowAll()]


class OwnerSchema(_Base):
    def get_fields(self) -> list[Field]:
        return [StringField("name", 10)]


class ItemSchema(_Base):
    def get_fields(self) -> list[Field]:
        return [EdgeField("owner", OwnerSchema).not_null()]

    def get_composite_indexes(self) -> list[CompositeIndex]:
        return [CompositeIndex(["owner_id", "id"], unique=True, where=None)]


class PartialItemSchema(_Base):
    def get_fields(self) -> list[Field]:
        return [EdgeField("owner", OwnerSchema).not_null()]

    def get_composite_indexes(self) -> list[CompositeIndex]:
        return [CompositeIndex(["owner_id", "id"], unique=True)]


def _referrer(foreign_key: CompositeForeignKey) -> Schema:
    class ReferrerSchema(_Base):
        def get_fields(self) -> list[Field]:
            return [
                EdgeField("owner", OwnerSchema).not_null(),
                EdgeField("item", ItemSchema),
            ]

        def get_composite_foreign_keys(self) -> list[CompositeForeignKey]:
            return [foreign_key]

        @classmethod
        def get_table_schema(cls) -> str | None:
            return "other"

    return ReferrerSchema()


def _key(
    target: type[Schema] = ItemSchema,
    field_names: list[str] | None = None,
    target_field_names: list[str] | None = None,
) -> CompositeForeignKey:
    return CompositeForeignKey(
        field_names=field_names or ["owner_id", "item_id"],
        target=target,
        target_field_names=target_field_names or ["owner_id", "id"],
    )


def test_valid_key_passes() -> None:
    validate_composite_foreign_keys(_referrer(_key()))


@pytest.mark.parametrize(
    ("foreign_key", "message"),
    [
        (_key(field_names=["owner_id"]), "1 columns but 2 target columns"),
        (
            _key(field_names=["item_id"], target_field_names=["id"]),
            "use an EdgeField",
        ),
        (_key(field_names=["owner_id", "missing_id"]), "no column 'missing_id'"),
        (_key(target_field_names=["owner_id", "missing"]), "no column 'missing'"),
        (_key(target=PartialItemSchema), "needs a unique index"),
        (_key(target=OwnerSchema, target_field_names=["name", "id"]), "unique index"),
    ],
    ids=[
        "length-mismatch",
        "single-column",
        "unknown-column",
        "unknown-target-column",
        "partial-target-index",
        "missing-target-index",
    ],
)
def test_invalid_key_is_rejected(
    foreign_key: CompositeForeignKey, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        validate_composite_foreign_keys(_referrer(foreign_key))


def test_pattern_target_is_rejected() -> None:
    class SomePattern(Pattern):
        def get_fields(self) -> list[Field]:
            return []

    foreign_key = _key()
    foreign_key.target = SomePattern  # type: ignore[assignment]
    with pytest.raises(ValueError, match="not a schema"):
        validate_composite_foreign_keys(_referrer(foreign_key))


def test_pattern_cannot_declare_a_key() -> None:
    class DeclaringPattern(Pattern):
        def get_fields(self) -> list[Field]:
            return [EdgeField("owner", OwnerSchema), EdgeField("item", ItemSchema)]

        def get_composite_foreign_keys(self) -> list[CompositeForeignKey]:
            return [_key()]

    with pytest.raises(ValueError, match="declared on a pattern"):
        validate_composite_foreign_keys(DeclaringPattern())


def test_table_args_keep_the_table_schema() -> None:
    content = generate_model(descriptor=_referrer(_key()), base_name="EntReferrer")

    model = next(
        node
        for node in ast.walk(ast.parse(content.code))
        if isinstance(node, ast.ClassDef) and node.name == "EntReferrerModel"
    )
    table_args = next(
        node.value
        for node in model.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "__table_args__"
    )
    assert isinstance(table_args, ast.Tuple)
    constraint, schema = table_args.elts
    assert isinstance(constraint, ast.Call)
    assert ast.literal_eval(constraint.args[1]) == ["item.owner_id", "item.id"]
    assert ast.literal_eval(schema) == {"schema": "other"}
