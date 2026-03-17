import unittest as ut

import p4p  # type:ignore
import p4p.nt  # type:ignore

from csml_data.convert import _arrow_types, _p4p_types, p4p2arrow
from csml_data.schema import _datamodel as dm
from csml_data.schema.data_type import DataType, type_struct
from csml_data.schema.normative_types import (
    NTURI,
    Double,
    Int,
    NTEnum,
    NTMultiChannel,
    # NTNDArray,
    NTScalar,
    NTTable,
    String,
    UInt,
)


class Testp4p2arrow(ut.TestCase):
    def test_NtScalar(self):

        # from schema:
        data_type: DataType = DataType(NTScalar[Double])
        # p4p_type = _p4p_types.from_data_type(data_type)

        # from p4p
        p4p_type_1 = p4p.nt.NTScalar.buildType(
            "d", display=True, control=True, valueAlarm=True, form=True
        )
        data_type_1 = _p4p_types.from_p4p_type(p4p_type_1)
        self.assertEqual(data_type, data_type_1)

        # arrow_type
        arrow_type = _arrow_types.to_arrow_type(data_type)
        data_type_2 = _arrow_types.from_arrow_type(arrow_type)
        self.assertEqual(data_type, data_type_2)

        # value
        # p4p_value_1 = p4p_type()
        convertor = p4p2arrow.converter[data_type]
        self.assertTrue(isinstance(convertor, p4p2arrow.StructConverter))
        #  arrow_value = convertor.p4p2arrow_scalar(p4p_value_1)
        # p4p_value_2 = convertor.arrow_scalar2p4p(arrow_value)
        # self.assertEqual(p4p_value_1, p4p_value_2)

    def testNTEnum(self):

        # from schema:
        data_type = DataType(NTEnum)
        # p4p_type = _p4p_types.from_data_type(data_type)

        # from p4p
        p4p_type_1 = p4p.nt.NTEnum.buildType()
        data_type_1 = _p4p_types.from_p4p_type(p4p_type_1)
        self.assertEqual(data_type, data_type_1)

        # arrow_type
        arrow_type = _arrow_types.to_arrow_type(data_type)
        data_type_2 = _arrow_types.from_arrow_type(arrow_type)
        self.assertEqual(data_type, data_type_2)

        # value
        # p4p_value_1 = p4p_type()
        # convertor = p4p2arrow.converter[data_type]
        # arrow_value = convertor.p4p2arrow_scalar(p4p_value_1)
        # p4p_value_2 = convertor.arrow_scalar2p4p(arrow_value)
        # self.assertEqual(p4p_value_1, p4p_value_2)

    def testNTTable(self):

        # from schema
        fields = {"columnA": dm.Array[Int], "columnB": dm.Array[String]}
        TableStruct = type_struct("TableStruct", fields)
        data_type = DataType(NTTable[TableStruct])
        # p4p_type = _p4p_types.from_data_type(data_type)

        # from p4p
        p4p_type_1 = p4p.nt.NTTable.buildType(
            columns=[
                ("columnA", "ai"),
                ("columnB", "as"),
            ]
        )

        data_type_1 = _p4p_types.from_p4p_type(p4p_type_1)
        self.assertEqual(data_type, data_type_1)

        # arrow_type
        arrow_type = _arrow_types.to_arrow_type(data_type)
        data_type_2 = _arrow_types.from_arrow_type(arrow_type)
        self.assertEqual(data_type, data_type_2)

        # value
        # value = dict(
        #    labels=["a_label", "b_label", "c_label"],
        #    value=dict(columnA=[1, 3, 4], columnB=["a", "b", "c"]),
        # )
        # p4p_value = p4p_type(value)
        # convertor = p4p2arrow.converter[data_type]
        # arrow_value = convertor.p4p2arrow_scalar(p4p_value)
        # p4p_value_1 = convertor.arrow_scalar2p4p(arrow_value)
        # self.assertEqual(p4p_value_1, p4p_value_2)

    def testNTURI(self):

        # from schema
        URIStruct = type_struct("URIStuct", {"argA": UInt, "arg2": String})
        data_type = DataType(NTURI[URIStruct])
        # p4p_type = _p4p_types.from_data_type(data_type)

        # from p4p
        p4p_type_1 = p4p.nt.NTURI.buildType(
            [
                ("argA", "I"),
                ("arg2", "s"),
            ]
        )
        data_type_1 = _p4p_types.from_p4p_type(p4p_type_1)
        self.assertEqual(data_type_1, data_type)

        # arrow_type
        arrow_type = _arrow_types.to_arrow_type(data_type)
        data_type_2 = _arrow_types.from_arrow_type(arrow_type)
        self.assertEqual(data_type, data_type_2)

        # value
        # p4p_value = p4p_type({"query": {"argA": 7, "arg2": "text"}})
        # convertor = p4p2arrow.converter[data_type]
        # arrow_value = convertor.p4p2arrow_scalar(p4p_value)
        # p4p_value_1 = convertor.arrow_scalar2p4p(arrow_value)
        # self.assertEqual(p4p_value, p4p_value_1)

    def testNTMultiChannel(self):
        # from schema:
        data_type = DataType(NTMultiChannel[Int])
        # p4p_type = _p4p_types.from_data_type(data_type)

        # from p4p
        p4p_type_1 = p4p.nt.NTMultiChannel.buildType("ai")
        data_type_1 = _p4p_types.from_p4p_type(p4p_type_1)
        self.assertEqual(data_type, data_type_1)

        # arrow_type
        arrow_type = _arrow_types.to_arrow_type(data_type)
        data_type_2 = _arrow_types.from_arrow_type(arrow_type)
        self.assertEqual(data_type, data_type_2)

        # p4p_value = p4p_type(dict(value=[1, 2, 3], channelName=["a", "b", "c"]))
        # convertor = p4p2arrow.converter[data_type]
        # arrow_value = convertor.p4p2arrow_scalar(p4p_value)
        # p4p_value_1 = convertor.arrow_scalar2p4p(arrow_value)
        # self.assertEqual(p4p_value_1, p4p_value_2)
