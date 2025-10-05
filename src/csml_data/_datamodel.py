import types
from collections.abc import Sequence
from functools import cached_property
from typing import (
    Any,
    ClassVar,
    Generic,
    Optional,
    TypeVar,
    get_args,
    get_origin,
    overload,
)

from csml_data import _utils


class Wrapper:
    """Base Wrapper class.

    :param __data: The data to be wrapped.
    :type __data: Any

    Example:
    >>> Wrapper(0.78)
    Wrapper(0.78)
    >>> assert Wrapper('a').get_data() == 'a'
    """

    __slots__ = ("__data",)

    def __init__(self, __data: Any):
        self.__data = __data

    def get_data(self):
        """Get the wrapped data"""
        return self.__data

    def __repr__(self):
        return f"{self.__class__.__name__}({self.get_data()})"

    def __eq__(self, other):
        if isinstance(other, type(self)):
            return other.get_data() == self.get_data()
        return False

    def __hash__(self):
        return hash(self.get_data())


AnyWrapper = TypeVar("AnyWrapper", bound=Wrapper)

Schema = type["Basic"] | type["Array"] | type["Struct"] | type["Variant"] | TypeVar


class Basic(Wrapper):
    """Base class for basic scalar data.

    Example:
    >>> class Int(Basic, key = 'i'): pass
    >>> import numpy as np
    >>> value = np.dtype(Int.key).type(2.01)
    >>> assert Int(value) == Int(2)
    >>> assert type(value) is np.int32
    """

    __slots__ = ()

    def __init_subclass__(cls, key: str):
        cls.key = key
        cls.__slots__ = ()

    key: ClassVar[str] = "v"


class Array(Wrapper, Sequence[AnyWrapper], Generic[AnyWrapper]):
    """Data wrapper for Sequence.

    Example:
    >>> type_ = Array[Basic]
    >>> arr = type_(['a', 'b', 'c'])
    >>> arr
    Array(['a', 'b', 'c'])
    >>> assert len(arr) == 3
    >>> assert arr[1] == 'b'
    """

    __slots__ = ()

    def __getitem__(self, __key):
        return self.get_data().__getitem__(__key)

    def __len__(self) -> int:
        return self.get_data().__len__()


class Variant(Wrapper):
    """Data wrapper for variant or tagged unions types.

    Example:
    >>> T = TypeVar('T',int,str)
    >>> class VariantT(Variant,type_var = T, tags = ('a','b')): pass
    >>> assert VariantT.fields == {'a': int, 'b': str}
    >>> assert VariantT.type_var is T
    """

    __slots__ = ()

    def __init_subclass__(
        cls, type_var: TypeVar, tags: Optional[tuple[str, ...]] = None
    ):
        cls.type_var = type_var
        if tags is None:
            tags = tuple(t.__name__ for t in type_var.__constraints__)
        items = zip(tags, cls.type_var.__constraints__, strict=True)
        cls.fields = dict(list(items))
        cls.__slots__ = ()
        # return super().__init_subclass__()

    # key: ClassVar[str] = "structure"
    type_var: ClassVar[TypeVar]
    fields: ClassVar[dict[str, Schema]]


def type_var2wrapper(__type: TypeVar, /) -> type[Wrapper]:
    """get variant from type variable.

    :param __type: type variable
    :type __type: TypeVar
    :return: a subclass of Variant type.
    :rtype: type[Variant]

    >>> T1 = TypeVar('T1',int,str)
    >>> class VariantT1(Variant,type_var=T1, tags = ('a','b')): pass
    >>> assert type_var2wrapper(T1) is VariantT1

    >>> T2 = TypeVar('T2',int,str)
    >>> VariantT2 = type_var2wrapper(T2)
    >>> assert issubclass(VariantT2,Variant)
    >>> assert VariantT2 is not VariantT1
    >>> assert VariantT2.type_var is T2
    >>> assert VariantT2.fields == {'int':int, 'str':str}

    >>> T3 = TypeVar('T3', bound = int)
    >>> assert type_var2wrapper(T3) is int
    """
    if __type.__constraints__:
        for subclass in _utils.get_subclasses(Variant):
            assert issubclass(subclass, Variant)
            if subclass.type_var is __type:
                return subclass
        # raise ValueError(f"{__type} not found in Variant Subclasses")
        subclass = types.new_class(
            Variant.__name__ + __type.__name__, (Variant,), dict(type_var=__type)
        )
        return subclass
    if __type.__bound__:
        return __type.__bound__
    return Wrapper


