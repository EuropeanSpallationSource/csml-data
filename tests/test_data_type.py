import unittest as ut
from typing import TypeVar

from csml_data._datamodel import Array, Struct, Variant
from csml_data.data_type import DataType, Fields
from csml_data.schema import *  # noqa: F403

T = TypeVar("T", Int, Float)  # noqa: F405


class VarIntFloat(Variant, type_var=T, tags=("i", "f")):
    pass


class TestDataType(ut.TestCase):

    def test_get_data_type_basic(self):
        output = DataType(Int, None, None)  # noqa F405
        # input = nt.NTScalar[nt.Int]]
        self.assertIs(DataType(Int, None, None), output)  # noqa F405
        # with self.assertRaises(ValueError):

    def test_get_data_type_typevar(self):
        input = T
        output = VarIntFloat
        self.assertEqual(DataType(input, None, None).wrapper, output)

    def test_schema_from_fields(self):

        fields = Fields(
            [
                DataType(Array[Int], DataType(Struct), "value"),  # noqa: F405
                DataType(Time, DataType(Struct), "timeStamp"),  # noqa: F405
            ]
        )
        self.assertEqual(fields.parent_schema(), NTScalarArray[Int])  # noqa: F405

        fields = Fields(
            [
                DataType(Array[Int], DataType(Struct), "a"),  # noqa: F405
                DataType(Int, DataType(Struct), "b"),  # noqa:F405
            ]
        )
        schema = fields.parent_schema("NewStruct")
        self.assertEqual(schema.__name__, "NewStruct")
        self.assertTrue(DataType(schema).accepts_fields(fields))
