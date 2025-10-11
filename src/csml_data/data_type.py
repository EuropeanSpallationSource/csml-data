import contextlib
from copy import copy
from functools import cached_property
from typing import (
    ClassVar,
    Generator,
    Generic,
    Optional,
    TypeGuard,
    TypeVar,
    get_args,
)

from csml_data import _utils
from csml_data._datamodel import (
    Array,
    Scalar,
    Struct,
    Variant,
    Wrapper,
)

ParentType = type[Array] | type[Struct] | type[Wrapper] | type[Variant]
ParentSchema = type[Array] | type[Struct] | TypeVar
FieldSchema = type[Array] | type[Struct] | type[Scalar] | type[Wrapper] | TypeVar


def find_variant(__type: TypeVar) -> type[Variant]:
    """get variant from type variable.

    :param __type: type variable
    :type __type: TypeVar
    :raises ValueError: If no variant base class is found
    :return: a subclass of Variant type.
    :rtype: type[Variant]

    """

    variants: list[type[Variant]] = []
    for subclass in (Variant,) + tuple(_utils.get_subclasses(Variant)):
        if subclass.get_type_var() is __type:
            variants.append(subclass)
    if variants:
        [variant] = variants
        return variant
    raise ValueError(f"Variant for {__type=} could not be found.")


def get_wrapper(__type: Optional[FieldSchema], /) -> type[Variant] | type[Wrapper]:
    """Get non-parameterized wrapper class.

    :param __type: The type
    :type __type: Schema
    :return: Non-parameterized Wrapper class.

    Examples:
    >>> assert get_wrapper_origin(Array[Scalar]) == Array
    >>> assert get_wrapper_origin(Optional[Array[Scalar]]) == Array
    >>> assert get_wrapper_origin(W) is VariantAny
    """
    required = _utils.as_required(__type)
    wrapper = (
        find_variant(required)
        if isinstance(required, TypeVar)
        else _utils.get_origin(required)
    )
    return wrapper


def get_variant_fields(__type: TypeVar, tags: Optional[tuple[str, ...]]):
    if __type.__constraints__:
        if tags is None:
            tags = tuple(t.__name__ for t in __type.__constraints__)
        if not all(isinstance(tag, str) for tag in tags):
            raise ValueError(f"{tags=} are not valid")
        if len(set(tags)) != len(tags):
            raise ValueError(f"{tags=} are not unique")
        return tuple(zip(tags, __type.__constraints__, strict=True))
    elif __type.__bound__:
        return ((None, __type.__bound__),)
    else:
        return ()


F = TypeVar("F", type[Scalar], type[Array], type[Struct], type[Wrapper], TypeVar)

### Data Type


