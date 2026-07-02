"""Tests for conversion internals: _arrow_types, _p4p_types, p4p2arrow, datamodel."""

import typing as tp
import unittest as ut
from unittest.mock import MagicMock

import numpy as np
import p4p  # type: ignore
import p4p.nt  # type: ignore
import pyarrow as pa

from csml_data.convert import _arrow_types, _p4p_types, p4p2arrow
from csml_data.schema.data_type import DataType
from csml_data.schema.datamodel import (
    Array,
    DataWrapper,
    Scalar,
    Struct,
    Variant,
    _StructField,
)
from csml_data.schema.normative_types import (
    AnyScalar,
    Double,
    Int,
    NTScalar,
    String,
)

# ── _arrow_types ──────────────────────────────────────────────────────


class TestArrowScalarMapping(ut.TestCase):
    """Test scalar_to_arrow_type and arrow_type_to_scalar round-trip."""

    def test_all_scalar_types_round_trip(self):
        """Every scalar schema maps to arrow and back."""
        for schema, arrow in _arrow_types.scalar_to_arrow_type.items():
            with self.subTest(schema=schema):
                self.assertIs(_arrow_types.arrow_type_to_scalar[arrow], schema)

    def test_to_arrow_type_scalar(self):
        """ScalarType converts to matching arrow type."""
        dt = DataType(Double)
        self.assertEqual(_arrow_types.to_arrow_type(dt), pa.float64())

    def test_to_arrow_type_array(self):
        """ArrayType converts to pa.list_."""
        dt = DataType(Array[Int])
        result = _arrow_types.to_arrow_type(dt)
        self.assertIsInstance(result, pa.ListType)

    def test_from_arrow_type_list(self):
        """pa.list_(int32) → ArrayType."""
        arrow_type = pa.list_(pa.int32())
        dt = _arrow_types.from_arrow_type(arrow_type)
        self.assertEqual(dt, DataType(Array[Int]))

    def test_from_arrow_type_large_string(self):
        """pa.large_string() (pandas >= 3.0 default string dtype) → String."""
        dt = _arrow_types.from_arrow_type(pa.large_string())
        self.assertEqual(dt, DataType(String))

    def test_from_arrow_type_unknown_raises(self):
        """Unsupported arrow type raises ValueError."""
        with self.assertRaises(ValueError):
            _arrow_types.from_arrow_type(pa.date32())

    def test_schema_to_arrow_type(self):
        """schema_to_arrow_type is a convenience wrapper."""
        result = _arrow_types.schema_to_arrow_type(Double)
        self.assertEqual(result, pa.float64())


# ── _p4p_types ────────────────────────────────────────────────────────


class TestP4pTypeGuards(ut.TestCase):
    """Test type guard helper functions."""

    def test_is_p4p_scalar(self):
        """Scalar type codes are recognized."""
        self.assertTrue(_p4p_types._is_p4p_scalar("d"))
        self.assertTrue(_p4p_types._is_p4p_scalar("s"))
        self.assertFalse(_p4p_types._is_p4p_scalar("x"))
        self.assertFalse(_p4p_types._is_p4p_scalar(42))

    def test_is_p4p_structure(self):
        """Structure tuples are recognized."""
        self.assertTrue(_p4p_types._is_p4p_structure(("S", "test_t", [("x", "d")])))
        self.assertFalse(_p4p_types._is_p4p_structure(("U", "test_t", [("x", "d")])))

    def test_is_p4p_variant(self):
        """Variant types are recognized."""
        self.assertTrue(_p4p_types._is_p4p_variant("v"))
        self.assertTrue(_p4p_types._is_p4p_variant(("U", "structure", [("x", "d")])))
        self.assertFalse(_p4p_types._is_p4p_variant(("S", "test_t", [("x", "d")])))

    def test_is_p4p_array(self):
        """Array type codes are recognized."""
        self.assertTrue(_p4p_types._is_p4p_array("ad"))
        self.assertTrue(_p4p_types._is_p4p_array(("aS", "test_t", [("x", "d")])))
        self.assertFalse(_p4p_types._is_p4p_array("d"))

    def test_is_p4p_tuple_invalid(self):
        """Non-tuple and wrong-length tuple are rejected."""
        self.assertFalse(_p4p_types._is_p4p_tuple("d"))
        self.assertFalse(_p4p_types._is_p4p_tuple(("S",)))
        self.assertFalse(_p4p_types._is_p4p_tuple(("S", "id", "not_a_list")))

    def test_is_p4p_field(self):
        """Field tuples are recognized."""
        self.assertTrue(_p4p_types._is_p4p_field(("name", "d")))
        self.assertFalse(_p4p_types._is_p4p_field(("name",)))
        self.assertFalse(_p4p_types._is_p4p_field("not_a_tuple"))

    def test_is_p4p_type_spec(self):
        """Type spec encompasses all valid forms."""
        self.assertTrue(_p4p_types._is_p4p_type_spec("d"))
        self.assertTrue(_p4p_types._is_p4p_type_spec(("S", "t", [("a", "d")])))
        self.assertFalse(_p4p_types._is_p4p_type_spec(42))


