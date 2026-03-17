# pylint: disable=missing-class-docstring, too-few-public-methods, missing-function-docstring, missing-module-docstring
import contextlib
import unittest as ut

from p4p import nt  # type: ignore

from csml_data.convert import _p4p_types
from csml_data.schema._datamodel import Array, Scalar, Struct, Variant
from csml_data.schema._utils import get_subclasses
from csml_data.schema.data_type import unwrap_schema, type_struct
from csml_data.schema.normative_types import (
    NTURI,
    Int,
    # NTAggregate,
    # NTAttribute,
    NTEnum,
    # NTMatrix,
    NTMultiChannel,
    # NTNameValue,
    NTNDArray,
    NTScalar,
    NTScalarArray,
    NTTable,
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

    # def test_aggregate(self):
    #     self.help_test(NTAggregate)

    # def test_attribute(self):
    #     self.help_test(NTAttribute)

    def test_enum(self):
        self.help_test(NTEnum)

    # def test_matrix(self):
    #     self.help_test(NTMatrix)

    def test_multichannel(self):
        for scalar in _p4p_types.scalar_to_p4p_code:
            if issubclass(scalar, Variant):
                continue
            array = Array[scalar]
            akey = _p4p_types.schema_to_p4p_type(array)
            self.help_test(NTMultiChannel[scalar], akey)

    # def test_namevalue(self):
    #     self.help_test(NTNameValue)

    def test_ndarray(self):
        self.help_test(NTNDArray)

    def test_scalar(self):
        for scalar in get_subclasses(Scalar):
            if issubclass(scalar, Variant):
                continue
            with contextlib.suppress(KeyError):
                key = _p4p_types.scalar_to_p4p_code[scalar]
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
            with contextlib.suppress(KeyError):
                key = _p4p_types.scalar_to_p4p_code[scalar]
                akey = f"a{key}"

                p4p_type = nt.NTScalar.buildType(
                    akey, valueAlarm=True, display=False, control=False, form=True
                )
                schema = _p4p_types.from_p4p_type(p4p_type).schema
                self.assertEqual(schema, NTScalarArray[scalar])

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
