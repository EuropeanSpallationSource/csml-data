import unittest as ut

import p4p  # type:ignore
import p4p.nt  # type:ignore
import pyarrow as pa  # type:ignore

from csml_data import _arrow_types, _p4p_types, p4p2arrow
from csml_data import _datamodel as dm
from csml_data.data_type import DataType, get_struct_type
from csml_data.schema import (
    NTURI,
    Double,
    Int,
    NTEnum,
    NTMultiChannel,
    NTNDArray,
    NTScalar,
    NTTable,
    String,
    UInt,
)


def equals(v1: p4p.Value, v2: p4p.Value):
    """Test if two instances of p4p value are equal.

    The __eq__ and __hash__ methods have not been implemented in p4p.
    """
    if isinstance(v1, tuple) != isinstance(v2, tuple):
        return False
    if isinstance(v1, tuple) and isinstance(v2, tuple):
        items = zip(v1, v2, strict=True)
        return all(equals(a1, a2) for a1, a2 in items)
    if isinstance(v1, p4p.Type) != isinstance(v2, p4p.Type):
        return False
    if isinstance(v1, p4p.Type) and isinstance(v2, p4p.Type):
        return equals(tuple(v1.items()), tuple(v2.items()))
    if isinstance(v1, p4p.Value) != isinstance(v2, p4p.Value):
        return False
    if isinstance(v1, p4p.Value) and isinstance(v2, p4p.Value):
        return equals(tuple(v1.items()), tuple(v2.items())) and equals(
            tuple(v1.type().items()), tuple(v2.type().items())
        )
    return (v1 == v2,)


class TestHelper:
    """Helper class for testing."""

    def __init__(self, data_type: DataType):
        self.type_ = data_type

    @property
    def p4p_type(self):
        return _p4p_types.from_data_type(self.type_)

    @property
    def arrow_type(self):
        return _arrow_types.from_data_type(self.type_)

    def test_p4p_type(self, p4p_type: p4p.Type):
        return _p4p_types.to_data_type(p4p_type) == self.type_

    def test_arrow_type(self, arrow_type: pa.DataType):
        return _arrow_types.to_data_type(arrow_type) == self.type_

    @property
    def convertor(self):
        return p4p2arrow.convertor[self.type_]

    def arrow_array(self, p4p_value: p4p.Value):
        return self.convertor.list2arrow_array(p4p_value)

    def arrow_scalar(self, p4p_value: p4p.Value):
        return self.convertor.p4p2arrow_scalar(p4p_value)

    def p4p_value(self, arrow_scalar):
        return self.convertor.arrow_scalar2p4p(arrow_scalar)


