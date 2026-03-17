from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path

from customs_excel_processor.config import Settings
from customs_excel_processor.models.schemas import ClassifiedItem, HistoryUpdateRecord, RunArtifacts
from customs_excel_processor.parsers.dual_use_pdf import DualUsePDFRepository
from customs_excel_processor.parsers.excel_reader import InputExcelParser
from customs_excel_processor.parsers.history_repository import HistoryRepository
from customs_excel_processor.parsers.hscode_repository import HSCodeRepository
from customs_excel_processor.services.declaration_service import DeclarationElementsService
from customs_excel_processor.services.goods_classifier import GoodsClassifier
from customs_excel_processor.services.hscode_classifier import HSCodeClassifier
from customs_excel_processor.services.reconciliation_service import ReconciliationService
from customs_excel_processor.writers.conflict_writer import ConflictExcelWriter
from customs_excel_processor.writers.history_writer import HistoryUpdateWriter
from customs_excel_processor.writers.template_writer import TemplateWriter

logger = logging.getLogger(__name__)


class CustomsProcessingWorkflow:
    def __init__(
        self,
        settings: Settings,
        parser: InputExcelParser,
        goods_classifier: GoodsClassifier,
        hscode_classifier: HSCodeClassifier,
        declaration_service: DeclarationElementsService,
        reconciliation_service: ReconciliationService,
        history_repository: HistoryRepository,
        hscode_repository: HSCodeRepository,
        dual_use_repository: DualUsePDFRepository,
        template_writer: TemplateWriter,
        conflict_writer: ConflictExcelWriter,
        history_writer: HistoryUpdateWriter,
    ) -> None:
        self.settings = settings
        self.parser = parser
        self.goods_classifier = goods_classifier
        self.hscode_classifier = hscode_classifier
        self.declaration_service = declaration_service
        self.reconciliation_service = reconciliation_service
        self.history_repository = history_repository
        self.hscode_repository = hscode_repository
        self.dual_use_repository = dual_use_repository
        self.template_writer = template_writer
        self.conflict_writer = conflict_writer
        self.history_writer = history_writer

    def run(
        self,
        input_path: Path,
        template_path: Path,
        history_path: Path,
        hscode_path: Path,
        dual_use_pdf_path: Path,
        output_dir: Path,
    ) -> RunArtifacts:
        output_dir.mkdir(parents=True, exist_ok=True)
        task_id = uuid.uuid4().hex[:12]
        artifacts = RunArtifacts(task_id=task_id, output_dir=output_dir)
        start_time = datetime.now()

        logger.info("Task %s started at %s", task_id, start_time.isoformat())
        logger.info("Task %s inputs: input=%s template=%s history=%s hscode=%s dual_use_pdf=%s",
                    task_id, input_path, template_path, history_path, hscode_path, dual_use_pdf_path)

        self.history_repository.load(history_path, self.settings.history_sheet_name)
        self.hscode_repository.load(hscode_path, self.settings.hscode_sheet_name)
        self.dual_use_repository.load(dual_use_pdf_path)

        sheet1_records, sheet2_records = self.parser.parse_input_workbook(input_path)
        merged_records, conflicts = self.reconciliation_service.reconcile(sheet1_records, sheet2_records)
        artifacts.item_count = len(merged_records)
        artifacts.conflict_count = len(conflicts)

        if conflicts:
            conflict_path = output_dir / f"{task_id}_conflicts.xlsx"
            self.conflict_writer.write(conflicts, conflict_path)
            artifacts.conflict_path = conflict_path
            logger.warning("Task %s stopped because conflicts were found. conflict_count=%s", task_id, len(conflicts))
            return artifacts

        classified_items: list[ClassifiedItem] = []
        history_updates: list[HistoryUpdateRecord] = []
        now = datetime.now()

        for record in merged_records:
            goods_result = self.goods_classifier.infer_goods(record.description)
            record.goods = goods_result.goods

            try:
                hscode, source, matching_strategy, yellow, history_hint = self.hscode_classifier.classify(record, goods_result.goods)
            except Exception as exc:
                logger.exception("Failed to classify HS code for description=%s: %s", record.description, exc)
                hscode = ""
                source = "pending"
                matching_strategy = "classification_error"
                yellow = False
                history_hint = None

            dual_use_flag = self.dual_use_repository.lookup(hscode)
            declaration_elements, declaration_source = self.declaration_service.resolve(
                goods=goods_result.goods,
                description=record.description,
                hscode=hscode,
                history_hint=history_hint,
            )

            item = ClassifiedItem(
                record=record,
                goods_result=goods_result,
                hscode=hscode,
                hscode_source=source,
                matching_strategy=matching_strategy,
                yellow_highlight_required=yellow,
                declaration_elements=declaration_elements,
                declaration_source=declaration_source,
                dual_use_flag=dual_use_flag,
                previous_history_record=history_hint or self.history_repository.find_exact_description(record.description),
                classification_status="ok" if hscode else "pending",
            )
            classified_items.append(item)
            self._log_item(item)

            update = self._build_history_update(item, now)
            if update:
                history_updates.append(update)

        final_template_path = output_dir / f"{task_id}_completed_{template_path.name}"
        declaration_sheet_count = self.template_writer.write(template_path, final_template_path, classified_items)
        history_updates_path = output_dir / f"{task_id}_history_updates.xlsx"
        self.history_writer.write(history_updates, history_updates_path)

        artifacts.final_template_path = final_template_path
        artifacts.history_updates_path = history_updates_path
        artifacts.declaration_sheet_count = declaration_sheet_count

        logger.info(
            "Task %s finished at %s item_count=%s conflict_count=%s declaration_sheet_count=%s history_updates=%s",
            task_id,
            datetime.now().isoformat(),
            len(classified_items),
            len(conflicts),
            declaration_sheet_count,
            len(history_updates),
        )
        return artifacts

    def _build_history_update(self, item: ClassifiedItem, current_time: datetime) -> HistoryUpdateRecord | None:
        previous = self.history_repository.find_exact_description(item.record.description)
        if previous is None:
            return HistoryUpdateRecord(
                description=item.record.description,
                goods=item.goods_result.goods,
                hscode=item.hscode,
                declaration_elements=item.declaration_elements,
                dual_use_flag=item.dual_use_flag,
                source=item.hscode_source,
                yellow_highlight_required=item.yellow_highlight_required,
                matching_strategy=item.matching_strategy,
                previous_record_date=None,
                current_run_date=current_time,
                action_type="new",
            )
        if previous.hscode != item.hscode or previous.dual_use_flag != item.dual_use_flag:
            return HistoryUpdateRecord(
                description=item.record.description,
                goods=item.goods_result.goods,
                hscode=item.hscode,
                declaration_elements=item.declaration_elements,
                dual_use_flag=item.dual_use_flag,
                source=item.hscode_source,
                yellow_highlight_required=item.yellow_highlight_required,
                matching_strategy=item.matching_strategy,
                previous_record_date=previous.updated_at or previous.created_at,
                current_run_date=current_time,
                action_type="updated",
            )
        return None

    @staticmethod
    def _log_item(item: ClassifiedItem) -> None:
        logger.info(
            "Item description=%s goods=%s goods_confidence=%s hscode=%s source=%s yellow=%s dual_use=%s declaration_source=%s",
            item.record.description,
            item.goods_result.goods,
            item.goods_result.confidence,
            item.hscode,
            item.hscode_source,
            item.yellow_highlight_required,
            item.dual_use_flag,
            item.declaration_source,
        )
