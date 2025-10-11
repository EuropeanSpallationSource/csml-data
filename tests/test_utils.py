import typing as tp
import unittest as ut

from csml_data._datamodel import type_var2variant
from csml_data._utils import (
    as_required,
    get_data_fields,
    get_type_hints,
    is_optional,
    is_subclass,
    is_union,
)
from csml_data.data_type import get_struct_type
from csml_data.schema import (
    Alarm,
    AlarmLimit,
    Boolean,
    Control,
    Display,
    Int,
    NTScalar,
    String,
    Time,
)

T = tp.TypeVar("T", Int, Boolean)
AnyOfIntBool = type_var2variant(T, name="AnyOfIntBool")


class ExtendedStruct(NTScalar[Int], tp.Generic[T]):
    extra: T


class TestUtils(ut.TestCase):

    def test_get_type_hints_2(self):
        input = NTScalar[Int]
        output = {
            "key": tp.ClassVar[str],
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
            "key": tp.ClassVar[str],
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
            "key": tp.ClassVar[str],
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


if __name__ == "__main__":
    ut.main()
