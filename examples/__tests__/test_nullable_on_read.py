import pytest
from entpy import (
    Action,
    EdgeDelegate,
    EdgeField,
    EntNotFoundError,
    Field,
    PrivacyRule,
    Schema,
)
from entpy.gencode.schema_generator import generate
from entpy.gencode.utils import ImportedObject
from evc import ExampleTestViewerContext, ExampleViewerContext

from ent_privacy_parent_schema import EntPrivacyParentSchema
from generated.ent_privacy_reference import (
    EntPrivacyReference,
    EntPrivacyReferenceExample,
)


async def _gen_reference_hidden_from(
    vc: ExampleViewerContext,
) -> EntPrivacyReference:
    reference = await EntPrivacyReferenceExample.gen_create(ExampleTestViewerContext())
    return await EntPrivacyReference.genx(vc, reference.id)


async def test_hidden_target_reads_as_none(vc: ExampleViewerContext) -> None:
    reference = await _gen_reference_hidden_from(vc)

    assert await reference.gen_parent() is None
    assert reference.parent_id is not None


async def test_genx_raises_on_hidden_target(vc: ExampleViewerContext) -> None:
    reference = await _gen_reference_hidden_from(vc)

    with pytest.raises(EntNotFoundError, match="edge parent"):
        await reference.genx_parent()


async def test_required_edge_without_the_flag_still_raises(
    vc: ExampleViewerContext,
) -> None:
    reference = await _gen_reference_hidden_from(vc)

    with pytest.raises(EntNotFoundError, match="edge strict_parent"):
        await reference.gen_strict_parent()


async def test_readable_target_is_returned() -> None:
    vc = ExampleTestViewerContext()
    reference = await EntPrivacyReferenceExample.gen_create(vc)

    parent = await reference.gen_parent()

    assert parent is not None
    assert parent.id == reference.parent_id


def test_rejects_nullable_edge() -> None:
    with pytest.raises(ValueError, match="only a not_null\\(\\) edge"):
        EdgeField("parent", EntPrivacyParentSchema).nullable_on_read()


def test_rejects_deprecated_edge() -> None:
    with pytest.raises(ValueError, match="only a not_null\\(\\) edge"):
        EdgeField("parent", EntPrivacyParentSchema).deprecated().nullable_on_read()


def _generate(schema: type[Schema]) -> str:
    return generate(
        schema,
        vc=ImportedObject(module="evc", name="ExampleViewerContext"),
        threshold_to_stop_loading_ents_for_count=50,
    )


class ReadDelegatingSchema(Schema):
    def get_fields(self) -> list[Field]:
        return [
            EdgeField("parent", EntPrivacyParentSchema).not_null().nullable_on_read()
        ]

    def get_privacy_config(self, action: Action) -> list[EdgeDelegate | PrivacyRule]:
        return [EdgeDelegate(edge_name="parent")]


class WriteDelegatingSchema(Schema):
    def get_fields(self) -> list[Field]:
        return [
            EdgeField("parent", EntPrivacyParentSchema).not_null().nullable_on_read()
        ]

    def get_privacy_config(self, action: Action) -> list[EdgeDelegate | PrivacyRule]:
        return [EdgeDelegate(edge_name="parent", actions={Action.READ: None})]


def test_rejects_edge_delegating_read() -> None:
    with pytest.raises(ValueError, match="delegates READ privacy"):
        _generate(ReadDelegatingSchema)


def test_accepts_edge_delegating_other_actions() -> None:
    assert "class WriteDelegating(" in _generate(WriteDelegatingSchema)
