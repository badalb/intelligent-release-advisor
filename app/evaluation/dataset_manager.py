
import hashlib
import json

from pathlib import Path

from langsmith import Client

from app.models.release_evidence import (
    ReleaseEvidence,
    ReleaseDecision,
)


class DatasetManager:

    def __init__(
        self,
        client: Client,
    ):

        self.client = client

    def load_examples(
        self,
        path: Path,
    ) -> list[dict]:

        raw = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )

        if not isinstance(raw, list):

            raise ValueError(
                "Evaluation dataset must be "
                "a JSON array."
            )

        examples = []

        seen = set()

        for item in raw:

            release = (
                ReleaseEvidence.model_validate(
                    item["inputs"]["release"]
                )
            )

            if release.release_id in seen:

                raise ValueError(
                    f"Duplicate release: "
                    f"{release.release_id}"
                )

            seen.add(
                release.release_id
            )

            outputs = item["outputs"]

            decision = ReleaseDecision(
                outputs["expected_decision"]
            )

            blockers = sorted(
                outputs["expected_blockers"]
            )

            conditions = sorted(
                outputs["expected_conditions"]
            )

            if len(blockers) != len(set(blockers)):

                raise ValueError(
                    "Duplicate expected blockers."
                )

            if len(conditions) != len(set(conditions)):

                raise ValueError(
                    "Duplicate expected conditions."
                )

            examples.append({
                "inputs": {
                    "release": release.model_dump(
                        mode="json"
                    )
                },

                "outputs": {
                    "expected_decision": (
                        decision.value
                    ),
                    "expected_blockers": blockers,
                    "expected_conditions": conditions,
                },

                "metadata": {
                    "release_id": release.release_id,
                    "split": "development",
                },
            })

        if not examples:

            raise ValueError(
                "Evaluation dataset is empty."
            )

        return examples

    def fingerprint(
        self,
        examples: list[dict],
    ) -> str:

        content = json.dumps(
            examples,
            sort_keys=True,
            separators=(",", ":"),
        )

        return hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()[:12]

    def create_or_get_dataset(
        self,
        base_name: str,
        examples: list[dict],
    ):

        fingerprint = self.fingerprint(
            examples
        )

        dataset_name = (
            f"{base_name}-dev-{fingerprint}"
        )

        if self.client.has_dataset(
            dataset_name=dataset_name
        ):

            dataset = self.client.read_dataset(
                dataset_name=dataset_name
            )

            existing = list(
                self.client.list_examples(
                    dataset_id=dataset.id
                )
            )

            expected_content = sorted(
                json.dumps(
                    {
                        "inputs": item["inputs"],
                        "outputs": item["outputs"],
                    },
                    sort_keys=True,
                )
                for item in examples
            )

            actual_content = sorted(
                json.dumps(
                    {
                        "inputs": item.inputs,
                        "outputs": item.outputs,
                    },
                    sort_keys=True,
                )
                for item in existing
            )

            if actual_content != expected_content:

                raise ValueError(
                    "Existing LangSmith dataset "
                    "does not match local examples."
                )

            return dataset

        dataset = self.client.create_dataset(
            dataset_name=dataset_name,
            description=(
                "Software release advisor "
                "development evaluation dataset. "
                f"Fingerprint: {fingerprint}"
            ),
        )

        self.client.create_examples(
            dataset_id=dataset.id,

            inputs=[
                item["inputs"]
                for item in examples
            ],

            outputs=[
                item["outputs"]
                for item in examples
            ],

            metadata=[
                item["metadata"]
                for item in examples
            ],
        )

        return dataset
