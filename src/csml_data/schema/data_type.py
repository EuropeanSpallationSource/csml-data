# pylint: disable= fixme
"""Data Type Module."""

import contextlib
import sys
from copy import copy
from functools import cached_property
from types import new_class
from typing import (
    Any,
    ClassVar,
    Generator,
    Optional,
    TypeGuard,
    TypeVar,
    overload,
)

from typing_extensions import override

from csml_data.schema import _utils
from csml_data.schema.datamodel import (
    Array,
    DataWrapper,
    Scalar,
    ScalarBase,
    Struct,
    Variant,
)

Schema = type[DataWrapper] | TypeVar
ArrayFieldSchema = type[ScalarBase] | TypeVar
StructFieldSchema = type[Optional[DataWrapper]] | TypeVar


def variant_from_typevar(__type: TypeVar, /) -> type[Variant]:
    """Get variant from type variable.

    Args:
        __type (TypeVar): type variable.

    Returns:
        type[Variant]: a subclass of Variant.

    Raises:
        ValueError: If a matching sublcass could not be found.

    """

    variants: list[type[Variant]] = [
        subclass
        for subclass in (Variant,) + tuple(_utils.get_subclasses(Variant))
        if issubclass(subclass, DataWrapper) and subclass.get_type_var() is __type
    ]
    if variants:
        assert len(variants) == 1
        variant = variants[0]
        return variant
    raise ValueError(f"Variant for {__type=} could not be found.")


def unwrap_schema(__type: StructFieldSchema, /) -> type[DataWrapper]:
    """Get non-parameterized wrapper class.

    Args:
        __type (StructFieldSchema): The schema
    Return:
        type[DataWrapper]: Non-parameterized DataWrapper class.

    Examples:

    >>> assert unwrap_schema(Array[Scalar]) == Array
    >>> assert unwrap_schema(Optional[Array[Scalar]]) == Array

    """
    required = _utils.as_required(__type)
    wrapper = (
        variant_from_typevar(required)
        if isinstance(required, TypeVar)
        else _utils.get_origin(required)
    )
    return wrapper


def typevar_fields(
    __type: TypeVar, tags: Optional[tuple[str, ...]] = None
) -> dict[str, Any]:
    """Return tags and types of a variant.

    Args:
        __type (TypeVar): The variant type.
        tags (Optional[tuple[str, ...]]): Names of the types. Defaults to the
            names of the constraints if ``tags`` is None.

    Raises:
        ValueError: If any tag is not a string.
        ValueError: If length mismatch between constraints and tags.

    Returns:
        dict[str, Any]: Mapping of tag and type.

    """
    constraints = (__type.__bound__,) if __type.__bound__ else __type.__constraints__

    if tags is None:
        tags = tuple(t.__name__ for t in constraints)
    if not all(isinstance(tag, str) for tag in tags):
        raise ValueError(f"{tags=} are not valid")
    if len(set(tags)) != len(tags):
        raise ValueError(f"{tags=} are not unique")
    return dict(zip(tags, constraints, strict=True))


### Data Type