class DataType(Generic[F]):

    _members: ClassVar[dict[FieldSchema, "DataType"]] = {}
    cls_wrapper_type: ClassVar
    schema: F

    def __new__(cls, __type):
        if cls.is_valid_schema(__type):
            if __type in cls._members:
                return cls._members[__type]
            self = super().__new__(cls)
            cls.__init__(self, __type)
            cls._members[__type] = self
            return self
        else:
            valid_class = cls.find_valid_cls(__type)
            return valid_class(__type)

    @classmethod
    def _generate_cls(cls):
        yield cls
        for scls in cls.__subclasses__():
            yield from scls._generate_cls()

    @classmethod
    def _generate_valid_cls(cls, __type: FieldSchema):
        if cls.is_valid_schema(__type):
            yield cls
        for scls in cls.__subclasses__():
            yield from scls._generate_valid_cls(__type)

    @classmethod
    def find_valid_cls(cls, __type):
        valid_classes = list(DataType._generate_valid_cls(__type))
        if not valid_classes:
            raise ValueError(f"{__type=} is not a valid schema")
        [valid_class] = valid_classes
        return valid_class

    @classmethod
    def is_valid_schema(cls, __type, /) -> TypeGuard[F]:
        if _utils.is_optional(__type):
            raise ValueError(f"{__type=} is optional")
        try:
            wrapper_type = cls.cls_wrapper_type
        except AttributeError:
            return False
        wrapper = get_wrapper(__type)
        return issubclass(wrapper, wrapper_type) and all(
            cls.is_valid_field(t) for t in cls.get_fields(__type)
        )

    @classmethod
    def is_any_schema(cls, __type) -> bool:
        # return any(scls.is_valid_schema(__type) for scls in cls._subclasses())
        try:
            cls.find_valid_cls(__type)
            return True
        except ValueError:
            return False

    @classmethod
    def _subclasses(cls) -> Generator[type["DataType"], None, None]:
        return (
            scls
            for scls in _utils.get_subclasses(DataType)
            if "wrapper_type" in scls.__dict__
        )

    @cached_property
    def wrapper(self):
        return get_wrapper(self.schema)

    def __init__(self, __type):
        self.schema = __type

    def __hash__(self):
        return hash(self.schema)

    def __eq__(self, other):
        return isinstance(other, type(self)) and (self.schema == other.schema)

    def __ge__(self, other) -> bool:
        """Check if values of other data type is accepted.

        :param other: other data type
        :type other: DataType
        :return: True is other is accepted by this type.
        :rtype: bool
        """
        if not isinstance(other, DataType):
            return False
        if self == other:
            return True
        if isinstance(self.schema, TypeVar):
            return any(f.data_type.__ge__(other) for f in self.fields)
        if isinstance(other.schema, TypeVar):
            return all(self.__ge__(f.data_type) for f in other.fields)
        if not issubclass(other.wrapper, self.wrapper):
            return False
        if not self.fields:
            return issubclass(other.wrapper, self.wrapper)
        return self.fields.__ge__(other.fields)

    @cached_property
    def fields(self) -> "Fields":
        fields = self.get_fields(self.schema)
        return Fields([Field(name, schema, self.wrapper) for name, schema in fields])

    def substitutions(self, other_fields: "Fields"):
        try:
            type_vars = _utils.get_parameter_substitutions(self.schema)  # type:ignore
        except AttributeError:
            return ()

        args = []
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

    @classmethod
    def get_fields(cls, __type: F) -> tuple[tuple[str, FieldSchema], ...]:
        return ()

    @classmethod
    def is_valid_field(cls, __field) -> TypeGuard[tuple[Optional[str], FieldSchema]]:
        if not (isinstance(__field, tuple) and len(__field) == 2):
            return False
        name, __type = __field
        if not ((name is None) or isinstance(name, str)):
            raise ValueError(f"{name=} is not valid")
        required: FieldSchema = _utils.as_required(__type)
        return cls.is_any_schema(required)


class ScalarType(DataType[type[Scalar]]):

    cls_wrapper_type: ClassVar = Scalar

    @classmethod
    def is_valid_schema(cls, __type, /) -> TypeGuard[type[Scalar]]:
        return (not isinstance(__type, TypeVar)) and super().is_valid_schema(__type)


class ArrayType(DataType[type[Array]]):

    cls_wrapper_type = Array

    @classmethod
    def is_valid_schema(cls, __type) -> TypeGuard[type[Array]]:
        return (not isinstance(__type, TypeVar)) and super().is_valid_schema(__type)

    @classmethod
    def get_fields(cls, __type):
        # args = _utils.get_parameter_substitutions(__type).values()
        args = get_args(__type)
        return ((None, *args),) if args else ()

    @classmethod
    def is_valid_field(cls, __field) -> TypeGuard[tuple[None, FieldSchema]]:
        if super().is_valid_field(__field):
            name, __type = __field
            return (name is None) and (not _utils.is_optional(__type))
        return False


class StructType(DataType[type[Struct]]):
    cls_wrapper_type = Struct

    @classmethod
    def is_valid_schema(cls, __type) -> TypeGuard[type[Struct]]:
        return (not isinstance(__type, TypeVar)) and super().is_valid_schema(__type)

    @classmethod
    def get_fields(cls, __type):
        struct_fields = tuple(_utils.get_data_fields(__type).items())
        return struct_fields

    @classmethod
    def is_valid_field(cls, __field, /) -> TypeGuard[tuple[str, FieldSchema]]:
        if super().is_valid_field(__field):
            name, _ = __field
            return isinstance(name, str)
        return False


