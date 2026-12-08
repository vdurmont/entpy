from entpy import (
    Action,
    AllowAll,
    CompositeForeignKey,
    EdgeDelegate,
    EdgeField,
    Field,
    PrivacyRule,
    Schema,
)
from ent_grand_parent_schema import EntGrandParentSchema
from ent_parent_schema import EntParentSchema


class EntLineageSchema(Schema):
    def get_fields(self) -> list[Field]:
        return [
            EdgeField("grand_parent", EntGrandParentSchema).not_null(),
            EdgeField("parent", EntParentSchema),
        ]

    def get_composite_foreign_keys(self) -> list[CompositeForeignKey]:
        return [
            CompositeForeignKey(
                field_names=["grand_parent_id", "parent_id"],
                target=EntParentSchema,
                target_field_names=["grand_parent_id", "id"],
                name="lineage_parent_matches_grand_parent_fkey",
            )
        ]

    def get_privacy_config(self, action: Action) -> list[EdgeDelegate | PrivacyRule]:
        return [AllowAll()]