class DataType:
    """Basic class for data types"""

    _members: ClassVar[dict[Schema, "DataType"]] = {}

    def __new__(cls, __type):
        selected_class = DataType._get_class(__type)
        if selected_class is None:
            raise ValueError(f"datatype for {__type=} could not be found.")
        if cls is not selected_class:
            return selected_class(__type)
        if __type in cls._members:
            return cls._members[__type]
        self = super().__new__(cls)
        cls._members[__type] = self
        return self

    @classmethod
    def _get_class(cls, __type, /) -> type["DataType"] | None:
        result = [
            s._get_class(__type)  # pylint: disable=protected-access
            for s in cls.__subclasses__()
        ]
        result = [r for r in result if r is not None]
        if len(result) > 1:
            raise ValueError(f"Too many possible classes {result} for {__type=} ")
        if result:
            return result[0]
        if cls.is_valid(__type):
            return cls
        return None

    @classmethod
    def is_valid(cls, __type, /) -> bool:
        """Check if schema is valid

        Args:
            __type (Any): The schema

        Returns:
            bool: True if __type is a valid for the subclass.
        """
        origin = _utils.get_origin(__type)
        return _utils.is_subclass(origin, DataWrapper) and not _utils.is_subclass(
            origin, Variant
        )

    @classmethod
    def is_schema(cls, __type) -> bool:
        """Check if type is valid for any of the subclasses.

        Args:
            __type (Any): The type

        Returns:
            bool: True if __type is valid for any of the sublasses, False otherwise

        Example:

        >>> from csml_data.schema import Array,Int
        >>> assert DataType.is_schema(Array[Int])

        """
        try:
            cls._get_class(__type)
            return True
        except ValueError:
            return False

    def __init__(self, __type: Schema):
        self.schema = __type

    def __hash__(self):
        return hash(self.schema)

    def __eq__(self, other):
        return isinstance(other, DataType) and (self.schema == other.schema)

    def __ge__(self, other) -> bool:  # pylint: disable=too-many-return-statements
        """Check if values of other data type is accepted.

        Args:
            other (DataType): Other data type.

        Returns:
            bool: True is other is accepted by this type, false otherwise

        """
        if not isinstance(other, DataType):
            return False
        if self == other:
            return True
        if isinstance(self, VariantType):
            return any(f.data_type >= (other) for f in self.fields)
        if isinstance(other, VariantType):
            return all(self >= (f.data_type) for f in other.fields)
        if not issubclass(other.wrapper, self.wrapper):
            return False
        if not self.fields:
            return issubclass(other.wrapper, self.wrapper)
        return self.fields >= (other.fields)

    @cached_property
    def wrapper(self) -> type[DataWrapper]:
        """Get non-parameterized wrapper class."""
        return unwrap_schema(self.schema)

    def substitutions(self, other_fields: "Fields") -> tuple[Schema, ...]:
        """Find parameter substitutions for fields.

        Args:
            other_fields (Fields): Fields to find the parameter substitusions for.

        Raises:
            ValueError: If other_fields are not valid.

        Returns:
            tuple: The parameter substitutions.
        """
        try:
            type_vars = _utils.get_parameter_substitutions(self.schema)
        except AttributeError:
            return ()

        args: list[Schema] = []
        for type_var, schema in type_vars.items():
            s = set(self.fields.substitution(other_fields, type_var))
            if len(s) > 1:
                s.remove(type_var)
            if len(s) == 0:
                s.add(type_var)
            if len(s) > 1:
                raise ValueError(f"{other_fields=} are not valid")
            [arg] = s
            if schema in (type_var, arg):
                args.append(arg)
            else:
                raise ValueError(f"{other_fields=} are not valid")
        result = tuple(args)
        if result == tuple(type_vars):
            result = ()
        return result

    @cached_property
    def fields(self) -> "Fields":
        """Returns datatype fields, if any.

        Returns:
            Fields: A list of datatype fields, or an empty list for scalars.
        """
        _fields: list[ArrayField | StructField | VariantField] = []
        return Fields(_fields)

    def _yield_flat_field(self, prefix: list[str], optional: bool):
        if optional:
            yield prefix, Optional[self.schema]
        else:
            yield prefix, self.schema


#################################################################################################
class ScalarType(DataType):  # pylint: disable= too-few-public-methods
    """Data type for scalar types."""

    schema: type[Scalar]

    @cached_property
    @override
    def wrapper(self) -> type[Scalar]:
        """The wrapper class."""
        wrapper = _utils.get_origin(self.schema)
        return wrapper

    @classmethod
    @override
    def is_valid(cls, __type, /) -> TypeGuard[type[Scalar]]:
        """Check if schema is valid

        Args:
            __type (Any): The schema

        Returns:
            TypeGuard[type[Scalar]]: True if __type is a valid schema for the subclass.
        """
        origin = _utils.get_origin(__type)
        return super().is_valid(__type) and _utils.is_subclass(origin, Scalar)


class ArrayType(DataType):
    """Data type for array types."""

    schema: type[Array]

    @cached_property
    @override
    def wrapper(self) -> type[Array]:
        """Get non-parameterized wrapper class."""
        wrapper = _utils.get_origin(self.schema)
        return wrapper

    @classmethod
    @override
    def is_valid(cls, __type, /) -> TypeGuard[type[Array]]:
        """Check if schema is valid

        Args:
            __type (Any): The schema

        Raises:
            ValueError: If __type is optional.

        Returns:
            TypeGuard[type[Array]]: True if __type is a valid schema for the subclass.

        """
        origin = _utils.get_origin(__type)
        if not (super().is_valid(__type) and _utils.is_subclass(origin, Array)):
            return False
        [field] = _utils.get_parameter_substitutions(__type).values()
        return ArrayField.is_valid(field)

    @cached_property
    def field(self) -> "ArrayField":
        """The array data field."""
        [field] = _utils.get_parameter_substitutions(self.schema).values()
        return ArrayField("", field, Array)

    @cached_property
    def fields(self) -> "Fields":
        """Return the datatype field

        Returns:
            Fields: a list with only one element, namely the array field
        """
        return Fields([self.field])