class TestP4pConversion(ut.TestCase):
    """Test to_p4p_type and from_p4p_type for specific types."""

    def test_scalar_round_trip(self):
        """All scalar types round-trip through p4p codes."""
        for schema, code in _p4p_types.scalar_to_p4p_code.items():
            if issubclass(schema, Variant):
                continue
            with self.subTest(schema=schema):
                dt = DataType(schema)
                self.assertEqual(_p4p_types.to_p4p_type(dt), code)
                dt_back = _p4p_types.from_p4p_type(code)
                self.assertEqual(dt, dt_back)

    def test_array_scalar_round_trip(self):
        """Array of scalar types round-trip."""
        dt = DataType(Array[Double])
        p4p_t = _p4p_types.to_p4p_type(dt)
        self.assertEqual(p4p_t, "ad")
        dt_back = _p4p_types.from_p4p_type(p4p_t)
        self.assertEqual(dt, dt_back)

    def test_schema_to_p4p_type(self):
        """schema_to_p4p_type is a convenience wrapper."""
        result = _p4p_types.schema_to_p4p_type(Double)
        self.assertEqual(result, "d")

    def test_strip_empty_fields(self):
        """None and empty-list fields are removed."""
        nt = p4p.nt.NTScalar("d")
        val = nt.wrap(1.5, timestamp=1_000_000_000.0)
        stripped = _p4p_types.strip_empty_fields(val)
        self.assertEqual(stripped["value"], 1.5)

    def test_strip_empty_fields_plain_value(self):
        """Plain (non-struct) values pass through unchanged."""
        result = _p4p_types.strip_empty_fields(42)
        self.assertEqual(result, 42)

    def test_to_p4p_type_unknown_raises(self):
        """Non-DataType object raises ValueError."""
        fake = MagicMock(spec=[])
        with self.assertRaises((ValueError, TypeError)):
            _p4p_types.to_p4p_type(fake)

    def test_from_p4p_type_p4p_type_object(self):
        """from_p4p_type accepts p4p.Type objects directly."""
        p4p_type = p4p.nt.NTScalar.buildType("d")
        dt = _p4p_types.from_p4p_type(p4p_type)
        self.assertEqual(dt, DataType(NTScalar[Double]))


# ── p4p2arrow converters ─────────────────────────────────────────────


class TestScalarConverter(ut.TestCase):
    """Test ScalarConverter value conversion."""

    def test_validate(self):
        """ScalarType is accepted, StructType is not."""
        dt = DataType(Double)
        self.assertTrue(p4p2arrow.ScalarConverter.validate(dt))
        self.assertFalse(p4p2arrow.ScalarConverter.validate(DataType(NTScalar[Double])))

    def test_p4p_to_arrow_and_back(self):
        """Scalar value round-trips through arrow."""
        dt = DataType(Int)
        conv = p4p2arrow.converter[dt]
        arrow_val = conv.p4p_to_arrow(42)
        self.assertEqual(arrow_val.as_py(), 42)
        p4p_val = conv.arrow_to_p4p(arrow_val)
        self.assertEqual(p4p_val, 42)

    def test_p4p_data_type(self):
        """p4p_data_type returns the p4p type code."""
        dt = DataType(Double)
        conv = p4p2arrow.converter[dt]
        self.assertEqual(conv.p4p_data_type, "d")


