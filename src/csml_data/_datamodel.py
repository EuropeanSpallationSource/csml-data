import types
from collections.abc import Sequence
from typing import (
    Any,
    ClassVar,
    Generic,
    Optional,
    TypeVar,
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


if __name__ == "__main__":
    import doctest

    doctest.testmod()
