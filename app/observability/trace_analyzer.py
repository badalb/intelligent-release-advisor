
import time

from collections import Counter

from langsmith import Client


class TraceAnalyzer:

    def __init__(
        self,
        client: Client,
    ):

        self.client = client

    def load_trace(
        self,
        run_id,
        attempts: int = 10,
        interval: float = 2.0,
    ):

        last_error = None

        for attempt in range(attempts):

            try:

                root = self.client.read_run(
                    run_id,
                    load_child_runs=True,
                )

                if root.end_time is not None:

                    return root

            except Exception as exc:

                last_error = exc

            if attempt < attempts - 1:

                time.sleep(interval)

        raise RuntimeError(
            f"Trace {run_id} is not available "
            f"or not completed. "
            f"Last error: {last_error}"
        )

    def flatten_runs(
        self,
        root,
    ) -> list:

        runs = []

        visited = set()

        def visit(run):

            if run.id in visited:

                return

            visited.add(run.id)

            runs.append(run)

            for child in (
                getattr(
                    run,
                    "child_runs",
                    None,
                )
                or []
            ):

                visit(child)

        visit(root)

        return runs

    def duration(
        self,
        run,
    ) -> float | None:

        if (
            run.start_time is None
            or run.end_time is None
        ):

            return None

        return (
            run.end_time
            - run.start_time
        ).total_seconds()

    def run_details(
        self,
        run,
    ) -> dict:

        metadata = (
            (run.extra or {}).get(
                "metadata",
                {},
            )
        )

        duration = self.duration(run)

        return {
            "run_id": str(run.id),
            "name": run.name,
            "run_type": run.run_type,
            "duration_seconds": (
                round(duration, 3)
                if duration is not None
                else None
            ),
            "input_tokens": (
                getattr(
                    run,
                    "prompt_tokens",
                    None,
                )
            ),
            "output_tokens": (
                getattr(
                    run,
                    "completion_tokens",
                    None,
                )
            ),
            "total_tokens": (
                getattr(
                    run,
                    "total_tokens",
                    None,
                )
            ),
            "specialist": metadata.get(
                "specialist"
            ),
            "investigation_round": metadata.get(
                "investigation_round"
            ),
            "graph_node": metadata.get(
                "langgraph_node"
            ),
            "error": (
                bool(run.error)
            ),
        }

    def aggregate_metric(
        self,
        runs: list,
        field: str,
    ) -> dict:

        values = [
            getattr(run, field, None)
            for run in runs
        ]

        known = [
            value
            for value in values
            if value is not None
        ]

        return {
            "value": (
                sum(known)
                if known
                else None
            ),
            "reported_runs": len(known),
            "total_runs": len(runs),
            "complete": (
                bool(runs)
                and len(known) == len(runs)
            ),
        }

    def analyze(
        self,
        root,
    ) -> dict:

        runs = self.flatten_runs(
            root
        )

        run_types = Counter(
            run.run_type
            for run in runs
        )

        llm_runs = [
            run
            for run in runs
            if run.run_type == "llm"
        ]

        tool_runs = [
            run
            for run in runs
            if run.run_type == "tool"
        ]

        error_runs = [
            run
            for run in runs
            if run.error
        ]

        llm_details = [
            self.run_details(run)
            for run in llm_runs
        ]

        llm_details.sort(
            key=lambda item: (
                item["duration_seconds"]
                or 0
            ),
            reverse=True,
        )

        all_details = [
            self.run_details(run)
            for run in runs
            if run.id != root.id
        ]

        all_details.sort(
            key=lambda item: (
                item["duration_seconds"]
                or 0
            ),
            reverse=True,
        )

        durations = [
            self.duration(run)
            for run in llm_runs
        ]

        known_durations = [
            duration
            for duration in durations
            if duration is not None
        ]

        costs = self.aggregate_metric(
            llm_runs,
            "total_cost",
        )

        if costs["value"] is not None:

            costs["value"] = str(
                costs["value"]
            )

        return {
            "root_run_id": str(root.id),

            "root_name": root.name,

            "root_duration_seconds": (
                self.duration(root)
            ),

            "total_traced_runs": len(runs),

            "run_types": dict(run_types),

            "llm_calls": len(llm_runs),

            "tool_calls": len(tool_runs),

            "error_runs": len(error_runs),

            "input_tokens": (
                self.aggregate_metric(
                    llm_runs,
                    "prompt_tokens",
                )
            ),

            "output_tokens": (
                self.aggregate_metric(
                    llm_runs,
                    "completion_tokens",
                )
            ),

            "total_tokens": (
                self.aggregate_metric(
                    llm_runs,
                    "total_tokens",
                )
            ),

            "recorded_llm_cost_usd": costs,

            "aggregate_llm_duration_seconds": (
                round(
                    sum(known_durations),
                    3,
                )
            ),

            "slowest_llm_calls": (
                llm_details[:10]
            ),

            "slowest_child_runs": (
                all_details[:10]
            ),

            "errors": [
                self.run_details(run)
                for run in error_runs
            ],
        }
