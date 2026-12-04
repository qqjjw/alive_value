---
name: samsung-ir
description: 삼성전자 분기·연간 연결 실적 수집에 사용한다.
---

# 삼성전자 분기·연간 연결 실적 수집

2026-12-04 공개 원문 열람으로 확인. [확인 경로](https://www.samsung.com/sec/ir/financial-information/audited-financial-statements/)

감사·검토보고서 목록에서 대상연도의 연결 손익계산서를 연다. 3분기 PDF 1쪽에서 당분기 3개월과 누적, 전분기 비교열을 따로 읽는다. 연간은 연도별 당기·전기 열을 읽는다. 통화·백만원 단위를 확인한다. 사업보고서의 첫 표지 제출일을 연결하고 PDF 주소, 표, 행, 열을 기록한다.

브라우저에서 [확인한 PDF](https://images.samsung.com/kdp/ir/financial-info/2026/2026_con_quarter03_soi.pdf)를 열고 표의 숫자를 직접 대조한다. 결과는 Git 밖 입력 JSON에 보관한다. 기간·기관·표·열·단위·발표일이 일치해야 한다. 원본 PDF와 표 전체를 배포하지 않는다. 개정판은 새 문서로 기록한다. 접근이 제한되면 추정치는 빈 값과 사유를 남기고, 필수 실적을 검증할 수 없으면 생성을 중단한다.
