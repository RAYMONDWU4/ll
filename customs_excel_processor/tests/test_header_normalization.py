import pandas as pd

from customs_excel_processor.parsers.excel_reader import InputExcelParser


def test_amount_qty_alias_is_mapped_to_qty() -> None:
    parser = InputExcelParser()
    frame = pd.DataFrame(
        [
            {
                "Description": "ABC",
                "Amount/Кол-во(pcs/шт)": 10,
            }
        ]
    )

    records = parser._parse_sheet(frame, "sheet1")

    assert records[0].qty == 10
