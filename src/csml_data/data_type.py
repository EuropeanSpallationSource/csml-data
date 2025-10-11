import types
from copy import copy
from functools import cached_property
from typing import ClassVar, Optional, TypeVar, get_args, get_origin

from csml_data import _utils
from csml_data._datamodel import (
    Array,
    Basic,
    Schema,
    Struct,
    Variant,
    Wrapper,
    WrapperBase,
    get_required_origin,
    get_subclass_schemas,
    get_wrapper,
)


class DataType:
    """The datatype of a Wrapper class"""

    _members: ClassVar[
        dict[tuple[Schema, Optional["DataType"], Optional[str]], "DataType"]
    ] = {}

    def __new__(
        cls,
        schema: Schema,
        parent: Optional["DataType"] = None,
        name: Optional[str] = None,
    ) -> "DataType":
        args = (schema, parent, name)
        if args in cls._members:
            return cls._members[args]
        else:
            cls._validate(*args)
            self = super().__new__(cls)
            cls.__init__(self, *args)
            cls._members[args] = self
            return self

    def __init__(
        self,
        schema: Schema,
        parent: Optional["DataType"] = None,
        name: Optional[str] = None,
    ):
        self._schema = schema
        self._name = name
        self._parent = parent

    @classmethod
    def _validate_schema(cls, schema: Schema):
        wrapper = get_wrapper(schema)
        origin = get_origin(wrapper) or wrapper
        if issubclass(origin, Array):
            args = get_args(wrapper)
            if len(args) > 1:
                raise ValueError(f"{schema=} is not valid.")
        if not issubclass(origin, WrapperBase):
            raise ValueError(f"{schema=} is not valid.")

    @classmethod
    def _validate_parent(cls, parent: Optional["DataType"]):
        if not (
            parent is None
            or (
                isinstance(parent, cls)
                and (parent.is_array() or parent.is_struct() or parent.is_variant())
            )
        ):
            raise ValueError(f"{parent=} is not valid")

    @classmethod
    def _validate_name(cls, name: Optional[str], parent: Optional["DataType"]):
        if not ((name is None) or (isinstance(name, str) and (len(name) > 0))):
            raise ValueError(f"{name=} is not valid")
        if parent is None:
            if name is not None:
                raise ValueError(f"{name=} is not valid")
        else:
            if (parent.is_struct() or parent.is_variant()) == (name is None):
                raise ValueError(f"{name=} is not valid")

    @classmethod
    def _validate(
        cls,
        schema: Schema,
        parent: Optional["DataType"] = None,
        name: str | None = None,
    ):
        """Check that input data is valid

        :param schema: the schema
        :type schema: Schema
        :param parent: parent data type, defaults to None
        :type parent: Optional[DataType], optional
        :param name: field name, if any, defaults to None
        :type name: str | None, optional
        :raises ValueError: if schema is not valid
        :raises ValueError: if parent is not valid
        :raises ValueError: if name is not valie
        """
        cls._validate_schema(schema)
        cls._validate_parent(parent)
        cls._validate_name(name, parent)
        if _utils.is_optional(schema) and (parent is None or (not parent.is_struct())):
            raise ValueError(f"optional in {schema=} is not valid")

    def is_any(self) -> bool:
        """Check if datatype represents any wrapper, structure, array, basic or variant.

        :return: True if self.wrapper in (Wrapper,Struct Array, Basic, Variant).
        False otherwise.
        :rtype: bool

        >>> from csml_data.schema import UInt,AnyStruct
        >>> DataType(Array).is_any()
        True
        >>> DataType(Array[UInt]).is_any()
        False
        >>> DataType(UInt).is_any()
        False
        >>> DataType(AnyStruct.type_var).is_any()
        True
        """
        if self.wrapper in (Wrapper, Struct, Array, Basic, Variant):
            return True
        wrapper = self.origin.wrapper
        if issubclass(wrapper, Variant):
            return wrapper.is_any()
        return False

    def is_array(self) -> bool:
        return issubclass(self.origin.wrapper, Array)

    def is_struct(self) -> bool:
        return issubclass(self.origin.wrapper, Struct)

    def is_basic(self) -> bool:
        return issubclass(self.origin.wrapper, Basic)

    def is_variant(self) -> bool:
        return issubclass(self.origin.wrapper, Variant)

    def is_struct_field(self) -> bool:
        return (self.parent is not None) and self.parent.is_struct()

    def is_variant_field(self) -> bool:
        return (self.parent is not None) and self.parent.is_variant()

    def is_array_field(self) -> bool:
        return (self.parent is not None) and self.parent.is_array()

    def is_orphan_struct_field(self) -> bool:
        return (
            (self.parent is not None)
            and self.parent.is_struct()
            and self.parent.is_any()
        )

    def is_orphan_variant_field(self) -> bool:
        return (
            (self.parent is not None)
            and self.parent.is_variant()
            and self.parent.is_any()
        )

    def is_optional(self) -> bool:
        return _utils.is_optional(self.schema)

    @property
    def key(self):
        return (self.schema, self.parent, self.name)

    @property
    def schema(self) -> Schema:
        return self._schema

    @property
    def wrapper(self) -> type[WrapperBase]:
        wrapper = get_wrapper(self.schema)
        return wrapper

    @property
    def as_required(self) -> "DataType":
        """Returns a data type that is not optional.

        >>> parent = DataType(Struct)
        >>> optional_data_type = DataType(Optional[Basic],parent,'field')
        >>> required_data_type = DataType(Basic,parent,'field')
        >>> assert optional_data_type.as_required == required_data_type
        >>> assert required_data_type.as_required is required_data_type
        """
        if self.is_optional():
            return DataType(_utils.as_required(self.schema), self.parent, self.name)
        return self

    @property
    def parent(self) -> Optional["DataType"]:
        return self._parent

    @property
    def name(self) -> str | None:
        return self._name

    @cached_property
    def string(self):
        if self.args:
            args = ", ".join(a.string for a in self.args)
            args = f"[{args}]"
        else:
            args = ""
        if self.is_variant():
            type_ = f"{self.wrapper.type_var}"
        else:
            type_ = f"{self.wrapper.__name__}{args}"

        if self.is_optional():
            type_ = f"Optional[{type_}]"
        return type_

    def __str__(self):
        return self.string

    def __repr__(self):
        parts = [self.string]
        if self.parent is not None:
            parts.append(repr(self.parent))
        if self.name is not None:
            parts.append(self.name)
        str = ", ".join(parts)
        return f"{self.__class__.__name__}({str})"

    def __eq__(self, other):
        if isinstance(other, type(self)):
            return other.key == self.key
        return False

    def __ge__(self, other: "DataType") -> bool:
        """Check if values of other data type is accepted by this class.

        :param other: other data type
        :type other: DataType
        :return: True is other is instance of class.
        :rtype: bool
        """
        if not isinstance(other, DataType):
            return False
        if self.key == other.key:
            return True
        if (
            self.is_variant_field()
            and other.is_variant_field()
            and (self.name != other.name)
        ):
            return False

        if self.is_struct_field():
            if not other.is_struct_field():
                return False
            if self.name != other.name:
                return False
            if not (self.is_optional() or (not other.is_optional())):
                return False
        if self.is_array_field() and (not other.is_array_field()):
            return False
        if self.is_variant() and any(f >= other for f in self.fields):
            return True
        if self.fields:
            return (
                other.origin.wrapper is self.origin.wrapper
            ) and self.accepts_fields(other.fields)
        else:
            return issubclass(other.origin.wrapper, self.origin.wrapper)

    def accepts_fields(self, other_fields: "Fields"):
        if not other_fields:
            return self.is_any() or self.is_basic()
        return self.fields.accept(other_fields)

    def __hash__(self):
        return hash(self.key)

    @cached_property
    def origin(self) -> "DataType":
        """The datatype of the non-parameterized schema.

        >>> assert DataType(Int).origin is DataType(Int)
        >>> assert DataType(Optional[Array[Struct]]).origin is DataType(Array)
        >>> assert DataType(Oprional[W]).origin is DataType(W)
        """
        required_schema = _utils.as_required(self.schema)
        origin = get_origin(required_schema) or required_schema
        return self.__class__(
            origin,
            parent=self.parent,
            name=self.name,
        )

    @cached_property
    def fields(self) -> "Fields":
        if self.is_array():
            args = get_args(self.wrapper)
            if args:
                [arg] = args
                field = DataType(arg, self.origin)
                return Fields([field])
            else:
                return Fields()

        if self.is_struct():
            fields = _utils.get_data_fields(self.wrapper)
            data_type_fields = [
                self.__class__(schema, self, name) for name, schema in fields.items()
            ]
            return Fields(data_type_fields)

        if self.is_variant():
            wrapper = self.origin.wrapper
            assert issubclass(wrapper, Variant)
            variant_fields = wrapper.fields
            data_type_fields = [
                self.__class__(schema, self, name)
                for name, schema in variant_fields.items()
            ]
            return Fields(data_type_fields)

        return Fields()

    @cached_property
    def doc(self):
        return self.origin.wrapper.__doc__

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

    @cached_property
    def args(self):
        return tuple(DataType(arg) for arg in get_args(self.wrapper))


