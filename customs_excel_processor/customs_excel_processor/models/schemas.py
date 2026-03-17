from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class Record(BaseModel):
    part_number: str = ""
    description: str
    qty: Optional[Decimal] = None
    unit_price: Optional[Decimal] = None
    amount: Optional[Decimal] = None
    g_w: Optional[Decimal] = Field(default=None, alias="g.w")
    n_w: Optional[Decimal] = Field(default=None, alias="n.w")
    meas: Optional[Decimal] = None
    goods: Optional[str] = None

    model_config = {"populate_by_name": True}


class ConflictItem(BaseModel):
    description: str
    conflict_type: str
    sheet1_value: str
    sheet2_value: str
    explanation: str


class GoodsInferenceResult(BaseModel):
    goods: str
    confidence: float = 0.0
    reasoning: str = ""


class HSCodeSelectionResult(BaseModel):
    selected_hscode: Optional[str] = None
    confidence: float = 0.0
    reasoning: str = ""
    selected_from_candidates: bool = False


class DeclarationElementsResult(BaseModel):
    declaration_elements: str = ""
    confidence: float = 0.0
    reasoning: str = ""


class HistoryRecord(BaseModel):
    description: str
    goods: str = ""
    hscode: str = ""
    declaration_elements: str = ""
    dual_use_flag: str = ""
    source: str = ""
    yellow_highlight_required: bool = False
    matching_strategy: str = ""
    updated_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class ClassifiedItem(BaseModel):
    record: Record
    goods_result: GoodsInferenceResult
    hscode: str = ""
    hscode_source: str = ""
    matching_strategy: str = ""
    yellow_highlight_required: bool = False
    declaration_elements: str = ""
    declaration_source: str = ""
    dual_use_flag: str = ""
    previous_history_record: Optional[HistoryRecord] = None
    classification_status: Literal["ok", "pending"] = "ok"
    notes: list[str] = Field(default_factory=list)


class HistoryUpdateRecord(BaseModel):
    description: str
    goods: str
    hscode: str
    declaration_elements: str
    dual_use_flag: str
    source: str
    yellow_highlight_required: bool
    matching_strategy: str
    previous_record_date: Optional[datetime] = None
    current_run_date: datetime
    action_type: Literal["new", "updated"]


class RunArtifacts(BaseModel):
    task_id: str
    output_dir: Path
    final_template_path: Optional[Path] = None
    history_updates_path: Optional[Path] = None
    conflict_path: Optional[Path] = None
    declaration_sheet_count: int = 0
    item_count: int = 0
    conflict_count: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
