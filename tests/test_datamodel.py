import unittest as ut
from typing import Optional, TypeVar

import csml_data.schema as nt
from csml_data._datamodel import Variant, get_wrapper
from csml_data.data_type import DataType

T = TypeVar("T", nt.Int, nt.Float)


class VarIntFloat(Variant, type_var=T, tags=("i", "f")):
    pass


class TestDataModel(ut.TestCase):

    def test_get_wrapper_basic(self):
        input = nt.Float
        output = nt.Float
        self.assertEqual(get_wrapper(input), output)

    def test_wrapper_optional(self):
        input = Optional[nt.Int]
        output = nt.Int
        self.assertEqual(get_wrapper(input), output)

    def test_wrapper_typevar_bound(self):
        input = TypeVar("T", bound=nt.Basic)
        output = nt.Basic
        self.assertEqual(get_wrapper(input), output)

    def test_wrapper_typevar_constrained(self):
        input = T
        output = VarIntFloat
        self.assertEqual(get_wrapper(input), output)

    def test_get_data_type_basic(self):
        output = DataType(nt.Int, None, None)
        # input = nt.NTScalar[nt.Int]]
        self.assertIs(DataType(nt.Int, None, None), output)
        # with self.assertRaises(ValueError):

    def test_get_data_type_typevar(self):
        input = T
        output = VarIntFloat
        self.assertEqual(DataType(input, None, None).wrapper, output)