class VariantType(DataType[TypeVar]):

    cls_wrapper_type = Variant

    @classmethod
    def get_fields(cls, __type):
        variant = find_variant(__type)
        tags = variant.get_tags()
        return get_variant_fields(__type, tags)

    @classmethod
    def is_valid_field(cls, __field, /) -> TypeGuard[tuple[str, FieldSchema]]:
        if super().is_valid_field(__field):
            name, __type = __field
            return not _utils.is_optional(__type)
        return False


class OtherType(DataType[type[Wrapper]]):

    cls_wrapper_type = Wrapper

    @classmethod
    def is_valid_schema(cls, __type, /) -> TypeGuard[type[Wrapper]]:
        return (
            (not isinstance(__type, TypeVar))
            and super().is_valid_schema(__type)
            and (__type is Wrapper)
        )


class Field:
    """The datatype of a Wrapper class"""

    schema: FieldSchema
    parent: ParentType

    def __init__(self, name: Optional[str], schema: FieldSchema, parent: ParentType):
        self.name = name
        self.schema = schema
        self.parent = parent

    @cached_property
    def data_type(self) -> DataType:
        return DataType(_utils.as_required(self.schema))

    @cached_property
    def optional(self) -> bool:
        return _utils.is_optional(self.schema)

    @cached_property
    def key(self) -> tuple[str | None, FieldSchema, ParentType]:
        return self.name, self.schema, self.parent

    def __eq__(self, other):
        return isinstance(other, type(self)) and (other.key == self.key)

    def __ge__(self, other: "Field") -> bool:
        return (
            isinstance(other, Field)
            and (other.name == self.name)
            and (other.parent == self.parent)
            and (self.data_type >= other.data_type)
            and (self.optional or (not other.optional))
        )

    def __hash__(self):
        return hash(self.key)


class Fields(list[Field]):

    @cached_property
    def parent(self) -> DataType:
        parents = set(f.parent for f in self)
        if len(parents) > 1:
            raise ValueError(f"Cannot find one parent for multiple {parents = } ")
        [parent] = parents
        schema = parent.get_type_var() if issubclass(parent, Variant) else parent
        data_type = DataType(schema)
        return data_type

    def all_optional(self):
        return all([f.optional for f in self])

    def to_dict(self):
        return {f.name: f.schema for f in self}

    def __ge__(self, other):
        if not isinstance(other, Fields):
            return False
        remaining_fields = copy(self)
        for field in other:
            accepts = [t for t in remaining_fields if t >= field]
            if len(accepts) == 0:
                return False
            remaining_fields.remove(accepts[0])
        return remaining_fields.all_optional()

    def substitution(self, other_fields: "Fields", type_var: TypeVar):
        for field in self:
            for other_field in other_fields:
                if field >= other_field:
                    if _utils.as_required(field.schema) == type_var:
                        yield _utils.as_required(other_field.schema)
                    else:
                        yield from field.data_type.fields.substitution(
                            other_field.data_type.fields, type_var
                        )

    def find_schema(self) -> Generator[ParentSchema, None, None]:
        """Find matching struct or variant type or create new class.

        Generic structure classes are parameterized if substitutions are found.
        If no matching subclass is found.

        :param fields: Fields of the struct or variant. The parent of the fields
            must be either DataType(Struct) or DataType(Variant).
        :type fields: Fields
        :param name: If no matching class is found, a structure or variant will be
            created with this name.
        :type name: str

        Example 1: Find matcing class
        >>> from csml_data.schema import *
        >>> # Define fields and find the matching class:
        >>> fields = Fields([
        ...     DataType(Array[Int], DataType(Struct), "value"),
        ...     DataType(Time, DataType(Struct), "timeStamp")
        ... ])
        >>> assert fields.parent_schema() == NTScalarArray[Int]

        Examle 2:
        >>> # Define fields and create a new class if no matching class is found:
        >>> fields = Fields([
        ...    DataType(Array[Int], DataType(Struct), "a"),
        ...    DataType(Int, DataType(Struct), "b")
        ... ])
        >>> schema = fields.parent_schema('NewStruct')
        >>> assert schema.__name__ == 'NewStruct'
        >>> assert DataType(schema).accepts_fields(fields)
        >>> #assert all(f1.schema == f2.schema for f1,f2 in zip(fields,output_fields))
        """

        if not self:
            raise ValueError(f"Cannot find parent for {self=}")
        if self.parent.fields.__ge__(self):
            args = self.parent.substitutions(self)
            result = self.parent.schema[args] if args else self.parent.schema
            yield result
        else:
            for sub_class in self.parent.wrapper.__subclasses__():
                fields = Fields([Field(f.name, f.schema, sub_class) for f in self])
                with contextlib.suppress(ValueError):
                    yield from fields.find_schema()