class TestArrayConverter(ut.TestCase):
    """Test ArrayConverter value conversion."""

    def test_validate(self):
        """ArrayType is accepted, ScalarType is not."""
        dt = DataType(Array[Int])
        self.assertTrue(p4p2arrow.ArrayConverter.validate(dt))
        self.assertFalse(p4p2arrow.ArrayConverter.validate(DataType(Int)))

    def test_p4p_to_arrow_and_back(self):
        """Array value round-trips through arrow."""
        dt = DataType(Array[Int])
        conv = p4p2arrow.converter[dt]
        arrow_val = conv.p4p_to_arrow([1, 2, 3])
        self.assertEqual(arrow_val.as_py(), [1, 2, 3])
        p4p_val = conv.arrow_to_p4p(arrow_val)
        np.testing.assert_array_equal(p4p_val, [1, 2, 3])

    def test_is_struct_array(self):
        """Scalar array is not a struct array."""
        dt = DataType(Array[Int])
        conv = p4p2arrow.converter[dt]
        self.assertFalse(conv.is_struct_array)


class TestStructConverter(ut.TestCase):
    """Test StructConverter value conversion."""

    def test_validate(self):
        """StructType is accepted, ScalarType is not."""
        dt = DataType(NTScalar[Double])
        self.assertTrue(p4p2arrow.StructConverter.validate(dt))
        self.assertFalse(p4p2arrow.StructConverter.validate(DataType(Double)))

    def test_p4p_to_arrow_round_trip(self):
        """p4p Value → arrow scalar → p4p Value preserves data."""
        nt = p4p.nt.NTScalar("d")
        val = nt.wrap(3.14, timestamp=1_000_000_000.0)
        dt = _p4p_types.from_p4p_type(val.type())
        conv = p4p2arrow.converter[dt]

        arrow_val = conv.p4p_to_arrow(val)
        self.assertIsInstance(arrow_val, pa.StructScalar)

        p4p_val = conv.arrow_to_p4p(arrow_val)
        self.assertAlmostEqual(p4p_val["value"], 3.14, places=5)

    def test_p4p_list_to_arrow(self):
        """List of p4p Values → arrow StructArray."""
        nt = p4p.nt.NTScalar("i")
        values = [
            nt.wrap(10, timestamp=1_000_000_000.0),
            nt.wrap(20, timestamp=2_000_000_000.0),
        ]
        dt = _p4p_types.from_p4p_type(values[0].type())
        conv = p4p2arrow.converter[dt]

        result = conv.p4p_list_to_arrow(values)
        self.assertEqual(len(result), 2)

    def test_p4p_list_to_arrow_empty(self):
        """Empty list of p4p Values."""
        dt = DataType(NTScalar[Int])
        conv = p4p2arrow.converter[dt]
        result = conv.p4p_list_to_arrow([])
        self.assertEqual(len(result), 0)


class TestVariantConverter(ut.TestCase):
    """Test VariantConverter."""

    def test_validate_false_for_scalar(self):
        """ScalarType is not a VariantType."""
        self.assertFalse(p4p2arrow.VariantConverter.validate(DataType(Int)))

    def test_arrow_to_p4p_raises(self):
        """VariantConverter.arrow_to_p4p is not implemented."""
        dt = DataType(AnyScalar.get_type_var())
        conv = p4p2arrow.converter[dt]
        with self.assertRaises(NotImplementedError):
            conv.arrow_to_p4p({})

    def test_p4p_to_arrow_raises(self):
        """VariantConverter.p4p_to_arrow is not implemented."""
        dt = DataType(AnyScalar.get_type_var())
        conv = p4p2arrow.converter[dt]
        with self.assertRaises(NotImplementedError):
            conv.p4p_to_arrow(42)

    def test_p4p_list_to_arrow_raises(self):
        """VariantConverter.p4p_list_to_arrow is not implemented."""
        dt = DataType(AnyScalar.get_type_var())
        conv = p4p2arrow.converter[dt]
        with self.assertRaises(NotImplementedError):
            conv.p4p_list_to_arrow([1, 2])


