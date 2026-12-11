#!/usr/bin/env python3
"""Every Data Fabric activity the agent added is a `_V3` activity on a real
connection, scoped with `entityScope`.

    check_df_common.py [--project <name>] [--min <n>]

The skill's rule (references/connector-activity-discovery.md, "Data Fabric
(Data Service)"): always the activity whose ObjectName ends in `_V3`.
"""
import argparse

from df_workflow import data_fabric_activities, fail, find_workflow, load, ok


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project")
    parser.add_argument("--min", type=int, default=1)
    args = parser.parse_args()

    path = find_workflow(args.project)
    activities = data_fabric_activities(load(path))
    if len(activities) < args.min:
        fail(f"{path}: expected at least {args.min} Data Fabric activities, found {len(activities)}")

    problems = []
    for a in activities:
        if not a.is_v3:
            problems.append(f"{a.slot} uses '{a.object_name or '?'}', not a _V3 activity")
        connection = str(a.with_.get("connectionId") or "")
        if not connection or connection == "ImplicitConnection" or "REPLACE_WITH" in connection:
            problems.append(f"{a.slot} has no real connection (connectionId '{connection}')")
        if not a.query.get("entityScope"):
            problems.append(f"{a.slot} has no queryParameters.entityScope")
    if problems:
        fail("; ".join(problems))
    ok(f"{len(activities)} Data Fabric activities, all _V3 on a real connection with entityScope")


if __name__ == "__main__":
    main()