def find_schema(
    fields: dict[Optional[str], FieldSchema], wrapper: ParentType = Wrapper
):
    _fields = Fields([Field(n, v, wrapper) for n, v in fields.items()])
    schemas = tuple(_fields.find_schema())
    if schemas:
        return schemas[0]
    else:
        raise ValueError(f"schema not found for {fields=}")


def common_wrapper(__type: FieldSchema):
    if not isinstance(__type, TypeVar):
        origin = _utils.get_origin(__type)
        if not issubclass(origin, Wrapper):
            raise ValueError(f"{__type=} is not a wrapper")
        return __type
    if __type.__bound__:
        return common_wrapper(__type.__bound__)
    mros = tuple(set(common_wrapper(t).mro()) for t in __type.__constraints__)
    mro = set.intersection(*mros)
    super_cls = set(t1 for t1 in mro for t2 in mro if not issubclass(t1, t2))
    base = tuple(mro - super_cls)
    wrappers = tuple(t for t in base if issubclass(t, Wrapper))
    if wrappers:
        [result] = wrappers
        return result
    return None


def type_variant(
    name: str, __type: TypeVar, tags: Optional[tuple[str, ...]] = None, **kwargs
) -> type[Variant]:
    """find or create a subclass of Variant.

    :param name: class name
    :type name: str
    :param __type: type variable
    :type __type: TypeVar
    :param tags: names of variant fields, defaults to None
    :type tags: Optional[tuple[str]]
    :raises ValueError: If class could neither be found nor created.
    :return: An existing or new subclass of Variant.
    :rtype: type[Variant]

    >>> T = TypeVar('T',Array,Scalar)
    >>> AnyOfArrayScalar = type_variant('AnyOfArrayScalar',T)

    """
    try:
        variant = find_variant(__type)
    except ValueError as err:
        fields = get_variant_fields(__type, tags)
        if not all(VariantType.is_valid_field(f) for f in fields):
            raise ValueError(f"{fields=} are not valid") from err
        wrapper = common_wrapper(__type)
        new_variant_type: type[Variant] = type(
            name,
            (Variant, wrapper),
            dict(__slots__=(), _type_var=__type, _type_var_tags=tags),
        )
        return new_variant_type
    else:
        if not issubclass(variant, Variant):
            raise ValueError(
                f"{variant=} exist but is not subclass of {Variant.__name__}"
            )
        if name != variant.__name__:
            raise ValueError(f"{variant=} exist but has conflicting name")
        if (tags is not None) and (tuple(dict(VariantType.get_fields(__type))) != tags):
            raise ValueError(f"{variant=} exist but has conflicting tags")
        return variant


def type_struct(name: str, fields: dict[str, FieldSchema], **kwargs) -> type[Struct]:
    """find or create a subclass of Variant.

    :param name: class name
    :type name: str
    :param fields: field types
    :type fields: dict[str, FieldSchema]
    :raises ValueError: If class could neither be found nor created.
    :return: An existing or new subclass of Struct.
    :rtype: type[Struct]

    >>> MyStruct = type_struct('MyStruct',fields={a:Array,s:Scalar})

    """

    try:
        struct = find_schema(fields, Struct)  # type: ignore
    except ValueError as err:
        if not all(StructType.is_valid_field(f) for f in fields.items()):
            raise ValueError(f"{fields=} are not valid") from err
        new_struct_type: type[Struct] = type(
            name, (Struct,), dict(__annotations__=fields, **kwargs)
        )
        return new_struct_type
    else:
        if name != struct.__name__:
            raise ValueError(f"{struct=} exist but has conflicting name")
    return struct