def get_wrapper(__type: Schema, /) -> type[Wrapper]:
    """Get wrapper class from a parameterized type.

    :param __type: The type
    :type __type: Schema
    :return: Non-parameterized Wrapper class.

    Examples:
    >>> from typing import Optional
    >>> assert get_wrapper(Array[Basic]) == Array[Basic]
    >>> assert get_wrapper(Optional[Array[Basic]]) == Array[Basic]
    >>> assert get_wrapper(TypeVar('T', bound = Array)) == Array
    """
    if isinstance(__type, TypeVar):
        return type_var2wrapper(__type)
    if _utils.is_optional(__type):
        return get_wrapper(_utils.as_required(__type))
    return __type


class _OptionalStructField:
    """Descriptor for optional data fields of Struct"""

    def __init__(self, wrapper: type[Wrapper] | TypeVar):
        self.wrapper = wrapper

    def __set_name__(self, owner, name: str):
        self.name = name

    @overload
    def __get__(self, obj: None, objtype=None) -> type[Wrapper]: ...
    @overload
    def __get__(self, obj: Wrapper, objtype=None) -> Wrapper | None: ...
    def __get__(self, obj, objtype=None):
        if obj is None:
            return self.wrapper
        try:
            result = self.wrapper(obj.get_data()[self.name])
            return result
        except KeyError:
            return None


class _RequiredStructField(_OptionalStructField):
    """Descriptor for data fields of Struct"""

    @overload
    def __get__(self, obj: None, objtype=None) -> type[Wrapper]: ...
    @overload
    def __get__(self, obj: Wrapper, objtype=None) -> Wrapper: ...

    def __get__(self, obj, objtype=None):
        result = super().__get__(obj)
        if result is None:
            raise AttributeError()
        else:
            return result


class _StructMetaclass(type):
    """Metaclass for Struct class."""

    def __new__(cls, clsname: str, bases: tuple, namespace: dict[str, Any]):
        annotations = dict(
            ((k, v) for base in bases for k, v in _utils.get_type_hints(base).items()),
            **namespace.get("__annotations__", {}),
        )
        namespace["__slots__"] = ()
        for name, type_ in annotations.items():
            if get_origin(type_) is ClassVar:
                continue
            if _utils.is_optional(type_):
                field = _OptionalStructField
            else:
                field = _RequiredStructField
            wrapper = get_wrapper(type_)
            namespace[name] = field(wrapper)
        obj = super().__new__(cls, clsname, bases, namespace)
        return obj


