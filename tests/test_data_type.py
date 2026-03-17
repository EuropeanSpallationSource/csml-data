"""Test module for data_type"""

# pylint: disable=missing-class-docstring, too-few-public-methods, missing-function-docstring
import unittest as ut
from typing import Generic, Optional, TypeVar

from csml_data.schema import _utils
from csml_data.schema._datamodel import (
    Array,
    Scalar,
    Struct,
    Variant,
    Wrapper,
)
from csml_data.schema.data_type import (
    DataType,
    find_schema,
    find_variant,
    get_typevar_fields,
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


class AnyOfIntFloat(Variant, Scalar):
    _type_var = V
    _type_var_tags = ("i", "f")


S = TypeVar("S", bound=Struct)


class AnyStruct(Variant, Struct):
    _type_var = S


class TestFunc(ut.TestCase):
    def test_find_varaint_any(self):
        input_ = AnyScalar
        output = find_variant(input_.get_type_var())
        self.assertIs(output, input_)
        self.assertTrue(issubclass(output, Scalar))
        self.assertTrue(issubclass(output, Variant))

    def test_find_varaint_any_of(self):
        input_ = AnyOfIntFloat
        output = find_variant(input_.get_type_var())
        self.assertIs(output, input_)
        self.assertTrue(issubclass(output, Variant))
        self.assertTrue(issubclass(output, Wrapper))

    def test_get_wrapper_scalar(self):
        input_ = Float
        output = Float
        self.assertEqual(get_wrapper(input_), output)

    def test_get_wrapper_optional(self):
        input_ = Optional[Int]
        output = Int
        self.assertEqual(get_wrapper(input_), output)  # type: ignore

    def test_get_wrapper_typvar(self):
        input_ = V
        output = AnyOfIntFloat
        self.assertEqual(get_wrapper(input_), output)

    def test_wrapper_typevar_bound(self):
        input_ = AnyScalar.get_type_var()
        wrapper = get_wrapper(input_)
        assert issubclass(wrapper, Variant)
        self.assertEqual(wrapper.get_type_var(), input_)

    def test_wrapper_typevar_constrained(self):
        self.assertIs(get_wrapper(V), AnyOfIntFloat)

    def test_is_schema(self):
        self.assertTrue(DataType.is_schema(String))
        self.assertTrue(DataType.is_schema(Int))
        self.assertTrue(DataType.is_schema(Array[Int]))

    def test_type_any_of(self):
        T1 = TypeVar("T1", Int, String)
        VariantT1 = type_variant("VariantT1", T1)  # pylint: disable=invalid-name
        T2 = TypeVar("T2", Int, String)
        VariantT2 = type_variant("VariantT2", T2)  # pylint: disable=invalid-name
        self.assertTrue(issubclass(VariantT2, Variant))
        self.assertTrue(issubclass(VariantT2, Scalar))
        self.assertIsNot(VariantT2, VariantT1)
        self.assertIs(VariantT2.get_type_var(), T2)
        self.assertEqual(VariantT2.__name__, "VariantT2")

    def test_type(self):
        IntT = TypeVar("IntT", bound=Int)
        AnyInt = type_variant("AnyInt", IntT)  # pylint: disable=invalid-name
        self.assertTrue(issubclass(AnyInt, Int))
        self.assertTrue(issubclass(AnyInt, Variant))
        self.assertEqual(AnyInt.__name__, "AnyInt")
        self.assertEqual(AnyInt.__module__, __name__)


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
        output = AnyOfIntFloat
        self.assertEqual(DataType(V).wrapper, output)

    def test_find_schema(self):
        struct = find_schema({"int": Int, "float": Float, "array": Array[Int]}, Struct)
        self.assertEqual(struct, StructIntFloatArray[Int])
        variant = AnyOfIntFloat
        fields = get_typevar_fields(variant.get_type_var(), variant.get_tags())
        typevar = find_schema(fields, Variant)
        self.assertEqual(typevar, variant.get_type_var())

    def test_type_schma(self):
        NewStruct = type_struct("NewStruct", {"a": Array[Int], "b": Int})  # pylint: disable=invalid-name
        self.assertEqual(NewStruct.__name__, "NewStruct")

    def test_wrapper(self):
        datatype = DataType(Variant.get_type_var())
        self.assertTrue(issubclass(datatype.wrapper, Variant))

    def test_get_struct_type(self):
        fields = {"columnA": Array[Int], "columnB": String}
        TableStruct = type_struct("TableStruct", fields)  # pylint: disable=invalid-name
        self.assertTrue(issubclass(TableStruct, Struct))
        self.assertEqual(
            tuple(_utils.get_data_fields(TableStruct).items()), tuple(fields.items())
        )
        self.assertEqual(TableStruct.__name__, "TableStruct")
