from time import perf_counter

from app.graphs.v4_graph import create_v4_graph


def main():

    started = perf_counter()

    result = create_v4_graph().invoke(
        {"release_id": "REL-030"},
        config={
            "max_concurrency": 5,
            "recursion_limit": 50,
            "metadata": {
                "workflow_version": "v4-optimized"
            },
        },
    )

    report = result.get("report")

    if report:
        print(report.model_dump_json(indent=2))

    print("\n========== V4 SUMMARY ==========")

    print("Status:", result["status"])
    print("Policy compliant:",
          result.get("policy_compliant"))
    print("Validation passed:",
          result.get("validation_passed"))
    print("Reflection attempts:",
          result.get("reflection_attempts"))
    print("Specialist executions:",
          len(result.get("execution_history", {})))
    print("Errors:",
          result.get("enforcement_errors"))
    print("Duration:",
          round(perf_counter() - started, 3),
          "seconds")


if __name__ == "__main__":
    main()