class Struct(Wrapper, metaclass=_StructMetaclass):
    """Base wrapper for structured data.

    Example:
    >>> T = TypeVar('T', bound=Basic)
    >>> class Example(Struct,Generic[T]):
    ...    '''My Super nice documentation.
    ...    '''
    ...    value: T
    ...    index: Basic

    >>> type_ = Example[Basic]
    >>> my_data = type_({'value':7, 'index':0})
    >>> my_data.value
    Basic(7)
    >>> my_data.index
    Basic(0)
    """

    # key: ClassVar[str] = "structure"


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
        if not issubclass(origin, Wrapper):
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

        >>> class UInt(Basic,key='I'): pass
        >>> DataType(Array).is_any()
        True
        >>> DataType(Array[UInt]).is_any()
        False
        >>> DataType(UInt).is_any()
        False
        """
        return self.wrapper in (Wrapper, Struct, Array, Basic, Variant)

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

    #    def is_struct_array(self) -> bool:
    #        return self.is_array() and self.fields[0].is_struct()

    def is_optional(self) -> bool:
        return _utils.is_optional(self.schema)

    @property
    def key(self):
        return (self.schema, self.parent, self.name)

    @property
    def schema(self) -> Schema:
        return self._schema

    @property
    def wrapper(self) -> type[Wrapper]:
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
        type_ = f"{self.wrapper.__name__}{args}"
        if self.is_optional():
            type_ = f"Optional[{type_}]"
        if self.name is not None:
            type_ = f"{self.name}: {type_}"
        return type_

    def __str__(self):
        return self.string

    def __repr__(self):
        return f"{self.__class__.__name__}({self.string})"
        # return str(self)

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

    def accepts_fields(self, other_fields: Sequence["DataType"]):
        if len(other_fields) == 0:
            return self.is_any() or self.is_basic()

        remaining_fields = [t for t in self.fields]
        for other_field in other_fields:
            other_field_accepted_by = [t for t in remaining_fields if t >= other_field]
            if len(other_field_accepted_by) != 1:
                return False
            remaining_fields.remove(other_field_accepted_by[0])

        return len(remaining_fields) == 0 or (
            all(t.is_optional() for t in remaining_fields)
        )

    def __hash__(self):
        return hash(self.key)

    @cached_property
    def origin(self) -> "DataType":
        origin = get_origin(self.wrapper)
        if origin:
            return self.__class__(
                origin,
                parent=self.parent,
                name=self.name,
            )
        else:
            return self

    @cached_property
    def fields(self) -> tuple["DataType", ...]:
        if self.is_struct():
            struct_fields = _utils.get_data_fields(self.wrapper)
            fields = tuple(
                self.__class__(schema, self, name)
                for name, schema in struct_fields.items()
            )
            return fields

        if self.is_variant():
            wrapper = self.origin.wrapper
            assert issubclass(wrapper, Variant)
            variant_fields = wrapper.fields
            fields = tuple(
                self.__class__(schema, self, name)
                for name, schema in variant_fields.items()
            )
            return fields

        if self.is_array():
            args = get_args(self.wrapper)
            if args:
                [arg] = args
                field = DataType(arg, self.origin, None)
                return (field,)
            else:
                return ()
        return ()

    @cached_property
    def doc(self):
        return self.origin.wrapper.__doc__

    def _substitution(self, other_fields: tuple["DataType", ...], type_var: TypeVar):
        for field in self.fields:
            for other_field in other_fields:
                if field >= other_field:
                    if field.schema == type_var:
                        yield other_field.schema
                    else:
                        yield from field._substitution(other_field.fields, type_var)

    def substitutions(self, other_fields: tuple["DataType", ...]):
        try:
            type_vars = _utils.get_parameter_substitutions(self.schema)  # type:ignore
        except AttributeError:
            return ()

        args = []
        for t, a in type_vars.items():
            s = set(self._substitution(other_fields, t))
            if len(s) > 1:
                s.remove(t)
            if len(s) == 0:
                s.add(t)
            if len(s) > 1:
                raise ValueError(f"{other_fields=} are not valid")
            [arg] = s
            if (t == a) or (arg == a):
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


def get_schema_from_fields(
    fields: tuple[DataType, ...],
) -> type[Struct] | type[Variant]:
    """Find matching struct types.

    Generic structure classes are parameterized if substitutions are found.
    If no matching subclass is found.

    Example:
    >>> T = TypeVar('T', Basic, Array)
    >>> class Example(Struct, Generic[T]):
    ...     value: Array[T]
    ...     index: Basic

    >>> fields = (
    ...     DataType(Array[Basic], DataType(Struct), "value"),
    ...     DataType(Basic, DataType(Struct), "index")
    ... )
    >>> schema = get_schema_from_fields(fields)
    >>> assert schema == Example[Basic]
    """

    # check parent
    parents = set([f.parent for f in fields])
    if len(parents) != 1:
        raise ValueError("fields do not have the same parent")
    [other] = parents
    assert isinstance(other, DataType)
    assert other.is_any()

    result = []
    for subclass in _utils.get_subclasses(other.origin.wrapper):
        data_type = DataType(subclass, None, None)
        if not data_type.accepts_fields(fields):
            continue

        args = data_type.substitutions(fields)
        if args:
            subclass = subclass[args]  # type: ignore
        result.append(subclass)

    if len(result) == 1:
        [schema] = result
    elif len(result) == 0:
        raise ValueError(f"Could not find a structure for {fields=}")
    else:
        raise ValueError(f"Could not find a unique structure for {fields=}")
    return schema


def _struct_type(name: str, fields: dict[str, Schema]):
    namespace = dict(__annotations__=fields)
    return _StructMetaclass(name, (Struct,), namespace)


if __name__ == "__main__":
    import doctest

    doctest.testmod()
