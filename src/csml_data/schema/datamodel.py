"""The data model."""

from collections.abc import Sequence
from typing import (
    Any,
    ClassVar,
    Generic,
    Optional,
    TypeVar,
    get_origin,
)

from csml_data.schema import _utils


class DataWrapper:
    """Base wrapper class for data.

    :param __data: The data to be wrapped.
    :type __data: Any

    Example:

    >>> DataWrapper(0.78)
    DataWrapper(0.78)
    >>> assert DataWrapper('a').unwrap() == 'a'
    """

    __slots__ = ("__data",)

    def __init__(self, __data):
        self.__data = __data

    def unwrap(self):
        """Get the wrapped data"""
        return self.__data

    def __bool__(self):
        return bool(self.__data)

    def __repr__(self):
        return f"{self.__class__.__name__}({self.unwrap()})"

    def __eq__(self, other):
        return type(other) is type(self) and other.unwrap() == self.unwrap()

    def __hash__(self):
        return hash(self.unwrap())


DataWrapperT = TypeVar("DataWrapperT", bound=DataWrapper)


class ScalarBase(DataWrapper):
    """Base class for individual data."""  # pylint: disable=too-few-public-methods


ScalarBaseT = TypeVar("ScalarBaseT", bound=ScalarBase)


class Scalar(ScalarBase):  # pylint: disable=too-few-public-methods
    """Base class for basic scalar data."""

    __slots__ = ()


class Array(DataWrapper, Sequence[ScalarBaseT], Generic[ScalarBaseT]):
    """Data wrapper for Sequences of items.

    Example:

    >>> from csml_data.schema.normative_types import String
    >>> ArrayString = Array[String]
    >>> arr = ArrayString(['a', 'b', 'c'])
    >>> arr
    Array(['a', 'b', 'c'])
    >>> assert len(arr) == 3
    >>> assert arr[1] == 'b'
    """

    __slots__ = ()

    def __getitem__(self, key):
        return self.unwrap().__getitem__(key)

    def __len__(self) -> int:
        return self.unwrap().__len__()


class Variant(DataWrapper):
    """Wrapper class for unions types."""

    __slots__ = ()
    _type_var: ClassVar[TypeVar] = DataWrapperT
    _type_var_tags: ClassVar[Optional[tuple[str, ...]]] = None

    @classmethod
    def get_type_var(cls):
        """Return typevar for the class.

        Returns:
            TypeVar: The constrained typevar associated with this class.
        """
        return cls._type_var

    @classmethod
    def get_tags(cls):
        """Return the name tags.

        Returns:
            Optional[tuple[str, ...]]: Name tags for constraints.
        """
        return cls._type_var_tags


class _StructField:
    """Descriptor for data fields of Struct"""

    name: str
    owner: type["Struct"]

    def __init__(self, schema, default):
        self.schema = schema
        self.default = default

    def __set_name__(self, owner, name: str):
        self.name = name
        self.owner = owner

    def is_optional(self) -> bool:
        """Check whether field is optional.

        Returns:
            bool: True if the field is optional, False otherwise.
        """
        return _utils.is_optional(self.schema)

    def __get__(self, obj, objtype=None):
        try:
            result = obj.unwrap()[self.name]
            return result
        except KeyError as err:
            if self.is_optional():
                return self.default
            raise err


class _StructMetaclass(type):
    """Metaclass for Struct class."""

    def __new__(
        mcs, clsname: str, bases: tuple, namespace: dict[str, Any], *args, **kwargs
    ):
        annotations = dict(
            ((k, v) for base in bases for k, v in _utils.get_type_hints(base).items()),
            **namespace.get("__annotations__", {}),
        )
        namespace["__slots__"] = ()
        for name, type_ in annotations.items():
            if get_origin(type_) is ClassVar:
                continue
            try:
                default = namespace[name]
            except KeyError:
                default = None
            namespace[name] = _StructField(type_, default)
        obj = super().__new__(mcs, clsname, bases, namespace, *args, **kwargs)
        return obj


class Struct(ScalarBase, metaclass=_StructMetaclass):  # pylint: disable=too-few-public-methods
    """Base wrapper for structured data.

    Example:

    >>> T = TypeVar('T', bound=Scalar)
    >>> class AnyScalar(Variant,Scalar):
    ...     _type_var=T
    >>> class Example(Struct,Generic[T]):
    ...    '''My Super nice documentation.
    ...    '''
    ...    value: T
    ...    index: Scalar

    >>> type_ = Example[Scalar]
    >>> my_data = type_({'value':AnyScalar(7), 'index':Scalar(0)})
    >>> my_data.value
    AnyScalar(7)
    >>> my_data.index
    Scalar(0)
    """


if __name__ == "__main__":
    import doctest

    doctest.testmod()
