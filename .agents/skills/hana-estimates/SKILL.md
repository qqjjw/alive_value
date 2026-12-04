---
name: hana-estimates
description: 하나증권 기업별 추정치 수집에 사용한다.
---

# 하나증권 기업별 추정치 수집

2026-12-04 공개 원문 열람으로 확인. [확인 경로](https://file.hanaw.com/download/research/FileServer/WEB/industry/industry/2026/11/11/Semi_Indepth_261112_F.pdf)

산업 보고서 내 삼성전자 개별 분석 첫 페이지(PDF 48쪽)의 종목·기관·발간일을 확인한다. Financial Data의 연간 F열 매출액·영업이익과 십억원 단위를 기록한다. 같은 페이지의 Consensus Data는 제외한다. 다음 페이지 도표 1 연간 조원 표시와 반올림해 대조한다.

브라우저에서 [확인한 PDF](https://file.hanaw.com/download/research/FileServer/WEB/industry/industry/2026/11/11/Semi_Indepth_261112_F.pdf)를 열고 표의 숫자를 직접 대조한다. 결과는 Git 밖 입력 JSON에 보관한다. 기간·기관·표·열·단위·발표일이 일치해야 한다. 원본 PDF와 표 전체를 배포하지 않는다. 개정판은 새 문서로 기록한다. 접근이 제한되면 추정치는 빈 값과 사유를 남기고, 필수 실적을 검증할 수 없으면 생성을 중단한다.
