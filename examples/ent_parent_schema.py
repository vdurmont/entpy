from entpy import (
    CompositeIndex,
    Field,
    Schema,
    StringField,
    EdgeField,
    Action,
    AllowAll,
    EdgeDelegate,
    PrivacyRule,
)
from ent_grand_parent_schema import EntGrandParentSchema
from tiers import Tier


class EntParentSchema(Schema):
    def get_fields(self) -> list[Field]:
        return [
            EdgeField("grand_parent", EntGrandParentSchema)
            .not_null()
            .serialize(Tier.DETAILED),
            StringField("name", 100).not_null().example("Vincent").serialize(Tier.ITEM),
        ]

    def get_composite_indexes(self) -> list[CompositeIndex]:
        return [
            CompositeIndex(
                field_names=["grand_parent_id", "id"], unique=True, where=None
            )
        ]

    def get_privacy_config(self, action: Action) -> list[EdgeDelegate | PrivacyRule]:
        return [AllowAll()]
