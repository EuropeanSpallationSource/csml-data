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


class WrapperBase:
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


class Wrapper(WrapperBase):
    """Base class for non Variant Wrapper"""


class Basic(Wrapper):
    """Base class for basic scalar data."""

    __slots__ = ()

    def __init_subclass__(cls, key: str):
        cls.key = key
        cls.__slots__ = ()

    key: ClassVar[str] = "v"


W = TypeVar("W", bound=Wrapper)
Schema = type[Wrapper] | TypeVar


class Variant(WrapperBase):
    """Base class for unions types."""

    __slots__ = ()
    fields: ClassVar[dict[str, Schema]] = {"bound": Wrapper}
    type_var: ClassVar[TypeVar] = W

    def __init_subclass__(cls, type_var: TypeVar, fields: dict[str, Schema]):
        cls.type_var = type_var
        cls.fields = fields
        cls.__slots__ = ()
        # return super().__init_subclass__()

    # key: ClassVar[str] = "structure"

    @classmethod
    def is_any(cls) -> bool:
        bound = cls.type_var.__bound__
        if not bound:
            return not bool(cls.type_var.__constraints__)
        wrapper = get_wrapper(bound)
        return wrapper in (Wrapper, Struct, Array, Basic, Variant)


def get_subclass_schemas(__type: type[WrapperBase] | TypeVar):
    if isinstance(__type, TypeVar):
        variant = type_var2variant(__type)
        yield from get_subclass_schemas(variant)
    elif issubclass(__type, Wrapper):
        yield from _utils.get_subclasses(__type)
    elif issubclass(__type, Variant):
        for s in _utils.get_subclasses(__type):
            assert issubclass(s, Variant)
            yield s.type_var
    elif __type is WrapperBase:
        yield from get_subclass_schemas(Wrapper)
        yield from get_subclass_schemas(Variant)

    else:
        raise ValueError(f"Invalid {__type=}")


def type_var2variant(
    __type: TypeVar,
    fields: Optional[dict[str, Wrapper]] = None,
    name: Optional[str] = None,
) -> type[Variant]:
    """get variant from type variable.

    :param __type: type variable
    :type __type: TypeVar
    :return: a subclass of Variant type.
    :rtype: type[Variant]

    >>> T1 = TypeVar('T1',int,str)
    >>> class VariantT1(Variant,type_var=T1, fields = {'a':int,'b':str}): pass
    >>> assert type_var2variant(T1) is VariantT1

    >>> T2 = TypeVar('T2',int,str)
    >>> VariantT2 = type_var2variant(T2,name='VariantT2')
    >>> assert issubclass(VariantT2,Variant)
    >>> assert VariantT2 is not VariantT1
    >>> assert VariantT2.type_var is T2
    >>> assert VariantT2.fields == {'int':int, 'str':str}
    >>> assert VariantT2.__name__ == 'VariantT2'

    >>> T3 = TypeVar('T3', bound = Basic)
    >>> AnyBasic = type_var2variant(T3, name ='AnyBasic')
    >>> assert AnyBasic.fields == {"bound":Basic}
    >>> assert AnyBasic.__name__ == 'AnyBasic'
    """
    variants = []
    if Variant.type_var is __type:
        variants.append(Variant)
    for subclass in _utils.get_subclasses(Variant):
        assert issubclass(subclass, Variant)
        if subclass.type_var is __type:
            variants.append(subclass)
    if variants:
        [variant] = variants
        if (fields is not None) and (
            tuple(variant.fields.items()) != tuple(fields.items())
        ):
            raise ValueError(f"{variant=} exist but has conflicting fields")
        if (name is not None) and (variant.__name__ != name):
            raise ValueError(f"{variant=} exist but has conflicting name")

        return variant
    if name is None:
        raise ValueError(f"Variant for {__type=} could not be found.")
    if fields is None:
        if __type.__bound__:
            fields = {"bound": __type.__bound__}
        elif __type.__constraints__:
            fields = {t.__name__: t for t in __type.__constraints__}
        else:
            fields = {}
    else:
        if tuple(fields.values()) != tuple(__type.__constraints__):
            raise ValueError(f"{fields=} does not match {__type.__constraints__=}")
    new_variant: type[Variant] = types.new_class(
        name,
        (Variant,),
        dict(type_var=__type, fields=fields),
    )
    return new_variant


def get_required_origin(__type: Schema, /) -> type[Wrapper] | TypeVar:
    """The type of the non-parameterized __type.

    >>> assert get_required_origin(Basic) is Basic
    >>> assert get_required_origin(Optional[Array[Struct]]) is Array
    >>> assert get_required_origin(Optional[W]) is W
    """
    required_schema = _utils.as_required(__type)
    origin = get_origin(required_schema) or required_schema
    return origin


def get_wrapper(__type: Schema, /) -> type[WrapperBase]:
    """Get wrapper class.

    :param __type: The type
    :type __type: Schema
    :return: Non-parameterized Wrapper class.

    Examples:
    >>> assert get_wrapper(Array[Basic]) == Array[Basic]
    >>> assert get_wrapper(Optional[Array[Basic]]) == Array[Basic]
    >>> assert get_wrapper(W) == Variant
    """
    if isinstance(__type, TypeVar):
        return type_var2variant(__type)
    if _utils.is_optional(__type):
        return get_wrapper(_utils.as_required(__type))
    return __type


class Array(Wrapper, Sequence[W], Generic[W]):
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


class _OptionalStructField:
    """Descriptor for optional data fields of Struct"""

    def __init__(self, wrapper: type[WrapperBase]):
        self.wrapper = wrapper

    def __set_name__(self, owner, name: str):
        self.name = name

    def __get__(self, obj: WrapperBase, objtype=None) -> WrapperBase | None:
        try:
            result = self.wrapper(obj.get_data()[self.name])
            return result
        except KeyError:
            return None


class _RequiredStructField(_OptionalStructField):
    """Descriptor for data fields of Struct"""

    def __get__(self, obj: WrapperBase, objtype=None) -> WrapperBase:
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
    >>> AnyBasic = type_var2variant(T, name ='AnyBasic')
    >>> class Example(Struct,Generic[T]):
    ...    '''My Super nice documentation.
    ...    '''
    ...    value: T
    ...    index: Basic

    >>> type_ = Example[Basic]
    >>> my_data = type_({'value':7, 'index':0})
    >>> my_data.value
    AnyBasic(7)
    >>> my_data.index
    Basic(0)
    """

    # key: ClassVar[str] = "structure"


if __name__ == "__main__":
    import doctest

    doctest.testmod()
