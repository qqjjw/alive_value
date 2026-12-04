"""Build a reviewable level-one financial workbook from a dated source snapshot."""
import hashlib
import re
import math
from collections import defaultdict
import argparse
import json
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

SCALE = {"KRW million": 0.000001, "KRW billion": 0.001, "KRW trillion": 1}
METRICS = {"revenue": "매출", "op": "영업이익"}


def digest(value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest()


def build(snapshot, target):
    wb = Workbook()
    guide = wb.active
    guide.title = "검토안내"
    actual, estimates, assumptions, calc, results = [
        wb.create_sheet(name) for name in ("연결실적", "기관추정", "가정", "계산", "결과")
    ]
    guide.append(["종목", snapshot["company"], snapshot["ticker"]])
    guide.append(["기준일", snapshot["as_of"]])
    guide.append(["검토 순서", "연결실적과 기관추정의 기간·금액을 원문과 비교하세요. 금액 단위는 조원입니다."])
    guide.append(["시나리오", "가정의 파란 숫자를 바꾼 뒤 결과에서 연간 매출·영업이익·마진을 비교하세요."])
    guide.append(["계산 기준", "4분기 기준 매출과 마진은 3분기와 동일하다고 가정합니다. 변화율·마진 변화폭은 4분기에만 적용합니다."])
    guide.append(["외부 비교", "기관추정은 보고서별 독립 비교값입니다. 시나리오 입력으로 합산하지 않습니다."])
    year = str(snapshot["year"])
    cutoff = date.fromisoformat(snapshot["as_of"])
    if date.fromisoformat(year + "-09-30") > cutoff:
        raise ValueError("미종료 실적기간")
    sources = wb.create_sheet("원문")
    trace = wb.create_sheet("추적")
    sources.append(["레코드 ID", "문서 ID", "구분", "기간", "항목", "원문 값", "원문 단위", "표·행·열", "발행기관", "공표일", "수집시각", "URL", "변환 규칙", "발표일 근거", "범위"])
    trace.append(["출력 셀", "직접 입력 셀 또는 레코드 ID"])
    guide.append(["예측 대상", year + "년 12월 결산. 9M은 1~9월 누계, Q3는 7~9월 단독입니다."])
    guide.append(["역추적", "추적 시트 A열에서 결과!C3 검색 → B열 입력 셀을 다시 A열에서 검색 → 원문 시트 A열에서 ID 확인"])
    guide.append(["자료 버전", digest(snapshot)])
    guide.append(["코드 버전", hashlib.sha256(Path(__file__).read_bytes()).hexdigest()])
    guide.append(["실행 ID", digest([snapshot, guide["B10"].value])])
    if datetime.fromisoformat(snapshot["collected"]).tzinfo is None:
        raise ValueError("수집시각의 시간대 필요")
    cells = {}
    records = set()
    broker = defaultdict(dict)
    for key, sheet in (("actual", actual), ("estimates", estimates)):
        sheet.append(["대상기간", "항목", "조원", "기관", "발표일", "원문 URL", "누락 사유"])
        for r in snapshot[key]:
            if r["scope"] != "연결" or not r["url"] or not r["locator"]:
                raise ValueError("연결 범위·출처·원문 위치 필요")
            if date.fromisoformat(r["published"]) > cutoff:
                raise ValueError("기준일 이후 발표")
            value = r["value"]
            if value is None and not r.get("reason"):
                raise ValueError("누락 사유 필요")
            sheet.append([r["period"], METRICS[r["metric"]], None if value is None else
                          value * SCALE[r["unit"]], r["publisher"], r["published"], r["url"], r.get("reason")])
            period = r["period"]
            if not re.fullmatch(r"[0-9]{4}(-(Q3|9M))?", period):
                raise ValueError(f"지원 범위 밖의 기간 {period}")
            if key == "actual":
                end = period[:4] + ("-09-30" if "-" in period else "-12-31")
                if date.fromisoformat(end) > date.fromisoformat(r["published"]):
                    raise ValueError("종료 전 발표된 실적")
            if value is not None and r["metric"] == "revenue" and value <= 0:
                raise ValueError("마진 계산에는 양수 매출 필요")
            if value is not None and not math.isfinite(value):
                raise ValueError("유한 숫자 필요")
            doc = digest([r["url"], r["published"]])[:16]
            record = digest([doc, period, r["metric"], key])[:20]
            if record in records:
                raise ValueError("중복 원문 레코드")
            records.add(record)
            sources.append([record, doc, sheet.title, period, METRICS[r["metric"]], value,
                            r["unit"], r["locator"], r["publisher"], r["published"],
                            snapshot["collected"], r["url"], f"KRW-to-trillion/v1 × {SCALE[r['unit']]}",
                            r.get("release_url", r["url"]), r["scope"]])
            address = f"{sheet.title}!C{sheet.max_row}"
            trace.append([address, record])
            if key == "actual":
                if (period, r["metric"]) in cells or value is None:
                    raise ValueError("중복 또는 누락 실적")
                cells[period, r["metric"]] = address
            elif period == year:
                if r["metric"] in broker[r["publisher"]]:
                    raise ValueError("기관 보고서 버전을 하나 선택하세요")
                broker[r["publisher"]][r["metric"]] = address if value is not None else None
    assumptions.append(["시나리오", "4Q 매출 변화율", "4Q 마진 변화폭"])
    for row in snapshot["scenarios"]:
        assumptions.append(row)
        for field, col in enumerate("ABC"):
            trace.append([f"가정!{col}{assumptions.max_row}", f"snapshot.scenarios[{assumptions.max_row-2}][{field}]"])
    calc.append(["대상연도", "9M 매출", "9M 영업이익", "3Q 매출", "3Q 영업이익", "3Q 마진"])
    if any((year+period, m) not in cells for period in ("-9M", "-Q3") for m in METRICS):
        raise ValueError("대상연도 Q3 단독 및 9M 누계 매출·영업이익 필요")
    calc.append([year] + ["="+cells[year+suffix, metric] for suffix in ("-9M", "-Q3")
                         for metric in METRICS] + ["=E2/D2"])
    results.append(["시나리오 / 기관", "연간 매출(조원)", "연간 영업이익(조원)", "연간 마진", "4Q 매출(조원)", "4Q 마진"])
    for n in range(2, assumptions.max_row+1):
        results.append([f"=가정!A{n}", f"=계산!B2+E{n}", f"=계산!C2+E{n}*F{n}",
                        f"=C{n}/B{n}", f"=계산!D2*(1+가정!B{n})", f"=계산!F2+가정!C{n}"])
    for publisher, values in broker.items():
        n = results.max_row + 1
        rev, op = (values.get(m) for m in METRICS)
        results.append([publisher + " 자체 추정", "="+rev if rev else None,
                        "="+op if op else None, f"=C{n}/B{n}" if rev and op else None])
    for sheet in (calc, results):
        for row in sheet:
            for cell in row:
                if cell.data_type == "f":
                    for tab, ref in re.findall(r"(?:(\w+)!)?([A-Z]+[0-9]+)", cell.value):
                        trace.append([f"{sheet.title}!{cell.coordinate}", f"{tab or sheet.title}!{ref}"])
    guide.append(["검증 범위", "공식 3개월·누계·연간 비교열 및 기관 자체 전망 원문 대조. 검증 방법과 실행 결과는 동봉 감사 기록 참조."])
    sources.auto_filter.ref = sources.dimensions
    trace.auto_filter.ref = trace.dimensions
    for sheet in wb:
        sheet.freeze_panes = "B2"
        for cell in sheet[1]:
            cell.fill = PatternFill("solid", fgColor="183752")
            cell.font = Font(color="FFFFFF", bold=True)
        for col in sheet.columns:
            width = max(len(str(c.value or "")) for c in col)
            sheet.column_dimensions[get_column_letter(col[0].column)].width = min(105, max(16, width*1.45+3))
    for sheet, cols in ((assumptions, "BC"), (calc, "F"), (results, "DF")):
        for col in cols:
            for cell in sheet[col][1:]:
                cell.number_format = "0.00%"
                if sheet == assumptions:
                    cell.font = Font(color="0000FF")
    for sheet, cols in ((actual, "C"), (estimates, "C"), (results, "BCE"), (calc, "BCDE")):
        for col in cols:
            for cell in sheet[col][1:]:
                cell.number_format = '#,##0.000000'
    wb.save(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(json.loads(args.snapshot.read_text()), args.output)
