import unittest as ut
from typing import Optional, TypeVar

from csml_data._datamodel import Variant, get_wrapper, type_var2variant
from csml_data.data_type import DataType
from csml_data.schema import B, Float, Int

T = TypeVar("T", Int, Float)


class AnyOfIntFloat(Variant, type_var=T, fields={"i": Int, "f": Float}):
    pass


class TestDataModel(ut.TestCase):

    def test_get_wrapper_basic(self):
        input = Float
        output = Float
        self.assertEqual(get_wrapper(input), output)

    def test_wrapper_optional(self):
        input = Optional[Int]
        output = Int
        self.assertEqual(get_wrapper(input), output)

    def test_wrapper_typvar(self):
        input = Variant.type_var
        output = Variant
        self.assertEqual(get_wrapper(input), output)

    def test_wrapper_typevar_bound(self):
        input = B
        self.assertEqual(get_wrapper(input).type_var, input)

    def test_wrapper_typevar_constrained(self):
        input = T
        output = AnyOfIntFloat
        self.assertEqual(get_wrapper(input), output)

    def test_get_data_type_basic(self):
        output = DataType(Int, None, None)
        # input = NTScalar[Int]]
        self.assertIs(DataType(Int, None, None), output)
        # with self.assertRaises(ValueError):

    def test_type_var2variant1(self):
        input = Variant.type_var
        output = Variant
        self.assertIs(type_var2variant(input), output)

    def test_type_var2variant2(self):
        T1 = TypeVar("T1", int, str)
        VariantT1 = type_var2variant(T1, name="VariantT1")
        T2 = TypeVar("T2", int, str)
        VariantT2 = type_var2variant(T2, name="VariantT2")
        self.assertTrue(issubclass(VariantT2, Variant))
        self.assertIsNot(VariantT2, VariantT1)
        self.assertIs(VariantT2.type_var, T2)
        self.assertEqual(VariantT2.fields, {"int": int, "str": str})
        self.assertEqual(VariantT2.__name__, "VariantT2")

    # >>> T3 = TypeVar('T3', bound = int)
    # >>> AnyInt = type_var2wrapper(T3)
    # >>> assert AnyInt.field == {"bound":int}
    # >>> assert AnyInt.__Name__ == 'Anyint'

    def test_get_data_type_typevar(self):
        input = T
        output = AnyOfIntFloat
        self.assertEqual(DataType(input, None, None).wrapper, output)
