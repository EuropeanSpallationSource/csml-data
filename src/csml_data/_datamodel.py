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

    def __init__(self, __data):
        self.__data = __data

    def get_data(self):
        """Get the wrapped data"""
        return self.__data

    def __bool__(self):
        return bool(self.__data)

    def __repr__(self):
        return f"{self.__class__.__name__}({self.get_data()})"

    def __eq__(self, other):
        if isinstance(other, type(self)):
            return other.get_data() == self.get_data()
        return False

    def __hash__(self):
        return hash(self.get_data())


WrapperT = TypeVar("WrapperT", bound=Wrapper)


class Item(Wrapper):
    """Base class for individual data."""  # pylint: disable=too-few-public-methods


ItemT = TypeVar("ItemT", bound=Item)


class Scalar(Item):  # pylint: disable=too-few-public-methods
    """Base class for basic scalar data."""

    __slots__ = ()


class Array(Wrapper, Sequence[ItemT], Generic[ItemT]):
    """Data wrapper for Sequences of items.

    Example:
    >>> type_ = Array[Scalar]
    >>> arr = type_(['a', 'b', 'c'])
    >>> arr
    Array(['a', 'b', 'c'])
    >>> assert len(arr) == 3
    >>> assert arr[1] == 'b'
    """

    __slots__ = ()

    def __getitem__(self, key):
        return self.get_data().__getitem__(key)

    def __len__(self) -> int:
        return self.get_data().__len__()


class Variant(Wrapper):
    """Wrapper class for unions types."""

    __slots__ = ()
    _type_var: ClassVar[TypeVar] = WrapperT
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
            result = obj.get_data()[self.name]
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


class Struct(Item, metaclass=_StructMetaclass):  # pylint: disable=too-few-public-methods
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
