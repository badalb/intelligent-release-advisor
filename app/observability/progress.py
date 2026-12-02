
from datetime import datetime, timezone
from time import perf_counter
from functools import wraps

from langchain_core.runnables import RunnableConfig

from langgraph.config import get_stream_writer


def emit_progress(
    node: str,
    event: str,
    **details,
):

    writer = get_stream_writer()

    writer({
        "node": node,
        "event": event,
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        **details,
    })


def observe_node(
    node_name: str,
    function,
):

    @wraps(function)
    def wrapped(
        state: dict,
        config: RunnableConfig,
    ):

        start = perf_counter()

        emit_progress(
            node=node_name,
            event="NODE_STARTED",
            release_id=state.get("release_id"),
        )

        try:

            result = function(
                state,
                config,
            )

        except Exception as exc:

            emit_progress(
                node=node_name,
                event="NODE_FAILED",
                duration_seconds=(
                    perf_counter() - start
                ),
                error_type=type(exc).__name__,
            )

            raise

        emit_progress(
            node=node_name,
            event="NODE_COMPLETED",
            duration_seconds=(
                perf_counter() - start
            ),
            status=result.get("status"),
        )

        return result

    return wrapped
