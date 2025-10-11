import unittest as ut
from typing import TypeVar

from csml_data._datamodel import Array, Struct, Variant
from csml_data.data_type import DataType, Fields, get_struct_type
from csml_data.schema import Float, Int, NTScalarArray, String, Time

T = TypeVar("T", Int, Float)  # noqa: F405


class VarIntFloat(Variant, type_var=T, fields={"i": Int, "f": Float}):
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

    def test_wrapper(self):
        datatype = DataType(Variant.type_var)
        self.assertTrue(datatype.wrapper is Variant)

    def test_is_any(self):
        datatype = DataType(Variant.type_var)
        self.assertTrue(datatype.is_any())

    def test_get_struct_type(self):
        fields = {"columnA": Array[Int], "columnB": String}
        TableStruct = get_struct_type(fields, "TableStruct")
        dtype = DataType(TableStruct)
        self.assertTrue(dtype.is_struct())
        self.assertAlmostEqual(
            tuple(dtype.fields.to_dict().items()), tuple(fields.items())
        )
        self.assertEqual(TableStruct.__name__, "TableStruct")
