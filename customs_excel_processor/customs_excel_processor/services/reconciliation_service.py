from __future__ import annotations

from collections import Counter

from customs_excel_processor.models.schemas import ConflictItem, Record
from customs_excel_processor.utils.text_utils import comparable_value

COMPARE_FIELDS = [
    ("part_number", "part number"),
    ("qty", "qty"),
    ("unit_price", "unit price"),
    ("amount", "amount"),
    ("g_w", "g.w"),
    ("n_w", "n.w"),
    ("meas", "meas"),
]


class ReconciliationService:
    def reconcile(self, sheet1: list[Record], sheet2: list[Record]) -> tuple[list[Record], list[ConflictItem]]:
        conflicts: list[ConflictItem] = []
        index1 = self._index(sheet1, "sheet1", conflicts)
        index2 = self._index(sheet2, "sheet2", conflicts)

        descriptions1 = set(index1.keys())
        descriptions2 = set(index2.keys())

        only_in_sheet1 = sorted(descriptions1 - descriptions2)
        only_in_sheet2 = sorted(descriptions2 - descriptions1)

        for description in only_in_sheet1:
            conflicts.append(
                ConflictItem(
                    description=description,
                    conflict_type="missing_in_sheet2",
                    sheet1_value="present",
                    sheet2_value="missing",
                    explanation="Description exists in sheet1 but not in sheet2.",
                )
            )
        for description in only_in_sheet2:
            conflicts.append(
                ConflictItem(
                    description=description,
                    conflict_type="missing_in_sheet1",
                    sheet1_value="missing",
                    sheet2_value="present",
                    explanation="Description exists in sheet2 but not in sheet1.",
                )
            )

        merged_records: list[Record] = []
        for description in sorted(descriptions1 & descriptions2):
            left = index1[description]
            right = index2[description]
            for field_name, label in COMPARE_FIELDS:
                left_value = comparable_value(getattr(left, field_name))
                right_value = comparable_value(getattr(right, field_name))
                if left_value != right_value:
                    conflicts.append(
                        ConflictItem(
                            description=description,
                            conflict_type=f"field_mismatch:{field_name}",
                            sheet1_value=left_value,
                            sheet2_value=right_value,
                            explanation=f"Mismatch detected for {label}.",
                        )
                    )
            merged_records.append(left)
        return merged_records, conflicts

    def _index(self, records: list[Record], sheet_label: str, conflicts: list[ConflictItem]) -> dict[str, Record]:
        counts = Counter(record.description for record in records)
        duplicates = [description for description, count in counts.items() if count > 1]
        indexed: dict[str, Record] = {}
        for record in records:
            if record.description in duplicates:
                continue
            indexed[record.description] = record
        for description in duplicates:
            conflicts.append(
                ConflictItem(
                    description=description,
                    conflict_type=f"duplicate_description_in_{sheet_label}",
                    sheet1_value=sheet_label if sheet_label == "sheet1" else "",
                    sheet2_value=sheet_label if sheet_label == "sheet2" else "",
                    explanation=f"Description appears more than once in {sheet_label}; strict reconciliation cannot continue.",
                )
            )
        return indexed
