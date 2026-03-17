import typing as tp
import unittest as ut

from csml_data.schema._utils import (
    as_required,
    get_data_fields,
    get_parameter_substitutions,
    get_type_hints,
    is_optional,
    is_subclass,
    is_union,
    type_is,
    unify,
    union_type2union,
)
from csml_data.schema.normative_types import (
    Alarm,
    AlarmLimit,
    Boolean,
    Control,
    Display,
    Int,
    NTScalar,
    Time,
)

T = tp.TypeVar("T", Int, Boolean)


class ExtendedStruct(NTScalar[Int], tp.Generic[T]):
    extra: T


class TestUtils(ut.TestCase):

    def test_get_type_hints_2(self):
        input = NTScalar[Int]
        output = {
            "value": Int,
            "alarm": tp.Optional[Alarm],
            "timeStamp": tp.Optional[Time],
            "display": tp.Optional[Display[Int]],
            "control": tp.Optional[Control[Int]],
            "valueAlarm": tp.Optional[AlarmLimit[Int]],
        }
        self.assertEqual(get_type_hints(input), output)

    def test_get_type_hints_3(self):
        input = ExtendedStruct
        output = {
            "value": Int,
            "alarm": tp.Optional[Alarm],
            "timeStamp": tp.Optional[Time],
            "display": tp.Optional[Display[Int]],
            "control": tp.Optional[Control[Int]],
            "valueAlarm": tp.Optional[AlarmLimit[Int]],
            "extra": T,
        }
        self.assertEqual(get_type_hints(input), output)

    def test_get_type_hint(self):
        input = ExtendedStruct[Boolean]
        output = {
            "value": Int,
            "alarm": tp.Optional[Alarm],
            "timeStamp": tp.Optional[Time],
            "display": tp.Optional[Display[Int]],
            "control": tp.Optional[Control[Int]],
            "valueAlarm": tp.Optional[AlarmLimit[Int]],
            "extra": Boolean,
        }
        self.assertEqual(get_type_hints(input), output)

    def test_data_fields(self):
        input = ExtendedStruct[Int]
        output = {
            "value": Int,
            "alarm": tp.Optional[Alarm],
            "timeStamp": tp.Optional[Time],
            "display": tp.Optional[Display[Int]],
            "control": tp.Optional[Control[Int]],
            "valueAlarm": tp.Optional[AlarmLimit[Int]],
            "extra": Int,
        }
        self.assertEqual(get_data_fields(input), output)

    def test_nullable(self):
        self.assertFalse(is_optional(int))
        self.assertTrue(is_optional(tp.Optional[int]))
        self.assertTrue(is_optional(int | None))

    def test_required(self):
        self.assertEqual(as_required(tp.Optional[int]), int)
        self.assertEqual(as_required(int), int)
        self.assertEqual(as_required(tp.Optional[int | str]), tp.Union[int, str])

    def test_union(self):
        self.assertTrue(is_union(tp.Union[int, str]))
        self.assertTrue(is_union(int | str))
        self.assertFalse(is_union(int))

    def test_is_subclass(self):
        self.assertTrue(is_subclass(list[str], list))

    def test_union_type2union_passthrough(self):
        """Non-union types pass through unchanged."""
        self.assertEqual(union_type2union(list[str]), list[str])
        self.assertEqual(union_type2union(int), int)

    def test_union_type2union_converts(self):
        """PEP 604 union types are converted to typing.Union."""
        result = union_type2union(int | float)
        self.assertEqual(result, tp.Union[int, float])

    def test_get_parameter_substitutions(self):
        """Generic type parameter substitutions are extracted."""
        S = tp.TypeVar("S")
        U = tp.TypeVar("U")

        class MyGeneric(tp.Generic[S, U]):
            pass

        subs = get_parameter_substitutions(MyGeneric[int, str])
        self.assertEqual(subs[S], int)
        self.assertEqual(subs[U], str)

    def test_get_parameter_substitutions_unparameterized(self):
        """Unparameterized generic returns TypeVars mapped to themselves."""
        S = tp.TypeVar("S")

        class MyGeneric(tp.Generic[S]):
            pass

        subs = get_parameter_substitutions(MyGeneric)
        self.assertEqual(subs[S], S)

    def test_unify_typevar(self):
        """TypeVar constraints are unified into Union."""
        result = unify(T)
        self.assertEqual(result, tp.Union[Int, Boolean])

    def test_unify_plain_type(self):
        """Plain types are wrapped in Union (identity)."""
        result = unify(int)
        self.assertEqual(result, int)

    def test_type_is_same(self):
        """Identical types match."""
        self.assertTrue(type_is(int, int))
        self.assertTrue(type_is(str, str))

    def test_type_is_subclass(self):
        """Subclass types match."""
        self.assertTrue(type_is(bool, int))

    def test_type_is_any(self):
        """Any matches everything."""
        self.assertTrue(type_is(int, tp.Any))

    def test_type_is_union(self):
        """Union members are checked individually."""
        self.assertTrue(type_is(int, tp.Union[int, str]))
        self.assertFalse(type_is(tp.Union[int, str, float], tp.Union[int, str]))

    def test_type_is_none(self):
        """NoneType checks."""
        self.assertTrue(type_is(None, None))
        self.assertFalse(type_is(None, int))
        self.assertFalse(type_is(int, None))

    def test_type_is_generic(self):
        """Generic types with matching parameters match."""
        from csml_data.schema._datamodel import Array
        self.assertTrue(type_is(Array[Int], Array[Int]))
        self.assertFalse(type_is(Array[Int], Array[Boolean]))


if __name__ == "__main__":
    ut.main()
