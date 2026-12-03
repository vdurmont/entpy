from entpy import (
    Action,
    AllowAll,
    EdgeDelegate,
    EdgeField,
    Field,
    PrivacyRule,
    Schema,
)

from ent_privacy_parent_schema import EntPrivacyParentSchema
from tiers import Tier


class EntPrivacyReferenceSchema(Schema):
    """Readable by anyone, while the parents it points to are not."""

    def get_fields(self) -> list[Field]:
        return [
            EdgeField("parent", EntPrivacyParentSchema)
            .not_null()
            .nullable_on_read()
            .serialize(Tier.ITEM),
            EdgeField("strict_parent", EntPrivacyParentSchema).not_null(),
        ]

    def get_privacy_config(self, action: Action) -> list[EdgeDelegate | PrivacyRule]:
        return [AllowAll()]