class Fields(list[DataType]):

    def all_orphan_struct_fields(self):
        return all([f.is_orphan_struct_field() for f in self])

    def all_orphan_variant_fields(self):
        return all([f.is_orphan_variant_field() for f in self])

    def all_struct_fields(self):
        return all([f.is_struct_field() for f in self])

    def all_variant_fields(self):
        return all([f.is_variant_field() for f in self])

    def all_optional(self):
        return all([f.is_optional() for f in self])

    def is_array_field(self):
        if len(self) != 1:
            return False
        [field] = self
        return field.parent.is_array()

    def to_dict(self):
        return {f.name: f.schema for f in self}

    def accept(self, other: "Fields"):
        remaining_fields = copy(self)
        for field in other:
            accepts = [t for t in remaining_fields if t >= field]
            if len(accepts) != 1:
                return False
            remaining_fields.remove(accepts[0])
        return remaining_fields.all_optional()

    def substitution(self, other_fields: "Fields", type_var: TypeVar):
        for data_type in self:
            for other_data_type in other_fields:
                if data_type >= other_data_type:
                    schema = get_required_origin(data_type.schema)
                    if isinstance(schema, TypeVar) and (schema == type_var):
                        yield other_data_type.as_required.schema
                    else:
                        yield from data_type.fields.substitution(
                            other_data_type.fields, type_var
                        )

    def _find_schemas(self) -> list[type[Struct]] | list[TypeVar]:
        parent: type[Struct] | TypeVar
        if not self:
            raise ValueError(f"Cannot find parant for {self=}")

        if self.all_orphan_struct_fields():
            parent = Struct
        elif self.all_orphan_variant_fields():
            parent = Variant.type_var
        else:
            raise ValueError(f"Inconsistent or incorrect parents for {self=}")

        subclasses = get_subclass_schemas(parent)
        result: list[type[Struct]] | list[TypeVar] = []
        for subclass in subclasses:
            data_type = DataType(subclass)
            if not data_type.accepts_fields(self):
                continue
            args = data_type.substitutions(self)
            if args:
                subclass = subclass[args]  # type: ignore
            result.append(subclass)
        return result

    def parent_schema(self, name: Optional[str] = None) -> type[Struct] | TypeVar:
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
        subclasses = self._find_schemas()
        if subclasses:
            schema = subclasses[0]
            schema_name = get_required_origin(schema).__name__
            if name in (None, schema_name):
                return schema
            raise ValueError(f"Name conflict: {schema_name} =! {name} already exist")

        fields = self.to_dict()
        if name and self.all_orphan_struct_fields():
            namespace = dict(__annotations__=fields)
            subclass = type(name, (Struct,), namespace)
            return subclass
        if name and self.all_orphan_variant_fields():
            T = TypeVar("T", *fields.values())  # type: ignore
            parameters = dict(type_var=T, tags=tuple(fields))
            subclass = types.new_class(name, (Variant,), parameters)
            return subclass
        raise ValueError(f"Could not find a structure for {fields=}")


def get_struct_type(
    fields: dict[str, Schema], name: Optional[str] = None
) -> type[Struct]:
    fields_ = Fields(DataType(f, DataType(Struct), n) for n, f in fields.items())
    result = Fields.parent_schema(fields_, name)
    assert not isinstance(result, TypeVar)
    return result


if __name__ == "__main__":
    import doctest

    doctest.testmod()