class StructType(DataType):
    """Data type for Struct class."""

    base_wrapper_class = Struct
    schema: type[Struct]

    @cached_property
    @override
    def wrapper(self) -> type[Struct]:
        """The non parameterized wrapper class."""
        wrapper = _utils.get_origin(self.schema)
        return wrapper

    @cached_property
    def fields(self) -> "Fields":
        """Returns the datatype fields

        Returns:
            Fields: a list of the struct fields
        """
        origin = _utils.get_origin(self.schema)
        fields = (
            StructField(name, schema, origin)
            for name, schema in _utils.get_data_fields(self.schema).items()
        )
        return Fields(fields)

    @classmethod
    @override
    def is_valid(cls, __type, /) -> TypeGuard[type[Struct]]:
        """Check if schema is valid

        Args:
            __type (Any): The schema

        Raises:
            ValueError: If __type is optional.

        Returns:
            TypeGuard[type[Struct]]: True if __type is a valid schema for the subclass.
        """
        origin = _utils.get_origin(__type)

        return (
            super().is_valid(__type)
            and _utils.is_subclass(origin, Struct)
            and all(
                StructField.is_valid(name, schema, origin)
                for name, schema in _utils.get_data_fields(__type).items()
            )
        )

    @override
    def _yield_flat_field(self, prefix: list[str], optional: bool):
        for field in self.fields:
            yield from field.data_type._yield_flat_field(  # pylint: disable=protected-access
                prefix + [field.name],
                optional or field.optional,
            )

    def flat_fields(self, separator: str = "."):
        """Return a list of flattened fields.

        Nested struct fields are joined with ``separator`` to produce a single
        flat namespace. The schema attached to each leaf is wrapped in
        ``Optional`` if the field, or any ancestor field, is optional.

        Args:
            separator: The separator between nested field names, defaults to "."

        Example:

            >>> from csml_data.schema.normative_types import Time, NTAggregate
            >>> [f.name for f in DataType(Time).flat_fields('.')]
            ['secondsPastEpoch', 'nanoseconds', 'userTag']
            >>> names = [f.name for f in DataType(NTAggregate).flat_fields('.')]
            >>> 'firstTimeStamp.secondsPastEpoch' in names
            True
            >>> 'alarm.severity' in names
            True
        """
        return [
            StructField(separator.join(prefix), schema, Struct)
            for prefix, schema in self._yield_flat_field([], False)
        ]


class VariantType(DataType):
    """Data type for variant schema"""

    schema: TypeVar

    @cached_property
    @override
    def wrapper(self) -> type[Variant]:
        """Get non-parameterized wrapper class."""
        wrapper = variant_from_typevar(self.schema)
        return wrapper

    @classmethod
    @override
    def is_valid(cls, __type, /) -> TypeGuard[TypeVar]:
        if not isinstance(__type, TypeVar):
            return False
        try:
            variant = variant_from_typevar(__type)
        except ValueError:
            return False
        tags = variant.get_tags()
        return all(
            VariantField.is_valid(name, schema, variant)
            for name, schema in typevar_fields(__type, tags).items()
        )

    @cached_property
    def fields(self) -> "Fields":
        """Returns the datatype fields

        Returns:
            Fields: a list of the variant fields
        """
        tags = self.wrapper.get_tags()
        fields = (
            VariantField(name, schema, self.wrapper)
            for name, schema in typevar_fields(self.schema, tags).items()
        )
        return Fields(fields)


#################################################################################
class Field:
    """Base class for field for variant, struct and array classes."""

    def __init__(self, name, schema, parent):
        self.name = name
        self.schema = schema
        self.parent = parent

    @cached_property
    def data_type(self) -> DataType:
        """The data type."""
        return DataType(self.schema)

    @cached_property
    def _key(self):
        return self.name, self.schema, self.parent

    def __hash__(self):
        return hash(self._key)

    def __eq__(self, other):
        return isinstance(other, type(self)) and (other._key == self._key)

    def __ge__(self, other) -> bool:
        raise NotImplementedError

    @cached_property
    def optional(self) -> bool:
        """True if field is optional, False otherwise."""
        return False