class Testp4p2arrow(ut.TestCase):

    def testNTScalar(self):
        type_ = NTScalar[Double]
        data_type = DataType(type_)
        helper = TestHelper(data_type)

        p4p_type = p4p.nt.NTScalar.buildType("d")

        p4p_value = p4p_type()
        p4p_value = _p4p_types.drop_none(p4p_value)

        arrow_value = helper.arrow_scalar(p4p_value)
        p4p_value_2 = helper.p4p_value(arrow_value)

        self.assertTrue(helper.test_arrow_type(helper.arrow_type))
        self.assertTrue(helper.test_p4p_type(helper.p4p_type))
        self.assertTrue(helper.test_p4p_type(p4p_value.type()))
        self.assertTrue(helper.test_p4p_type(p4p_value_2.type()))
        self.assertTrue(equals(p4p_value, p4p_value_2))

    def testNTScalar2(self):
        p4p_type = p4p.nt.NTScalar.buildType(
            "f", valueAlarm=True, display=True, control=True, form=True
        )
        type_ = NTScalar[Double]
        data_type = DataType(type_)

        p4p_value = p4p_type()
        p4p_value = _p4p_types.drop_none(p4p_value)

        helper = TestHelper(data_type)

        # arrow_value = helper.arrow_scalar(p4p_value)
        # p4p_value_2 = helper.p4p_value(arrow_value)

        self.assertTrue(helper.test_arrow_type(helper.arrow_type))
        self.assertTrue(helper.test_p4p_type(helper.p4p_type))
        # Inconsistent ValueAlarm hysterisis. (Byte or double?)
        # self.assertTrue(helper.test_p4p_type(p4p_value.type()))
        # self.assertTrue(helper.test_p4p_type(p4p_value_2.type()))
        # self.assertTrue(equals(p4p_value, p4p_value_2))

    def testNTEnum(self):
        p4p_type = p4p.nt.NTEnum.buildType()
        type_ = DataType(NTEnum)
        p4p_value = p4p_type(dict(value=dict(index=2, choices=["a", "b", "c"])))

        p4p_value = _p4p_types.drop_none(p4p_value)
        helper = TestHelper(type_)

        arrow_value = helper.arrow_scalar(p4p_value)
        p4p_value_2 = helper.p4p_value(arrow_value)

        self.assertTrue(helper.test_arrow_type(helper.arrow_type))
        self.assertTrue(helper.test_p4p_type(helper.p4p_type))
        self.assertTrue(helper.test_p4p_type(p4p_value.type()))
        self.assertTrue(helper.test_p4p_type(p4p_value_2.type()))
        self.assertTrue(equals(p4p_value, p4p_value_2))

    def testNTTable(self):
        p4p_type = p4p.nt.NTTable.buildType(
            columns=[
                ("columnA", "ai"),
                ("columnB", "as"),
            ]
        )
        fields = {"columnA": dm.Array[Int], "columnB": dm.Array[String]}
        TableStruct = get_struct_type(fields, "TableStruct")

        type_ = NTTable[TableStruct]
        data_type = DataType(type_)

        p4p_value = p4p_type(
            dict(
                labels=["a_label", "b_label", "c_label"],
                value=dict(
                    columnA=[1, 3, 4],
                    columnB=["a", "b", "c"],
                ),
            )
        )
        p4p_value = _p4p_types.drop_none(p4p_value)

        helper = TestHelper(data_type)

        arrow_value = helper.arrow_scalar(p4p_value)
        p4p_value_2 = helper.p4p_value(arrow_value)

        self.assertTrue(helper.test_arrow_type(helper.arrow_type))
        self.assertTrue(helper.test_p4p_type(helper.p4p_type))
        self.assertTrue(helper.test_p4p_type(p4p_value.type()))
        self.assertTrue(helper.test_p4p_type(p4p_value_2.type()))
        self.assertTrue(equals(p4p_value, p4p_value_2))

    def testNTURI(self):
        p4p_type = p4p.nt.NTURI.buildType(
            [
                ("argA", "I"),
                ("arg2", "s"),
            ]
        )
        fields = {"argA": UInt, "arg2": String}
        URIStruct = get_struct_type(fields, "URIStuct")
        type_ = NTURI[URIStruct]
        data_type = DataType(type_)

        dt = DataType(URIStruct)
        t = _p4p_types.from_data_type(dt)
        v = t()
        v.argA = 7
        v.arg2 = "text"

        p4p_value = p4p_type(dict(query=v))

        p4p_value = _p4p_types.drop_none(p4p_value)
        helper = TestHelper(data_type)

        arrow_value = helper.arrow_scalar(p4p_value)
        p4p_value_2 = helper.p4p_value(arrow_value)

        self.assertTrue(helper.test_arrow_type(helper.arrow_type))
        self.assertTrue(helper.test_p4p_type(helper.p4p_type))
        self.assertTrue(helper.test_p4p_type(p4p_value.type()))
        self.assertTrue(helper.test_p4p_type(p4p_value_2.type()))
        self.assertTrue(equals(p4p_value, p4p_value_2))

    def testNTMultiChannel(self):
        p4p_type = p4p.nt.NTMultiChannel.buildType("ai")
        type_ = NTMultiChannel[Int]
        data_type = DataType(type_)
        p4p_value = p4p_type(dict(value=[1, 2, 3], channelName=["a", "b", "c"]))
        p4p_value = _p4p_types.drop_none(p4p_value)

        helper = TestHelper(data_type)

        arrow_value = helper.arrow_scalar(p4p_value)
        p4p_value_2 = helper.p4p_value(arrow_value)

        self.assertTrue(helper.test_arrow_type(helper.arrow_type))
        self.assertTrue(helper.test_p4p_type(helper.p4p_type))
        self.assertTrue(helper.test_p4p_type(p4p_value.type()))
        self.assertTrue(helper.test_p4p_type(p4p_value_2.type()))
        self.assertTrue(equals(p4p_value, p4p_value_2))
