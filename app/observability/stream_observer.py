
from collections import Counter
from time import perf_counter


class StreamObserver:

    def __init__(
        self,
        show_tokens: bool = False,
    ):

        self.show_tokens = show_tokens

        self.started_at = perf_counter()

        self.event_counts = Counter()

        self.node_updates = Counter()

        self.progress_events = []

        self.message_characters = 0

        self.latest_state = {}

    def elapsed(self) -> float:

        return (
            perf_counter()
            - self.started_at
        )

    def namespace_name(
        self,
        namespace: tuple,
    ) -> str:

        if not namespace:

            return "ROOT"

        return " / ".join(
            str(part).split(":")[0]
            for part in namespace
        )

    def handle(
        self,
        namespace: tuple,
        mode: str,
        payload,
    ):

        self.event_counts[mode] += 1

        if mode == "values":

            self.handle_values(
                namespace,
                payload,
            )

        elif mode == "updates":

            self.handle_updates(
                namespace,
                payload,
            )

        elif mode == "messages":

            self.handle_messages(
                namespace,
                payload,
            )

        elif mode == "custom":

            self.handle_custom(
                namespace,
                payload,
            )

    def handle_values(
        self,
        namespace,
        payload,
    ):

        if (
            not namespace
            and isinstance(payload, dict)
        ):

            self.latest_state = dict(
                payload
            )

    def handle_updates(
        self,
        namespace,
        payload,
    ):

        if not isinstance(payload, dict):

            return

        path = self.namespace_name(
            namespace
        )

        for node, update in payload.items():

            key = f"{path} / {node}"

            self.node_updates[key] += 1

            status = None

            if isinstance(update, dict):

                status = update.get("status")

            print(
                f"[{self.elapsed():8.3f}s] "
                f"[UPDATE] {key}"
                + (
                    f" status={status}"
                    if status
                    else ""
                )
            )

    def handle_messages(
        self,
        namespace,
        payload,
    ):

        if not isinstance(payload, tuple):

            return

        if len(payload) != 2:

            return

        message, metadata = payload

        content = getattr(
            message,
            "content",
            "",
        )

        if isinstance(content, str):

            self.message_characters += len(
                content
            )

            if self.show_tokens and content:

                print(
                    content,
                    end="",
                    flush=True,
                )

    def handle_custom(
        self,
        namespace,
        payload,
    ):

        if not isinstance(payload, dict):

            return

        self.progress_events.append(
            payload
        )

        event = payload.get(
            "event",
            "CUSTOM_EVENT",
        )

        node = payload.get(
            "node",
            "unknown",
        )

        duration = payload.get(
            "duration_seconds"
        )

        suffix = (
            f" duration={duration:.3f}s"
            if isinstance(
                duration,
                (float, int),
            )
            else ""
        )

        print(
            f"[{self.elapsed():8.3f}s] "
            f"[CUSTOM] {node}: "
            f"{event}{suffix}"
        )

    def summary(self) -> dict:

        return {
            "stream_events": dict(
                self.event_counts
            ),
            "node_updates": dict(
                self.node_updates
            ),
            "custom_progress_events": len(
                self.progress_events
            ),
            "streamed_message_characters": (
                self.message_characters
            ),
            "observed_duration_seconds": (
                round(self.elapsed(), 3)
            ),
        }