class ArrayField(Field):
    """Field for array class."""

    name: str
    schema: ArrayFieldSchema
    parent: type[Array]

    @classmethod
    def is_valid(cls, schema) -> bool:
        """Test if a field is a valid array field.

        Args:
            schema (Any): The schema

        Returns:
            TypeGuard[ArrayFieldSchema]: True if the field is valid, False otherwise
        """
        return DataType.is_schema(schema) and issubclass(
            unwrap_schema(schema),
            ScalarBase,
        )

    def __ge__(self, other) -> bool:
        return isinstance(other, ArrayField) and (self.data_type >= other.data_type)


class VariantField(Field):
    """Field for variant classes."""

    name: str
    schema: Schema
    parent: type[Variant]

    @override
    def __ge__(self, other) -> bool:
        return (
            isinstance(other, VariantField)
            and (other.name == self.name)
            and (other.parent == self.parent)
            and (self.data_type >= other.data_type)
        )

    @classmethod
    def is_valid(cls, name, schema, parent) -> bool:
        """Test if a field is a valid variant field.

        Args:
            name (str): The tag or fild name.
            schema (Schema): The schema
            parent (type[Variant]): the parent

        Returns:
            bool: True if the field is valid, False otherwise


        >>> from csml_data.schema import Int, Variant
        >>> assert VariantField.is_valid('i', Int ,Variant)

        """
        return (
            isinstance(name, str)
            and DataType.is_schema(schema)
            and _utils.is_subclass(parent, Variant)
        )


class StructField(Field):
    """Field for struct classes."""

    name: str
    schema: StructFieldSchema
    parent: type[Struct]

    @cached_property
    @override
    def data_type(self) -> DataType:
        """The data type."""
        return DataType(_utils.as_required(self.schema))

    @cached_property
    @override
    def optional(self) -> bool:
        """True if field is optional, False otherwise."""
        return _utils.is_optional(self.schema)

    def __ge__(self, other) -> bool:
        return (
            isinstance(other, StructField)
            and (other.name == self.name)
            and (other.parent == self.parent)
            and (self.data_type >= other.data_type)
            and (self.optional or (not other.optional))
        )

    @classmethod
    def is_valid(cls, name, schema, parent) -> bool:
        """Test if a field is a valid array field.

        Args:
            __field (Any): The field

        Returns:
            bool: True if the field is valid, False otherwise

        """
        required = _utils.as_required(schema)
        return (
            isinstance(name, str)
            and DataType.is_schema(required)
            and _utils.is_subclass(parent, Struct)
        )


@overload
def _field(name: str, schema: ArrayFieldSchema, parent: type[Array]) -> ArrayField: ...
@overload
def _field(name: str, schema: Schema, parent: type[Variant]) -> VariantField: ...
@overload
def _field(
    name: str, schema: StructFieldSchema, parent: type[Struct]
) -> StructField: ...
def _field(name, schema, parent):
    if issubclass(parent, Struct):
        return StructField(name, schema, parent)
    if issubclass(parent, Variant):
        return VariantField(name, schema, parent)
    if issubclass(parent, Array):
        return ArrayField(name, schema, parent)
    raise ValueError(f"{parent=} is invalid")


