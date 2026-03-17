from decimal import Decimal

from customs_excel_processor.models.schemas import Record
from customs_excel_processor.services.reconciliation_service import ReconciliationService


def test_reconcile_detects_missing_description() -> None:
    service = ReconciliationService()
    sheet1 = [Record(description="ABC", part_number="P1")]
    sheet2 = [Record(description="XYZ", part_number="P1")]

    merged, conflicts = service.reconcile(sheet1, sheet2)

    assert merged == []
    assert len(conflicts) == 2


def test_reconcile_detects_field_mismatch() -> None:
    service = ReconciliationService()
    sheet1 = [Record(description="ABC", qty=Decimal("1"), part_number="P1")]
    sheet2 = [Record(description="ABC", qty=Decimal("2"), part_number="P1")]

    _, conflicts = service.reconcile(sheet1, sheet2)

    assert any(item.conflict_type == "field_mismatch:qty" for item in conflicts)
