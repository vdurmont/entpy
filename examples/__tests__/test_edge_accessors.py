import pytest
from entpy.framework.errors import EntNotFoundError
from evc import ExampleTestViewerContext, ExampleViewerContext

from generated.ent_child import EntChild, EntChildExample
from generated.ent_parent import EntParentMutator
from generated.ent_test_object import EntTestObject, EntTestObjectExample
from generated.ent_test_sub_object import EntTestSubObjectExample
from generated.ent_test_thing import IEntTestThing


async def test_gen_returns_none_when_required_target_is_hidden(
    vc: ExampleViewerContext,
) -> None:
    child = await EntChildExample.gen_create(vc)
    await EntParentMutator.soft_delete(vc, await child.genx_parent()).gen_save()
    reloaded = await EntChild.genx(ExampleTestViewerContext(), child.id)

    assert await reloaded.gen_parent() is None
    assert reloaded.parent_id == child.parent_id


async def test_genx_returns_required_edge(vc: ExampleViewerContext) -> None:
    child = await EntChildExample.gen_create(vc)

    parent = await child.genx_parent()

    assert parent.id == child.parent_id


async def test_genx_returns_set_nullable_edge(vc: ExampleViewerContext) -> None:
    sub_object = await EntTestSubObjectExample.gen_create(vc)
    obj = await EntTestObjectExample.gen_create(
        vc, optional_sub_object_id=sub_object.id
    )

    found = await obj.genx_optional_sub_object()

    assert found.id == sub_object.id


async def test_genx_raises_on_unset_nullable_edge(vc: ExampleViewerContext) -> None:
    obj = await EntTestObjectExample.gen_create(vc)
    assert await obj.gen_optional_sub_object_no_ex() is None

    with pytest.raises(
        EntNotFoundError,
        match=f"EntTestObject {obj.id}: edge optional_sub_object_no_ex has no value",
    ):
        await obj.genx_optional_sub_object_no_ex()


async def test_genx_names_the_edge_when_target_is_hidden(
    vc: ExampleViewerContext,
) -> None:
    child = await EntChildExample.gen_create(vc)
    await EntParentMutator.soft_delete(vc, await child.genx_parent()).gen_save()
    reloaded = await EntChild.genx(ExampleTestViewerContext(), child.id)

    message = (
        f"EntChild {child.id}: edge parent \\(EntParent {child.parent_id}\\) "
        + "is not readable or is soft-deleted"
    )
    with pytest.raises(EntNotFoundError, match=message):
        await reloaded.genx_parent()


async def test_genx_through_pattern(vc: ExampleViewerContext) -> None:
    obj = await EntTestObjectExample.gen_create(vc)
    thing = await IEntTestThing.genx(vc, obj.id)

    obj5 = await thing.genx_obj5()

    assert obj5.id == obj.obj5_id


async def test_genx_through_query(vc: ExampleViewerContext) -> None:
    obj = await EntTestObjectExample.gen_create(vc)
    ents = await EntTestObject.query(vc).where(EntTestObject.m.id == obj.id).gen()

    obj5 = await ents[0].genx_obj5()

    assert obj5.id == obj.obj5_id