class TestConverterFactory(ut.TestCase):
    """Test ConverterFactory caching and validation."""

    def test_caching(self):
        """Same DataType returns same converter instance."""
        dt = DataType(Double)
        c1 = p4p2arrow.converter[dt]
        c2 = p4p2arrow.converter[dt]
        self.assertIs(c1, c2)

    def test_validate_known_type(self):
        """Known DataType is validated."""
        self.assertTrue(p4p2arrow.converter.validate(DataType(Int)))

    def test_default_raises_for_unknown(self):
        """Unknown DataType raises NotImplementedError from default()."""
        fake = MagicMock(spec=[])
        with self.assertRaises(NotImplementedError):
            p4p2arrow.converter.default(fake)


# ── datamodel ─────────────────────────────────────────────────────────


class TestDataWrapper(ut.TestCase):
    """Test DataWrapper base class methods."""

    def test_repr(self):
        """repr includes class name and wrapped data."""
        w = DataWrapper(42)
        self.assertEqual(repr(w), "DataWrapper(42)")

    def test_unwrap(self):
        """unwrap returns the original data."""
        w = DataWrapper("hello")
        self.assertEqual(w.unwrap(), "hello")

    def test_bool_truthy(self):
        """Boolean conversion follows wrapped data truthiness."""
        self.assertTrue(DataWrapper(1))
        self.assertFalse(DataWrapper(0))
        self.assertFalse(DataWrapper(""))

    def test_equality(self):
        """Same type and data are equal."""
        a = DataWrapper(5)
        b = DataWrapper(5)
        c = DataWrapper(6)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_equality_different_type(self):
        """Different wrapper subclass with same data is not equal."""
        w = DataWrapper(5)
        s = Scalar(5)
        self.assertNotEqual(w, s)

    def test_hash(self):
        """Equal wrappers have equal hashes."""
        a = DataWrapper(42)
        b = DataWrapper(42)
        self.assertEqual(hash(a), hash(b))


class TestArray(ut.TestCase):
    """Test Array wrapper."""

    def test_len(self):
        """len delegates to wrapped sequence."""
        arr = Array([1, 2, 3])
        self.assertEqual(len(arr), 3)

    def test_getitem(self):
        """Indexing delegates to wrapped sequence."""
        arr = Array(["a", "b", "c"])
        self.assertEqual(arr[0], "a")
        self.assertEqual(arr[2], "c")

    def test_repr(self):
        """repr includes class name and wrapped data."""
        arr = Array([1])
        self.assertEqual(repr(arr), "Array([1])")


class TestStructField(ut.TestCase):
    """Test _StructField descriptor."""

    def test_is_optional(self):
        """Optional type hint is detected."""
        field = _StructField(tp.Optional[int], None)
        self.assertTrue(field.is_optional())

    def test_is_not_optional(self):
        """Non-optional type hint is detected."""
        field = _StructField(int, None)
        self.assertFalse(field.is_optional())

    def test_get_missing_optional_returns_default(self):
        """Missing optional field returns the default value."""
        T = tp.TypeVar("T", bound=Scalar)

        class TestStruct(Struct, tp.Generic[T]):
            required_val: T
            optional_val: tp.Optional[T] = None

        data = TestStruct[Int]({"required_val": 42})
        self.assertEqual(data.required_val, 42)
        self.assertIsNone(data.optional_val)

    def test_get_missing_required_raises(self):
        """Missing required field raises KeyError."""
        T = tp.TypeVar("T", bound=Scalar)

        class TestStruct2(Struct, tp.Generic[T]):
            required_val: T

        data = TestStruct2[Int]({})
        with self.assertRaises(KeyError):
            _ = data.required_val


class TestVariantModel(ut.TestCase):
    """Test Variant class methods."""

    def test_get_type_var(self):
        """get_type_var returns a TypeVar."""
        tv = Variant.get_type_var()
        self.assertIsInstance(tv, tp.TypeVar)

    def test_get_tags_default_none(self):
        """Default tags are None."""
        self.assertIsNone(Variant.get_tags())


if __name__ == "__main__":
    ut.main()
