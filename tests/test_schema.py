# pylint: disable=missing-class-docstring, too-few-public-methods, missing-function-docstring, missing-module-docstring
import unittest as ut

import p4p  # type: ignore
from p4p import nt  # type: ignore

from csml_data.convert import _p4p_types
from csml_data.schema._utils import get_subclasses
from csml_data.schema.data_type import (
    ArrayType,
    DataType,
    VariantType,
    type_struct,
    unwrap_schema,
)
from csml_data.schema.datamodel import Array, Scalar, Struct, Variant
from csml_data.schema.normative_types import (
    NTURI,
    Double,
    Int,
    NTAggregate,
    NTAttribute,
    NTEnum,
    NTMatrix,
    NTMultiChannel,
    NTNameValue,
    NTNDArray,
    NTScalar,
    NTScalarArray,
    NTTable,
    ScalarT,
    String,
    UInt,
)


class TestSchema(ut.TestCase):
    def help_test(self, __type: type[Struct], *args, **kwargs):
        origin = unwrap_schema(__type)
        p4p_class = getattr(nt, origin.__name__)
        p4p_type = p4p_class.buildType(*args, **kwargs)
        schema = _p4p_types.from_p4p_type(p4p_type).schema
        self.assertEqual(schema, __type)

    def _help_test_no_builder(self, __type):
        """Round-trip via direct type conversion (no p4p.nt builder)."""
        dt = DataType(__type)
        p4p_type = _p4p_types.to_p4p_type(dt)
        schema = _p4p_types.from_p4p_type(p4p_type).schema
        self.assertEqual(schema, __type)

    def test_aggregate(self):
        self._help_test_no_builder(NTAggregate)

    def test_attribute(self):
        """NTAttribute round-trips through p4p types.

        NTAttribute.value is a variant union (ScalarT), which maps to p4p's
        "v" type code. This test verifies the round-trip without using p4p.nt
        because p4p does not expose a standalone NTAttribute builder.
        """
        dt = DataType(NTAttribute)
        p4p_type = _p4p_types.to_p4p_type(dt)
        self.assertEqual(p4p_type.getID(), "epics:nt/NTAttribute:1.0")
        # value field should be "v" (variant)
        p4p_fields = dict(p4p_type.items())
        self.assertEqual(p4p_fields["value"], "v")
        # round-trip
        rt = _p4p_types.from_p4p_type(p4p_type)
        self.assertEqual(rt.schema, NTAttribute)

    def test_enum(self):
        self.help_test(NTEnum)

    def test_matrix(self):
        self._help_test_no_builder(NTMatrix)

    def test_multichannel(self):
        for scalar in _p4p_types.scalar_to_p4p_code:
            if issubclass(scalar, Variant):
                continue
            array = Array[scalar]
            akey = _p4p_types.schema_to_p4p_type(array)
            self.help_test(NTMultiChannel[scalar], akey)

    def test_namevalue(self):
        self._help_test_no_builder(NTNameValue[Double])

    def test_ndarray(self):
        self.help_test(NTNDArray)

    def test_scalar(self):
        for scalar in get_subclasses(Scalar):
            if issubclass(scalar, Variant):
                continue
            # suppress only the code lookup: a KeyError raised inside
            # help_test is a real failure and must not be swallowed
            try:
                key = _p4p_types.scalar_to_p4p_code[scalar]
            except KeyError:
                continue
            self.help_test(
                NTScalar[scalar],
                key,
                valueAlarm=True,
                display=False,
                control=False,
                form=True,
            )

    def test_scalararray(self):
        for scalar in get_subclasses(Scalar):
            if issubclass(scalar, Variant):
                continue
            try:
                key = _p4p_types.scalar_to_p4p_code[scalar]
            except KeyError:
                continue
            akey = f"a{key}"

            p4p_type = nt.NTScalar.buildType(
                akey, valueAlarm=True, display=False, control=False, form=True
            )
            schema = _p4p_types.from_p4p_type(p4p_type).schema
            self.assertEqual(schema, NTScalarArray[scalar])

    def test_mixed_numeric_types_raise_value_error(self):
        """Non-compliant mixed numeric types fail with a clear error.

        A double PV with float control limits gives two candidate ScalarT
        substitutions; the matcher must report "schema not found" rather
        than leak a KeyError from the substitution machinery.
        """
        p4p_type = p4p.Type([
            ("value", "d"),
            ("timeStamp", ("S", "time_t", [
                ("secondsPastEpoch", "l"),
                ("nanoseconds", "i"),
                ("userTag", "i"),
            ])),
            ("control", ("S", "control_t", [
                ("limitLow", "f"),
                ("limitHigh", "f"),
                ("minStep", "d"),
            ])),
        ], id="epics:nt/NTScalar:1.0")
        with self.assertRaisesRegex(ValueError, "schema not found"):
            _p4p_types.from_p4p_type(p4p_type)

    def test_table(self):
        fields = {"columnA": Array[Int], "columnB": Array[String]}
        TableStruct = type_struct("TableStruct", fields)  # pylint: disable=invalid-name
        schema = NTTable[TableStruct]

        self.help_test(
            schema,
            columns=[
                ("columnA", "ai"),
                ("columnB", "as"),
            ],
        )

    def test_union_array(self):
        """Union array (Array[ScalarT]) round-trips through p4p as "av"."""
        dt = DataType(Array[ScalarT])
        self.assertIsInstance(dt, ArrayType)
        self.assertIsInstance(dt.field.data_type, VariantType)
        # p4p type code
        p4p_type = _p4p_types.to_p4p_type(dt)
        self.assertEqual(p4p_type, "av")
        # round-trip
        rt = _p4p_types.from_p4p_type(p4p_type)
        self.assertEqual(dt, rt)
        # subtyping: union array accepts concrete arrays
        self.assertGreaterEqual(dt, DataType(Array[Int]))
        self.assertFalse(DataType(Array[Int]) >= dt)

    def test_uri(self):
        fields = {"argA": UInt, "arg2": String}
        URIStruct = type_struct("URIStuct", fields)  # pylint: disable=invalid-name
        schema = NTURI[URIStruct]
        self.help_test(
            schema,
            [
                ("argA", "I"),
                ("arg2", "s"),
            ],
        )
