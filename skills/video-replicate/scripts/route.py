#!/usr/bin/env python3
"""Check the shot plan and choose an engine for every shot.

Usage:
  python3 route.py plan.json [--write] [--config FILE]
  python3 route.py --types [--config FILE]

measure.py writes plan.json with an empty "type" on every shot. Look at the contact
sheets, give each shot one of the types from the routing table, then run this script.
It fills "engine" from the table (config section `routing`), marks shots whose type is
flagged as noise, adds up frames per engine and checks that each engine's command is on
PATH, naming the fallback when it is not.

An "engine" you typed yourself is kept when the routing table knows it: the table is a
default, the plan is the decision. --write saves the filled plan back to the file.
--types prints the routing table and exits.

Exit 0 every shot has a known type and engine, 1 some do not, 2 usage error.
"""
import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402


def print_types(r):
    print("shot types (routing.types):")
    for name, t in r["types"].items():
        print("  %-18s -> %-12s %s" % (name, t.get("engine", "?"), t.get("hint", "")))
    print("engines (routing.engines):")
    for name, e in r["engines"].items():
        print("  %-12s %s" % (name, e.get("tool", "")))


def route(plan, r):
    """Fill engines in place. Returns (problems, per_engine)."""
    problems, per = [], {}
    for s in plan.get("shots", []):
        typ = (s.get("type") or "").strip()
        if not typ:
            problems.append("shot %s: no type" % s.get("i"))
            continue
        t = r["types"].get(typ)
        if t is None:
            problems.append("shot %s: unknown type \"%s\"" % (s.get("i"), typ))
            continue
        eng = (s.get("engine") or "").strip() or t.get("engine", "")
        if eng not in r["engines"]:
            problems.append("shot %s: engine \"%s\" is not in routing.engines" % (s.get("i"), eng))
            continue
        s["engine"] = eng
        if t.get("noise"):
            s["noise"] = True
        e = per.setdefault(eng, {"shots": [], "frames": 0})
        e["shots"].append(s.get("i"))
        e["frames"] += int(s.get("frames") or 0)
    return problems, per


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", nargs="?", help="plan.json from measure.py")
    ap.add_argument("--write", action="store_true", help="save the filled plan back to the file")
    ap.add_argument("--types", action="store_true", help="print the routing table and exit")
    ap.add_argument("--config", metavar="FILE", help="JSON config (see templates/replicate-config.example.json)")
    a = ap.parse_args()

    r = vrlib.load_config(a.config)["routing"]
    if a.types:
        print_types(r)
        return
    if not a.plan:
        vrlib.die("give a plan.json, or --types")
    plan = vrlib.read_json(a.plan)
    if not isinstance(plan, dict) or not plan.get("shots"):
        vrlib.die("%s has no \"shots\" list" % a.plan)

    problems, per = route(plan, r)
    for s in plan["shots"]:
        print("  shot %2s  %6.2f - %6.2f  %5s frames  %-18s %s%s" % (
            s.get("i"), s.get("start", 0), s.get("end", 0), s.get("frames", "?"), s.get("type") or "(no type)",
            s.get("engine") or "-", "  noise" if s.get("noise") else ""))
    for eng, e in per.items():
        spec = r["engines"][eng]
        line = "%s: %d shots, %d frames. %s" % (eng, len(e["shots"]), e["frames"], spec.get("tool", ""))
        chk = spec.get("check")
        if chk and not shutil.which(chk):
            fb = spec.get("fallback")
            line += "  [`%s` not on PATH%s]" % (chk, ": install it, or set these shots' engine to \"%s\"" % fb if fb else "")
        print(line)
    if problems:
        print("FAIL: %d shot(s) not routed" % len(problems))
        for p in problems:
            print("  " + p)
        print_types(r)
        sys.exit(1)
    if a.write:
        vrlib.write_json(a.plan, plan)
        print("wrote " + a.plan)
    print("PASS: every shot has a type and an engine")


if __name__ == "__main__":
    main()
