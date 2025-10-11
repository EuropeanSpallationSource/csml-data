import typing as tp
from inspect import isclass
from types import NoneType, UnionType

T = tp.TypeVar("T")


def get_origin(__type: T) -> T:
    return tp.get_origin(__type) or __type


def is_union(__type: type, /) -> bool:
    """Check if a type is a union.

    >>> is_union(int)
    False
    >>> is_union(tp.Optional[int])
    True
    >>> is_union(tp.Union[int,str])
    True
    >>> is_union(int | str)
    True
    >>> is_union(tp.TypeVar('T'))
    False
    >>> is_union(tp.Any)
    False
    """
    return tp.get_origin(__type) in (tp.Union, UnionType)


def is_optional(__type, /) -> bool:
    """Test if a type is nullable.

    >>> is_optional(tp.Optional[str])
    True
    >>> is_optional(str|None)
    True
    >>> is_optional(str)
    False
    """
    return is_union(__type) and (NoneType in tp.get_args(__type))


@tp.overload
def as_required(__type: type[tp.Optional[T]] | type[T]) -> type[T]: ...
@tp.overload
def as_required(__type: tp.TypeVar | None) -> tp.TypeVar: ...
def as_required(__type, /):
    """Return the required type from optional type.

    >>> as_required(tp.Optional[int])
    <class 'int'>
    >>> as_required(int)
    <class 'int'>
    >>> as_required(int|str|None)
    typing.Union[int, str]
    >>> as_required(int|None)
    <class 'int'>
    """
    if is_optional(__type):
        args = tuple(set(tp.get_args(__type)) - set((NoneType,)))
        union = tp.Union[args]  # type:ignore
        return union  # type:ignore
    return __type  # type:ignore


def union(__type: type[T]) -> type[T]:
    """Recursively replace class parameters types.UnionType with type.Union.

    :param __type: argument potentially parameterized with UnionType
    :type __type: type
    :return: the same type or a type parameterized with Union instead of UnionType
    :rtype: type

    >>> union(list[str])
    list[str]
    >>> union(int | float)
    typing.Union[int, float]
    >>> union(list[dict[str, int | float]])
    list[dict[str, typing.Union[int, float]]]
    """
    args = tp.get_args(__type)
    if not args:
        return __type
    origin = tp.get_origin(__type)
    if origin is UnionType:
        origin = tp.Union
    new_args = tuple(union(a) for a in args)
    if len(new_args) == 1:
        result = origin[new_args[0]]  # type: ignore
        return result
    return origin[new_args]  # type: ignore


def get_parameter_substitutions(__type: type, /) -> dict[tp.TypeVar, type[tp.Any]]:
    """Get parameter substitutions for a type

    :param __type: type or parameterized type
    :type __type: type
    :return: parameter substitution for *__type*
    :rtype: dict[Any,Any]
    :raises AttributeError: If __type is not generic.

    >>> T = tp.TypeVar('T')
    >>> S = tp.TypeVar('S')
    >>> class A(tp.Generic[T,S]): pass
    >>> assert get_parameter_substitutions(A) == {T:T, S:S}
    >>> assert get_parameter_substitutions(A[int,S]) == {T:int, S:S}
    """
    origin = get_origin(__type)
    params = origin.__parameters__  # type: ignore
    args = tp.get_args(__type) or params
    result = dict(zip(params, args, strict=True))
    return result


class _TypeVarSubstitutionMap(dict):
    """Map for TypeVar substitutions.

    (Used by get_type_hints.)"""

    def __missing__(self, __key):
        return self.default(__key)

    def default(self, type_):
        origin = tp.get_origin(type_)
        if not origin:
            return type_
        args = tp.get_args(type_)
        if origin is UnionType:
            return self[tp.Union[args]]
        new_args = tuple(self[a] for a in args)
        if len(args) == 1:
            new_args = new_args[0]
        return origin[new_args]


