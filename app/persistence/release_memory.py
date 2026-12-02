
from datetime import datetime, timezone

from langgraph.store.base import BaseStore

from app.models.release_report import ReleaseReport


class ReleaseMemory:
    """
    Stores completed release assessments across
    investigation threads.

    Historical memory is advisory context only.
    It must not override current release evidence.
    """

    ROOT_NAMESPACE = "releases"

    def __init__(self, store: BaseStore):

        self.store = store

    def namespace(
        self,
        service_name: str,
    ) -> tuple[str, str]:

        return (
            self.ROOT_NAMESPACE,
            service_name,
        )

    def save(
        self,
        thread_id: str,
        report: ReleaseReport,
    ) -> dict:

        value = {
            "thread_id": thread_id,
            "release_id": report.release_id,
            "service_name": report.service_name,
            "version": report.version,
            "recommendation": (
                report.recommendation.value
            ),
            "risk_level": report.risk_level.value,
            "blocker_ids": sorted(
                finding.policy_id
                for finding in report.blockers
            ),
            "condition_ids": sorted(
                finding.policy_id
                for finding in report.conditions
            ),
            "human_review_required": (
                report.human_review_required
            ),
            "record_type": "ADVISORY_ASSESSMENT",
            "recorded_at": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        self.store.put(
            self.namespace(report.service_name),
            thread_id,
            value,
        )

        return value

    def get(
        self,
        service_name: str,
        thread_id: str,
    ) -> dict | None:

        item = self.store.get(
            self.namespace(service_name),
            thread_id,
        )

        if item is None:

            return None

        return item.value

    def search(
        self,
        service_name: str,
        limit: int = 20,
    ) -> list[dict]:

        items = self.store.search(
            self.namespace(service_name),
            limit=limit,
        )

        return [
            item.value
            for item in items
        ]

    def delete(
        self,
        service_name: str,
        thread_id: str,
    ) -> None:

        self.store.delete(
            self.namespace(service_name),
            thread_id,
        )
