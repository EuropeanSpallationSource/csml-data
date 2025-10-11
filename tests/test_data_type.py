import unittest as ut
from typing import Generic, Optional, TypeVar

from csml_data import _utils
from csml_data._datamodel import (
    Array,
    Scalar,
    Struct,
    Variant,
    Wrapper,
)
from csml_data.data_type import (
    DataType,
    find_schema,
    find_variant,
    get_wrapper,
    type_struct,
    type_variant,
)


class Int(Scalar):
    pass


class Float(Scalar):
    pass


class String(Scalar):
    pass


T = TypeVar("T", bound=Scalar)


class AnyScalar(Variant, Scalar):
    _type_var = T
    _type_var_tags = None
    __slots__ = ()


V = TypeVar("V", Int, Float)


AnyOfIntFloat = type_variant("AnyOfIntFloat", V, tags=("i", "f"))


S = TypeVar("S", bound=Struct)


AnyStruct = type_variant("AnyStruct", S, tags=("i", "f"))


class TestFunc(ut.TestCase):
    def test_find_varaint_any(self):
        input = AnyScalar
        output = find_variant(input._type_var)
        self.assertIs(output, input)
        self.assertTrue(issubclass(output, Scalar))
        self.assertTrue(issubclass(output, Variant))

    def test_find_varaint_any_of(self):
        input = AnyOfIntFloat
        output = find_variant(input.get_type_var())
        self.assertIs(output, input)
        self.assertTrue(issubclass(output, Variant))
        self.assertTrue(issubclass(output, Wrapper))

    def test_get_wrapper_scalar(self):
        input = Float
        output = Float
        self.assertEqual(get_wrapper(input), output)

    def test_get_wrapper_optional(self):
        input = Optional[Int]
        output = Int
        self.assertEqual(get_wrapper(input), output)

    def test_get_wrapper_typvar(self):
        input = V
        output = AnyOfIntFloat
        self.assertEqual(get_wrapper(input), output)

    def test_wrapper_typevar_bound(self):
        input = AnyScalar._type_var
        self.assertEqual(get_wrapper(input).get_type_var(), input)

    def test_wrapper_typevar_constrained(self):
        self.assertIs(get_wrapper(V), AnyOfIntFloat)

    def test_type_any_of(self):
        T1 = TypeVar("T1", Int, String)
        VariantT1 = type_variant("VariantT1", T1)
        T2 = TypeVar("T2", Int, String)
        VariantT2 = type_variant("VariantT2", T2)
        self.assertTrue(issubclass(VariantT2, Variant))
        self.assertTrue(issubclass(VariantT2, Scalar))
        self.assertIsNot(VariantT2, VariantT1)
        self.assertIs(VariantT2.get_type_var(), T2)
        self.assertEqual(VariantT2.__name__, "VariantT2")

    def test_type(self):
        T3 = TypeVar("T3", bound=Int)
        AnyInt = type_variant("AnyInt", T3)
        self.assertTrue(issubclass(AnyInt, Int))
        self.assertTrue(issubclass(AnyInt, Variant))
        self.assertEqual(AnyInt.__name__, "AnyInt")


class StructIntFloatArray(Struct, Generic[T]):
    int: Int
    float: Float
    array: Array[T]


class TestDataType(ut.TestCase):

    def test_get_data_type_scalar(self):
        output = DataType(Int)  # noqa F405
        self.assertEqual(DataType(Int), output)
        self.assertIs(DataType(Int), output)  # noqa F405

    def test_get_data_type_typevar(self):
        input = V
        output = AnyOfIntFloat
        self.assertEqual(DataType(input).wrapper, output)

    def test_find_schema(self):
        schema = find_schema({"int": Int, "float": Float, "array": Array[Int]}, Struct)
        self.assertEqual(schema, StructIntFloatArray[Int])

    def test_type_schma(self):
        NewStruct = type_struct("NewStruct", {"a": Array[Int], "b": Int})
        self.assertEqual(NewStruct.__name__, "NewStruct")

    def test_wrapper(self):
        datatype = DataType(Variant.get_type_var())
        self.assertTrue(datatype.wrapper is Variant)

    def test_get_struct_type(self):
        fields = {"columnA": Array[Int], "columnB": String}
        TableStruct = type_struct("TableStruct", fields)
        self.assertTrue(issubclass(TableStruct, Struct))
        self.assertEqual(
            tuple(_utils.get_data_fields(TableStruct).items()), tuple(fields.items())
        )
        self.assertEqual(TableStruct.__name__, "TableStruct")
