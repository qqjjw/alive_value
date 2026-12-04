"""Check a delivered workbook against its source snapshot, using Calc for evaluation."""
import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.formula import Tokenizer


def check(condition, message):
    if not condition:
        raise ValueError(message)


def equal(actual, expected, label):
    if expected is None:
        check(actual in (None, ""), f"{label}: expected blank, got {actual}")
    else:
        check(isinstance(actual, (int, float)) and math.isclose(actual, expected, rel_tol=1e-11, abs_tol=1e-12),
              f"{label}: {actual} != {expected}")


def values(workbook):
    return {ws.title: list(ws.values) for ws in workbook}


def recalculate(path, directory):
    out = directory / "cached"
    out.mkdir(exist_ok=True)
    subprocess.run(["soffice", "-env:UserInstallation=" + (directory / "profile").as_uri(),
                    "--headless", "--convert-to", "xlsx", "--outdir", str(out), str(path)],
                   check=True, capture_output=True, timeout=90)
    return load_workbook(out / path.name, data_only=True)


def formula_refs(cell):
    refs = set()
    for token in Tokenizer(cell.value).items:
        if token.subtype == "RANGE":
            raw = token.value.replace("$", "")
            sheet, sep, ref = raw.rpartition("!")
            sheet = sheet.strip("'") if sep else cell.parent.title
            refs.add(f"{sheet}!{ref}")
    return refs


def verify(snapshot_path, output):
    data = json.loads(snapshot_path.read_text())
    workbook = load_workbook(output)
    scale = {"KRW million": 1_000_000, "KRW billion": 1_000, "KRW trillion": 1}
    year = str(data["year"])
    actual = {}
    estimates = defaultdict(dict)
    for key, sheet in (("actual", "연결실적"), ("estimates", "기관추정")):
        for row, record in enumerate(data[key], 2):
            raw = record["value"]
            amount = None if raw is None else raw / scale[record["unit"]]
            equal(workbook[sheet][f"C{row}"].value, amount, f"{sheet}!C{row}")
            check(workbook[sheet][f"A{row}"].value == record["period"], f"{sheet}!A{row} period")
            if key == "actual":
                actual[(record["period"], record["metric"])] = amount
            elif record["period"] == year:
                estimates[record["publisher"]][record["metric"]] = amount

    edges = defaultdict(set)
    for out, inp, *_ in list(workbook["추적"].values)[1:]:
        edges[out].add(inp)
    sources = {row[0]: row for row in list(workbook["원문"].values)[1:]}
    for title in ("계산", "결과"):
        for row in workbook[title]:
            for cell in row:
                if cell.data_type == "f":
                    key = f"{title}!{cell.coordinate}"
                    check(edges[key] == formula_refs(cell), f"{key} dependency mismatch {edges[key]}")
    for name, key in (("연결실적", "actual"), ("기관추정", "estimates")):
        for n in range(2, 2 + len(data[key])):
            key_cell = f"{name}!C{n}"
            check(len(edges[key_cell]) == 1 and edges[key_cell] <= sources.keys(), f"{key_cell} source link")

            row = sources[next(iter(edges[key_cell]))]
            record = data[key][n-2]
            expected = (name, record["period"], {"revenue": "매출", "op": "영업이익"}[record["metric"]],
                        record["value"], record["unit"], record["locator"], record["publisher"],
                        record["published"], data["collected"], record["url"])
            check(row[2:12] == expected, f"{key_cell} source detail mismatch")
    q3 = actual[f"{year}-Q3", "revenue"]
    q3_margin = actual[f"{year}-Q3", "op"] / q3
    nine_months = actual[f"{year}-9M", "revenue"]
    nine_months_op = actual[f"{year}-9M", "op"]

    def compare(cached, scenarios):
        sheet = cached["결과"]
        for n, (name, change, margin_change) in enumerate(scenarios, 2):
            q4 = q3 * (1 + change)
            margin = q3_margin + margin_change
            revenue = nine_months + q4
            profit = nine_months_op + q4 * margin
            check(sheet[f"A{n}"].value == name, f"결과!A{n} scenario")
            for col, number in zip("BCDEF", (revenue, profit, profit / revenue, q4, margin)):
                equal(sheet[f"{col}{n}"].value, number, f"결과!{col}{n}")
        for publisher, pair in estimates.items():
            rows = [row for row in list(sheet.values)[len(scenarios)+1:] if publisher in str(row[0])]
            check(len(rows) == 1, f"{publisher} coverage")
            _, sales, op, margin, *_ = rows[0]
            equal(sales, pair.get("revenue"), publisher)
            equal(op, pair.get("op"), publisher)
            expected_margin = None if pair.get("op") is None or not pair.get("revenue") else op / sales
            equal(margin, expected_margin, publisher)

    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        for name in ("one", "two"):
            path = directory / f"{name}.xlsx"
            subprocess.run([sys.executable, str(Path(__file__).with_name("model.py")),
                            str(snapshot_path), str(path)], check=True)
            check(values(load_workbook(path)) == values(workbook), f"{name} rerun differs from delivery")
        baseline = directory / "baseline.xlsx"
        shutil.copyfile(output, baseline)
        compare(recalculate(baseline, directory), data["scenarios"])
        scenarios = [list(row) for row in data["scenarios"]]
        scenarios[0][1] += .01
        scenarios[0][2] -= .01
        workbook["가정"]["B2"] = scenarios[0][1]
        workbook["가정"]["C2"] = scenarios[0][2]
        changed = directory / "changed.xlsx"
        workbook.save(changed)
        compare(recalculate(changed, directory), scenarios)
    print(f"PASS: {len(data['actual'])} actuals, {len(data['estimates'])} estimates, "
          f"{len(data['scenarios'])} scenarios, lineage, two CLI reruns and assumption edits.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("workbook", type=Path)
    args = parser.parse_args()
    verify(args.snapshot, args.workbook)
