"""Agentic orchestrator: plan -> generate -> metrics -> validate -> LLM -> report."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd

from src.agent.facts import build_facts, facts_to_json
from src.analytics.metrics import compute_monthly_metrics, save_metrics
from src.analytics.validation import ValidationResult, run_validation
from src.config import MONTHLY_METRICS_CSV, REPORT_MD, SUBSCRIPTIONS_CSV
from src.data.generator import generate_subscriptions, save_subscriptions
from src.llm.openrouter_client import generate_narrative
from src.report.render import assemble_report, save_report

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    subscriptions: pd.DataFrame
    metrics: pd.DataFrame
    validation: ValidationResult
    facts: dict
    report_path: str
    narrative_source: str


class ReportingAgent:
    def __init__(self, seed: int = 42, *, use_llm: bool = True):
        self.seed = seed
        self.use_llm = use_llm

    def run(self, *, llm_only: bool = False) -> PipelineResult:
        if llm_only:
            return self._run_llm_only()

        self._step_plan()
        subscriptions = self._step_generate_data()
        metrics = self._step_compute_metrics(subscriptions)
        validation = self._step_validate(subscriptions, metrics)
        return self._finish_pipeline(subscriptions, metrics, validation)

    def _run_llm_only(self) -> PipelineResult:
        logger.info("[agent:llm_only] Loading existing CSV artifacts")
        if not SUBSCRIPTIONS_CSV.exists():
            raise FileNotFoundError(f"Missing {SUBSCRIPTIONS_CSV}. Run full pipeline first.")
        subscriptions = pd.read_csv(SUBSCRIPTIONS_CSV)
        metrics = (
            pd.read_csv(MONTHLY_METRICS_CSV)
            if MONTHLY_METRICS_CSV.exists()
            else compute_monthly_metrics(subscriptions)
        )
        validation = self._step_validate(subscriptions, metrics)
        return self._finish_pipeline(subscriptions, metrics, validation)

    def _finish_pipeline(
        self,
        subscriptions: pd.DataFrame,
        metrics: pd.DataFrame,
        validation: ValidationResult,
    ) -> PipelineResult:
        facts = build_facts(metrics, validation)

        if not validation.passed:
            logger.error("Critical validation failed; using template narrative only.")
            narrative, source = generate_narrative(facts_to_json(facts), use_llm=False)
        else:
            narrative, source = generate_narrative(
                facts_to_json(facts), use_llm=self.use_llm
            )

        report_body = assemble_report(narrative, metrics, validation, source)
        save_report(report_body, REPORT_MD)

        return PipelineResult(
            subscriptions=subscriptions,
            metrics=metrics,
            validation=validation,
            facts=facts,
            report_path=str(REPORT_MD),
            narrative_source=source,
        )

    def _step_plan(self) -> None:
        logger.info(
            "[agent:plan] Pipeline: generate -> metrics -> validate -> facts -> LLM -> report"
        )

    def _step_generate_data(self) -> pd.DataFrame:
        logger.info("[agent:generate_data] seed=%s", self.seed)
        df = generate_subscriptions(seed=self.seed)
        save_subscriptions(df, SUBSCRIPTIONS_CSV)
        logger.info("[agent:generate_data] saved %s rows to %s", len(df), SUBSCRIPTIONS_CSV)
        return df

    def _step_compute_metrics(self, subscriptions: pd.DataFrame) -> pd.DataFrame:
        logger.info("[agent:compute_metrics]")
        metrics = compute_monthly_metrics(subscriptions)
        save_metrics(metrics, MONTHLY_METRICS_CSV)
        return metrics

    def _step_validate(
        self, subscriptions: pd.DataFrame, metrics: pd.DataFrame
    ) -> ValidationResult:
        logger.info("[agent:validate]")
        result = run_validation(subscriptions, metrics)
        for issue in result.issues:
            logger.info("  [%s] %s: %s", issue.severity, issue.check, issue.message)
        return result