#################################################################################
class Fields(list[ArrayField | StructField | VariantField]):
    """A collection of fields."""

    @cached_property
    def parent(self) -> DataType:
        """Return the parent data type.

        Raises:
            ValueError: If there is not a common parent.

        Returns:
            DataType: A common parent
        """
        parents = set(f.parent for f in self)
        if len(parents) > 1:
            raise ValueError(f"Cannot find one parent for multiple {parents = } ")
        [parent] = parents
        schema = parent.get_type_var() if issubclass(parent, Variant) else parent
        data_type = DataType(schema)
        return data_type

    def all_optional(self) -> bool:
        """Return true if all fields are optional."""
        return all(f.optional for f in self)

    # Kept commented for potential future use; remove in a follow-up if unused.
    # def as_all_required(self) -> "Fields":
    #     return Fields(
    #         [_field(f.name, _utils.as_required(f.schema), f.parent) for f in self]
    #     )

    def to_dict(self) -> dict[str | None, Schema | type[None]]:
        """Return a mapping of the fields."""
        return {f.name: f.schema for f in self}

    def __ge__(self, other):
        if not isinstance(other, Fields):
            return False
        remaining_fields = copy(self)
        for field in other:
            accepts = [t for t in remaining_fields if t.__ge__(field)]
            if len(accepts) == 0:
                return False
            remaining_fields.remove(accepts[0])
        return remaining_fields.all_optional()

    def substitution(
        self, other_fields: "Fields", type_var: TypeVar
    ) -> Generator[Schema, None, None]:
        """Identify typevar substuttions.

        Args:
            other_fields (Fields): Fields with substituted types.
            type_var (TypeVar): The substituted type variable

        Yields:
            type[Array] | type[Struct] | type[Scalar] | type[DataWrapper] | TypeVar: The
            substitutions.
        """
        for field in self:
            for other_field in other_fields:
                if field >= other_field:
                    if _utils.as_required(field.schema) == type_var:
                        yield _utils.as_required(other_field.schema)
                    else:
                        yield from field.data_type.fields.substitution(
                            other_field.data_type.fields, type_var
                        )

    def find_and_yield_schema(self) -> Generator[Schema, None, None]:
        """Find and yield matching struct or variant schema.

        Generic structure classes are parameterized if substitutions are found.
        If no matching subclass is found.

        Example: Find matching class.

        >>> from csml_data.schema import *
        >>> # Define fields and find the matching class:
        >>> fields = Fields([
        ...     Field("value", Array[Int], Struct),
        ...     Field("timeStamp", Time, Struct)
        ... ])
        >>> assert tuple(fields.find_and_yield_schema()) == (NTScalarArray[Int],)

        """
        if not self:
            raise ValueError(f"Cannot find parent for {self=}")
        if self.parent.fields >= self:
            args = self.parent.substitutions(self)
            result = self.parent.wrapper[args] if args else self.parent.schema  # type: ignore
            yield result
        else:
            for sub_class in self.parent.wrapper.__subclasses__():
                fields = Fields(
                    [_field(f.name, f.schema, sub_class) for f in self]  # type: ignore
                )
                with contextlib.suppress(ValueError):
                    yield from fields.find_and_yield_schema()


@overload
def match_schema(
    fields: dict[str, StructFieldSchema], wrapper: type[Struct]
) -> type[Struct]: ...


@overload
def match_schema(fields: dict[str, Schema], wrapper: type[Variant]) -> TypeVar: ...


def match_schema(fields, wrapper):
    """Find a matching schema from fields.

    Args:
        fields (dict[str, Schema]): The fields
        wrapper: Struct or Variant. Defaults to Struct.

    Raises:
        ValueError: If schema was not found.

    Returns:
        Schema: The schema.

    """
    _fields = Fields([_field(n, v, wrapper) for n, v in fields.items()])
    schemas = tuple(_fields.find_and_yield_schema())
    if schemas:
        return schemas[0]
    raise ValueError(f"schema not found for {fields=}")


def _common_data_wrapper(__type: Schema) -> type[DataWrapper]:
    if not isinstance(__type, TypeVar):
        origin = _utils.get_origin(__type)
        if not issubclass(origin, DataWrapper):
            raise ValueError(f"{__type=} is not a wrapper")
        if issubclass(origin, Variant):
            raise ValueError(f"{__type=} is a variant")
        return __type
    if __type.__bound__:
        return _common_data_wrapper(__type.__bound__)
    mros = tuple(set(_common_data_wrapper(t).mro()) for t in __type.__constraints__)
    mro = set.intersection(*mros)
    super_cls = {t1 for t1 in mro if any(t2 != t1 and issubclass(t2, t1) for t2 in mro)}
    base = tuple(mro - super_cls)
    wrappers = tuple(t for t in base if issubclass(t, DataWrapper))
    if not len(wrappers) == 1:
        raise ValueError(f"{wrappers=} is not a single wrapper")
    return wrappers[0]


