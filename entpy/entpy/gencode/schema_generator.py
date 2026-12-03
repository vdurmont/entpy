import re

from entpy import Action, EdgeDelegate, EdgeField, PrivacyRule, Schema
from entpy.framework.fields.bytes_field import BytesField
from entpy.framework.fields.core import (
    FieldWithDefault,
    FieldWithDynamicExample,
    FieldWithExample,
)
from entpy.framework.fields.enum_field import EnumField
from entpy.gencode.base_generator import generate as generate_base
from entpy.gencode.example_generator import generate as generate_example
from entpy.gencode.generated_content import GeneratedContent
from entpy.gencode.introspection_generator import generate as generate_introspection
from entpy.gencode.model_generator import generate as generate_model
from entpy.gencode.mutator_generator import generate as generate_mutator
from entpy.gencode.mutator_generator import generate_pending
from entpy.gencode.query_generator import generate as generate_query
from entpy.gencode.serialization_generator import (
    SerializationContext,
    generate_api_models,
    generate_schema_serialize,
    validate_descriptor,
)
from entpy.gencode.utils import ImportedObject


def generate(
    schema_class: type[Schema],
    vc: ImportedObject,
    threshold_to_stop_loading_ents_for_count: int,
    privacy_mixin: ImportedObject | None = None,
    serialization: SerializationContext | None = None,
) -> str:
    schema = schema_class()
    base_name = schema_class.__name__.removesuffix("Schema")

    # Validate that the schema has at least one field
    _validate_has_fields(schema)
    # Validate that all field names are unique
    _validate_unique_field_names(schema)
    # Validate that EdgeFields don't end with _id
    _validate_edge_field_names(schema)
    # Validate that field names only contain lowercase letters, numbers, and underscores
    _validate_field_name_format(schema)
    _validate_privacy_config(schema)
    _validate_examples(schema)
    _validate_encrypted_fields(schema)
    validate_descriptor(schema, serialization)

    model_content = generate_model(descriptor=schema, base_name=base_name)
    api_model_content = (
        generate_api_models(descriptor=schema, base_name=base_name, ctx=serialization)
        if serialization
        else GeneratedContent(code="")
    )
    serialize_content = (
        generate_schema_serialize(schema=schema, base_name=base_name, ctx=serialization)
        if serialization
        else GeneratedContent(code="")
    )
    pending_content = generate_pending(schema=schema, base_name=base_name)
    base_content = generate_base(
        descriptor=schema,
        base_name=base_name,
        vc=vc,
        privacy_mixin=privacy_mixin,
    )
    query_content = generate_query(
        descriptor=schema,
        base_name=base_name,
        vc=vc,
        threshold_to_stop_loading_ents_for_count=threshold_to_stop_loading_ents_for_count,
    )
    mutator_content = generate_mutator(
        schema=schema,
        base_name=base_name,
        vc=vc,
    )
    example_content = generate_example(
        schema=schema,
        base_name=base_name,
        vc=vc,
    )
    introspection_content = generate_introspection(base_name=base_name)

    type_checking_imports = (
        model_content.type_checking_imports
        + api_model_content.type_checking_imports
        + serialize_content.type_checking_imports
        + pending_content.type_checking_imports
        + base_content.type_checking_imports
        + query_content.type_checking_imports
        + mutator_content.type_checking_imports
        + example_content.type_checking_imports
        + introspection_content.type_checking_imports
    )

    imports = (
        model_content.imports
        + api_model_content.imports
        + serialize_content.imports
        + pending_content.imports
        + base_content.imports
        + query_content.imports
        + mutator_content.imports
        + example_content.imports
        + introspection_content.imports
        + _get_patterns_imports(schema)
    )
    if type_checking_imports:
        imports.append("from typing import TYPE_CHECKING")
    imports = sorted(set(imports))  # Remove duplicates
    imports_code = "\n".join(imports)
    type_checking_imports_code = (
        "if TYPE_CHECKING:\n    " + "\n    ".join(type_checking_imports)
        if type_checking_imports
        else ""
    )

    return f"""from __future__ import annotations
import logging
from entpy import db, Ent, EntNotFoundError, ExecutionError, Action, Decision, ValidationError, validate_ent_id
from uuid import UUID
from datetime import datetime, UTC
from typing import Self
from abc import ABC
{vc}
{imports_code}
{type_checking_imports_code}

privacy_logger = logging.getLogger("entpy.privacy")

{model_content.code}

{api_model_content.code}

{pending_content.code}

{base_content.code}
{serialize_content.code}

{query_content.code}

{mutator_content.code}

{example_content.code}

{introspection_content.code}
"""  # noqa: E501


def _validate_has_fields(schema: Schema) -> None:
    """Validate that the schema has at least one field (from schema or patterns)."""
    all_fields = schema.get_all_fields()
    if not all_fields:
        raise ValueError(
            f"{schema.__class__.__name__} must have at least one field. "
            + "Define fields in the schema itself or include patterns that "
            + "provide fields."
        )