def _get_subscripted_mro(__class: tp.Any, /) -> list[type]:
    """Get subscripted base classes for the class.

    This is similar the mro method, but it returns base classes with subscriptions.

    :param __class: the class
    :type __class: type
    :return: mro with substituted type hints
    :rtype: list[type]

    Example:
    >>> T1 = tp.TypeVar('T1')
    >>> T2 = tp.TypeVar('T2')
    >>> T3 = tp.TypeVar('T3')
    >>> class Base(tp.Generic[T1,T2]): pass
    >>> class Example(Base[int,T2],tp.Generic[T2,T3]): pass
    >>> type_ = _get_subscripted_mro(Example[T2,float])
    >>> assert type_ == [Example[T2, float], Base[int, T2], tp.Generic[T1, T2], object]
    """
    mro: list[type]

    try:
        mro = __class.mro()
    except AttributeError:
        mro = __class.__class__.mro()

    result = [__class]
    for n in range(len(mro) - 1):
        try:
            subscripted_types = mro[n].__orig_bases__  # type:ignore
            subscripted_type = [
                t for t in subscripted_types if get_origin(t) == mro[n + 1]
            ][0]
            result.append(subscripted_type)
        except (AttributeError, IndexError):
            result.append(mro[n + 1])
    return result


def get_type_hints(__class: type, /) -> dict[str, type]:
    """Get type hints with substituded type variables.

    Often the same as typing.get_type_hints(__class) but generic types are substituted.
    :param __class: Parameterized class.
    :type __class: tp.GenericAlias | type
    :return: Class fields with substituted type variables
    :rtype: dict

    >>> T1 = tp.TypeVar('T1')
    >>> T2 = tp.TypeVar('T2')
    >>> T3 = tp.TypeVar('T3')

    >>> class Base(tp.Generic[T1, T2]):
    ...     A:tp.ClassVar[int]
    ...     a:T1
    ...     b:T2

    >>> class Example(Base[int, T2], tp.Generic[T2, T3]):
    ...     A = 1
    ...     c:T3
    ...     d:float

    >>> type_hints = get_type_hints(Example[str,T3])
    >>> assert type_hints == {
    ...     'A': tp.ClassVar[int], 'a': int, 'b': str, 'c': T3, 'd': float
    ... }
    """
    bases = _get_subscripted_mro(__class)[::-1]
    field_types: dict[str, type] = {}
    for b in bases:
        try:
            origin: type = get_origin(b)
            field_types.update(origin.__annotations__.items())
            try:
                subs = get_parameter_substitutions(b)
            except AttributeError:
                subs = {}
            substitution = _TypeVarSubstitutionMap(subs.items())
            field_types = {
                name: substitution[type_] for name, type_ in field_types.items()
            }
        except AttributeError:
            pass
    return field_types


def get_data_fields(__class: type) -> dict[str, type]:
    """Get data fields of a generic class with substituded type variables.

    This is the same as get_type_hints(obj) with ClassVar types excluded.
    :param __class: The class
    :type __class: tp.GenericAlias | type
    :return: Data fields of *__class* with substituted type variables.
    :rtype: dict[str, type]

    >>> T1 = tp.TypeVar('T1')
    >>> T2 = tp.TypeVar('T2')
    >>> T3 = tp.TypeVar('T3')

    >>> class Base(tp.Generic[T1, T2]):
    ...     A:tp.ClassVar[int]
    ...     a:T1
    ...     b:T2

    >>> class Example(Base[int, T2], tp.Generic[T2, T3]):
    ...     A = 1
    ...     c:T3
    ...     d:float

    >>> data_fields = get_data_fields(Example[str,T3])
    >>> assert data_fields == {'a': int, 'b': str, 'c': T3, 'd': float}
    """
    return {
        name: type_
        for name, type_ in get_type_hints(__class).items()
        if tp.get_origin(type_) is not tp.ClassVar
    }


def get_subclasses(__class: type[T], /) -> tp.Generator[type[T], None, None]:
    """Yield subclasses of a class.

    :param obj: The root class.
    :type obj: type
    :yield: All subclasses of *__class*
    :rtype: Iterator[tp.Generator]

    >>> class A: pass
    >>> class B(A): pass
    >>> class C(A): pass
    >>> class D(C): pass
    >>> subclasses = list(get_subclasses(A))
    >>> assert subclasses == [B, C, D]
    """
    for subclass in __class.__subclasses__():
        yield subclass
        yield from get_subclasses(subclass)


def is_subclass(obj, class_: type[T]) -> tp.TypeGuard[type[T]]:
    """Check if type is subclass of class.

    :param obj: The type to check
    :type obj: tp.Any
    :param class_: The class
    :type class_: type
    :return: True if *obj* or its origin is subclass of *class_*, otherwise False.
    :rtype: bool

    >>> assert is_subclass(list[str], list)
    """
    origin = get_origin(obj)
    return isclass(origin) and issubclass(origin, class_)


if __name__ == "__main__":
    import doctest

    doctest.testmod()
