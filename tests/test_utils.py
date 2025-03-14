import unittest as ut
from csml_data._utils import (
    get_type_hints,
    get_data_fields,
    is_optional,
    as_required,
    is_subclass,
    is_union,
)
from csml_data import schema as nt


import typing as tp

T = tp.TypeVar("T")


class ExtendedStruct(nt.NTScalar[nt.Int], tp.Generic[T]):
    extra: tp.Optional[T]


class TestUtils(ut.TestCase):

    def test_get_type_hints_2(self):
        input = nt.NTScalar[nt.Int]
        output = {
            "key": tp.ClassVar[str],
            "value": nt.Int,
            "alarm": tp.Optional[nt.Alarm],
            "timeStamp": tp.Optional[nt.Time],
            "display": tp.Optional[nt.Display[nt.Int]],
            "control": tp.Optional[nt.Control[nt.Int]],
            "valueAlarm": tp.Optional[nt.AlarmLimit[nt.Int]],
        }
        self.assertEqual(get_type_hints(input), output)

    def test_get_type_hints_3(self):
        input = ExtendedStruct
        output = {
            "key": tp.ClassVar[str],
            "value": nt.Int,
            "alarm": tp.Optional[nt.Alarm],
            "timeStamp": tp.Optional[nt.Time],
            "display": tp.Optional[nt.Display[nt.Int]],
            "control": tp.Optional[nt.Control[nt.Int]],
            "valueAlarm": tp.Optional[nt.AlarmLimit[nt.Int]],
            "extra": tp.Optional[T],
        }
        self.assertEqual(get_type_hints(input), output)

    def test_get_type_hint(self):
        input = ExtendedStruct[nt.String]
        output = {
            "key": tp.ClassVar[str],
            "value": nt.Int,
            "alarm": tp.Optional[nt.Alarm],
            "timeStamp": tp.Optional[nt.Time],
            "display": tp.Optional[nt.Display[nt.Int]],
            "control": tp.Optional[nt.Control[nt.Int]],
            "valueAlarm": tp.Optional[nt.AlarmLimit[nt.Int]],
            "extra": tp.Optional[nt.String],
        }
        self.assertEqual(get_type_hints(input), output)

    def test_data_fields(self):
        input = ExtendedStruct[nt.String]
        output = {
            "value": nt.Int,
            "alarm": tp.Optional[nt.Alarm],
            "timeStamp": tp.Optional[nt.Time],
            "display": tp.Optional[nt.Display[nt.Int]],
            "control": tp.Optional[nt.Control[nt.Int]],
            "valueAlarm": tp.Optional[nt.AlarmLimit[nt.Int]],
            "extra": tp.Optional[nt.String],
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
