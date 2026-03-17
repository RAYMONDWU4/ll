from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from customs_excel_processor.config import get_settings
from customs_excel_processor.parsers.dual_use_pdf import DualUsePDFRepository
from customs_excel_processor.parsers.excel_reader import InputExcelParser
from customs_excel_processor.parsers.history_repository import HistoryRepository
from customs_excel_processor.parsers.hscode_repository import HSCodeRepository
from customs_excel_processor.services.declaration_service import DeclarationElementsService
from customs_excel_processor.services.goods_classifier import GoodsClassifier
from customs_excel_processor.services.hscode_classifier import HSCodeClassifier
from customs_excel_processor.services.llm_client import LLMClient
from customs_excel_processor.services.reconciliation_service import ReconciliationService
from customs_excel_processor.services.workflow import CustomsProcessingWorkflow
from customs_excel_processor.utils.logging_utils import configure_logging
from customs_excel_processor.writers.conflict_writer import ConflictExcelWriter
from customs_excel_processor.writers.history_writer import HistoryUpdateWriter
from customs_excel_processor.writers.template_writer import TemplateWriter


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Automate customs Excel processing.")
    parser.add_argument("--input", required=True, help="Input Excel file path, e.g. 箱单.xlsx")
    parser.add_argument("--template", required=True, help="Template Excel file path, e.g. M244-25第一票.xls")
    parser.add_argument("--history", required=True, help="History library Excel file path")
    parser.add_argument("--hscode", required=True, help="HS code library Excel file path")
    parser.add_argument("--dual-use-pdf", required=True, help="Dual-use catalogue PDF path")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = get_settings()
    output_dir = Path(args.output_dir)
    task_id = "bootstrap"
    log_path = configure_logging(settings.log_level, output_dir / "logs", task_id)
    logger = logging.getLogger(__name__)
    logger.info("Bootstrap logger created at %s", log_path)

    parser = InputExcelParser()
    history_repository = HistoryRepository(parser=parser, fuzzy_match_threshold=settings.fuzzy_match_threshold)
    hscode_repository = HSCodeRepository(parser=parser)
    dual_use_repository = DualUsePDFRepository()
    llm_client = LLMClient(settings)
    goods_classifier = GoodsClassifier(llm_client)
    hscode_classifier = HSCodeClassifier(history_repository, hscode_repository, llm_client)
    declaration_service = DeclarationElementsService(history_repository, llm_client)
    workflow = CustomsProcessingWorkflow(
        settings=settings,
        parser=parser,
        goods_classifier=goods_classifier,
        hscode_classifier=hscode_classifier,
        declaration_service=declaration_service,
        reconciliation_service=ReconciliationService(),
        history_repository=history_repository,
        hscode_repository=hscode_repository,
        dual_use_repository=dual_use_repository,
        template_writer=TemplateWriter(),
        conflict_writer=ConflictExcelWriter(),
        history_writer=HistoryUpdateWriter(),
    )

    try:
        artifacts = workflow.run(
            input_path=Path(args.input),
            template_path=Path(args.template),
            history_path=Path(args.history),
            hscode_path=Path(args.hscode),
            dual_use_pdf_path=Path(args.dual_use_pdf),
            output_dir=output_dir,
        )
    except Exception as exc:
        logger.exception("Processing failed: %s", exc)
        print("Processing failed. Check logs for details.", file=sys.stderr)
        return 1

    if artifacts.conflict_path:
        print(f"Conflict detected. Output written to: {artifacts.conflict_path}")
        return 2

    print(f"Completed template: {artifacts.final_template_path}")
    print(f"History updates: {artifacts.history_updates_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