def type_variant(
    name: str, type_: TypeVar, tags: Optional[tuple[str, ...]] = None
) -> type[Variant]:
    """find or create a subclass of Variant.

    Args:
        name (str): class name
        type_ (TypeVar): type variable
        tags (tuple[str, ...] | None): names of constraints, defaults to None

    Raises:
        ValueError: If class could neither be found nor created.

    Returns:
        type[Variant]: An existing or new subclass of Variant.

    Example:

    >>> from csml_data.schema import Int,String
    >>> T = TypeVar('T',Int,String)
    >>> AnyOfIntString = type_variant('AnyOfIntString',T)
    >>> assert issubclass(AnyOfIntString,Variant)

    """
    try:
        variant = variant_from_typevar(type_)
    except ValueError as err:
        fields = typevar_fields(type_, tags)
        if not all(
            VariantField.is_valid(name, schema, Variant)
            for name, schema in fields.items()
        ):
            raise ValueError(f"{fields=} are not valid") from err
        wrapper = _common_data_wrapper(type_)
        calling_module = sys._getframe().f_back.f_globals["__name__"]  # type: ignore # pylint: disable= protected-access
        namespace = {
            "__module__": calling_module,  # TODO: bugfix to set the module correct.
            "__slots__": (),
            "_type_var": type_,
            "_type_var_tags": tags,
        }
        new_variant_type: type[Variant] = new_class(
            name, (Variant, wrapper), {}, lambda ns: ns.update(namespace)
        )
        return new_variant_type
    if name != variant.__name__:
        raise ValueError(f"{variant=} exist but has conflicting name")
    if (tags is not None) and (variant.get_tags() != tags):
        raise ValueError(f"{variant=} exist but has conflicting tags")
    return variant


def type_struct(
    name: str, fields: dict[str, StructFieldSchema], **kwargs
) -> type[Struct]:
    """find or create a subclass of Struct.

    Args:
        name (str): class name
        fields (dict[str,StructFieldSchema]): Field types

    Returns:
        type[Struct]: An existing or new subclass of Struct.

    Raises:
        ValueError: If class could neither be found nor created.

    Example:

    >>> from csml_data.schema import Int,String,Array
    >>> MyStruct = type_struct('MyStruct',fields={'a':Array[Int],'s':String})
    >>> assert issubclass(MyStruct,Struct)

    """
    try:
        struct = match_schema(fields, Struct)
    except ValueError as err:
        if not all(
            StructField.is_valid(field_name, schema, Struct)
            for field_name, schema in fields.items()
        ):
            raise ValueError(f"{fields=} are not valid") from err
        calling_module = sys._getframe().f_back.f_globals["__name__"]  # type: ignore # pylint: disable= protected-access

        namespace = {
            "__module__": calling_module,  # TODO: bugfix to set the module correct.
            "__annotations__": fields,
            **kwargs,
        }
        new_struct_type: type[Struct] = new_class(
            name, (Struct,), {}, lambda x: x.update(namespace)
        )
        return new_struct_type

    if name != struct.__name__:
        raise ValueError(f"{struct=} exist but has conflicting name")
    return struct  # type: ignore


# Kept commented for potential future use; remove in a follow-up if unused.
# Depends on Fields.as_all_required (also commented out above).
# def _resolve(tuple_fields: list[tuple[list[str], StructField]]):
#     def get_schema(fields: Fields):
#         if fields.all_optional():
#             fields = fields.as_all_required()
#             optional = True
#         else:
#             optional = False
#         schema = tuple(fields.find_and_yield_schema())[0]
#         if optional:
#             schema = Optional[schema]
#         return schema
#
#     items = [names for names, _field in tuple_fields]
#     deep_items = max(items, key=len)
#     if len(deep_items) == 0:
#         fields = Fields([field for _names, field in tuple_fields])
#         return get_schema(fields)
#     key = items.index(deep_items)
#     new_tuple_fields = [
#         (items, field) for items, field in tuple_fields if items != deep_items
#     ]
#     new_fields = [field for items, field in tuple_fields if items == deep_items]
#     new_schema = get_schema(Fields(new_fields))
#     new_name = deep_items.pop()
#     new_field = StructField(new_name, new_schema, Struct)
#     new_tuple_fields.insert(key, (deep_items, new_field))
#     return _resolve(new_tuple_fields)
#
#
# def unflat(flat_fields: list[StructField], separator=".") -> StructFieldSchema:
#     fields: list[tuple[list[str], StructField]] = []
#     for field in flat_fields:
#         names = field.name.split(separator)
#         name = names.pop()
#         fields.append((names, StructField(name, field.schema, Struct)))
#
#     return _resolve(fields)


if __name__ == "__main__":
    import doctest

    doctest.testmod()