def _validate_unique_field_names(schema: Schema) -> None:
    """Validate that all field names (from schema and patterns) are unique."""
    all_fields = schema.get_all_fields()
    field_names = [field.name for field in all_fields]
    duplicates = [name for name in field_names if field_names.count(name) > 1]

    if duplicates:
        unique_duplicates = sorted(set(duplicates))
        raise ValueError(
            f"Duplicate field names found in {schema.__class__.__name__}: "
            + f"{', '.join(unique_duplicates)}"
        )


def _validate_edge_field_names(schema: Schema) -> None:
    """Validate that EdgeField names don't end with _id."""
    all_fields = schema.get_all_fields()
    invalid_edge_fields = [
        field.original_name
        for field in all_fields
        if isinstance(field, EdgeField) and field.original_name.endswith("_id")
    ]

    if invalid_edge_fields:
        raise ValueError(
            f"EdgeField names in {schema.__class__.__name__} should not end with '_id' "
            f"(this suffix is added automatically by EntPy): "
            + f"{', '.join(invalid_edge_fields)}"
        )


def _validate_field_name_format(schema: Schema) -> None:
    """Validate that field names only contain lowercase letters, numbers,
    and underscores."""
    all_fields = schema.get_all_fields()
    pattern = re.compile(r"^[a-z0-9_]+$")
    invalid_fields = [
        field.original_name
        for field in all_fields
        if not pattern.match(field.original_name)
    ]

    if invalid_fields:
        raise ValueError(
            f"Field names in {schema.__class__.__name__} must only contain "
            + "lowercase letters, numbers, and underscores: "
            + f"{', '.join(invalid_fields)}"
        )


def _validate_privacy_config(schema: Schema) -> None:
    for action in list(Action):
        config = schema.get_privacy_config(action)
        if not isinstance(config, list):
            raise ValueError(
                f"Privacy config for {type(schema).__name__} must return a list, got {type(config)}"
            )
        # List can contain both PrivacyRule and EdgeDelegate
        if len(config) == 0:
            raise ValueError(
                f"You need to provide at least one item in the privacy config list for {type(schema).__name__}"
            )
        # Validate each item in the list
        for item in config:
            if isinstance(item, EdgeDelegate):
                # Validate the edge exists and is not nullable
                found = False
                for field in schema.get_all_fields():
                    if (
                        isinstance(field, EdgeField)
                        and field.original_name == item.edge_name
                    ):
                        if field.nullable:
                            raise ValueError(
                                f"Edge {item.edge_name} cannot be used to delegate the privacy of {type(schema).__name__} because it is nullable."
                            )
                        if (
                            field.is_nullable_on_read
                            and action == Action.READ
                            and item.actions.get(action, action) is not None
                        ):
                            raise ValueError(
                                f"Edge {item.edge_name} of {type(schema).__name__} delegates READ privacy, so its target is always readable: it cannot be nullable on read."
                            )
                        found = True
                        break
                if not found:
                    raise ValueError(
                        f"Unable to find edge {item.edge_name} to delegate the privacy of {type(schema).__name__}"
                    )
            elif not isinstance(item, PrivacyRule):
                raise ValueError(
                    f"Invalid item type in privacy config list for {type(schema).__name__}: {type(item)}"
                )


def _validate_examples(schema: Schema) -> None:
    """Validate that unique fields have a dynamic example generator."""
    for field in schema.get_all_fields():
        if (
            field.is_unique
            and isinstance(field, FieldWithDynamicExample)
            and field.get_example_generator() is None
        ):
            raise ValueError(
                f"Unique field '{field.name}' must have a dynamic example generator."
            )

        if (
            not field.nullable
            and not isinstance(field, EdgeField)
            and isinstance(
                field, FieldWithExample | FieldWithDynamicExample | FieldWithDefault
            )
            and not (
                (
                    isinstance(field, FieldWithExample)
                    and field.get_example() is not None
                )
                or (
                    isinstance(field, FieldWithDynamicExample)
                    and field.get_example_generator() is not None
                )
                or (
                    isinstance(field, FieldWithDefault)
                    and field.generate_default() is not None
                )
            )
        ):
            raise ValueError(
                f"Non-nullable field '{field.name}' must have an example or default."
            )


def _validate_encrypted_fields(schema: Schema) -> None:
    for field in schema.get_all_fields():
        if isinstance(field, BytesField) and field.is_encrypted:
            if field.is_unique:
                raise ValueError(
                    f"Encrypted field '{field.name}' cannot enforce uniqueness."
                )
            if field.is_indexed:
                raise ValueError(
                    f"Encrypted field '{field.name}' cannot be queried, indexing does not make sense."
                )
            if field.name in schema.get_event_fields():
                raise ValueError(
                    f"Encrypted field '{field.name}' cannot be used in event fields."
                )


def _get_patterns_imports(schema: Schema) -> list[str]:
    # If a pattern has EnumFields, we need to import the Enum type
    patterns = schema.get_patterns()
    imports = []

    for pattern in patterns:
        for field in pattern.get_all_fields():
            if isinstance(field, EnumField):
                enum_type = field.enum_class
                module = enum_type.__module__
                import_statement = f"from {module} import {enum_type.__name__}"
                imports.append(import_statement)

    return imports
