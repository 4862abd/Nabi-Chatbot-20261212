from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
import re

from app.reporting.templates import PLACEHOLDER, ReportTemplate


FIELD_PLACEHOLDER_ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "general": {
        "title": ("title", "제목", "보고서명"),
        "author": ("author", "작성자", "신청인", "신청자", "성명"),
        "department": ("department", "소속", "부서"),
        "report_date": ("report_date", "보고일", "작성일", "신청일"),
        "period_start": ("period_start", "보고기간시작일", "기간시작일", "시작일", "출발일"),
        "period_end": ("period_end", "보고기간종료일", "기간종료일", "종료일", "복귀일"),
        "content": (
            "content", "내용", "업무내용", "업무내역", "업무보고내용", "보고내용",
            "상세내용", "주요내용", "경조내용", "출장목적", "목적", "사유", "신청사유", "주요성과",
        ),
    },
    "annual_leave": {
        "title": ("title", "제목", "서식명"),
        "applicant": ("applicant", "신청자", "신청인", "성명"),
        "department": ("department", "소속", "부서"),
        "application_date": ("application_date", "신청일", "작성일"),
        "leave_start": ("leave_start", "휴가시작일", "시작일"),
        "leave_end": ("leave_end", "휴가종료일", "종료일"),
        "reason": ("reason", "사유"),
        "handover": ("handover", "인계내용"),
        "contact": ("contact", "비상연락처", "연락처"),
    },
}


def _normalize_placeholder(name: str) -> str:
    return re.sub(r"\s+", "", name).lower()


def template_fields(template: ReportTemplate) -> dict[str, str]:
    profile = "annual_leave" if template.path.stem.startswith("HG-HR-01") else "general"
    aliases = {
        _normalize_placeholder(alias): key
        for key, names in FIELD_PLACEHOLDER_ALIASES[profile].items()
        for alias in names
    }
    return {name: aliases.get(_normalize_placeholder(name), name) for name in template.fields}


def resolve_values(fields: dict[str, str], values: dict[str, str]) -> dict[str, str]:
    """Use exact template slots first, then a unique matching alias from chat."""
    aliases = {}
    for group in FIELD_PLACEHOLDER_ALIASES.values():
        for key, names in group.items():
            aliases.setdefault(key, set()).update(_normalize_placeholder(name) for name in names)
    entered = {_normalize_placeholder(k): v for k, v in values.items() if isinstance(v, str)}
    resolved = {}
    counts = Counter(fields.values())
    slots = {_normalize_placeholder(name) for name in fields}
    for name, key in fields.items():
        normalized = _normalize_placeholder(name)
        if normalized in entered:
            resolved[name] = entered[normalized]
        elif counts[key] == 1:
            matches = [entered[k] for k in aliases.get(key, ()) if k in entered and k not in slots]
            if len(matches) == 1:
                resolved[name] = matches[0]
    return resolved


DATE_PAIRS = {"종료일": "시작일", "복귀일": "출발일", "적용종료일": "적용시작일", "휴직종료일": "휴직시작일"}
DATES = {*DATE_PAIRS, *DATE_PAIRS.values(), "경조발생일", "근무내역1_근무일"}
TIMES = {"시작시각", "출근시각", "퇴근시각", "근무내역1_시작", "근무내역1_종료"}
QUESTIONS = {
    "성명": "작성하시는 분의 성함은 무엇인가요?",
    "소속": "어느 부서에 소속되어 있나요?",
    "사번": "사번을 알려 주세요.",
    "직급": "직급을 선택해 주세요.",
    "사용단위": "어떤 단위로 연차를 사용하시나요?",
    "시작시각": "휴가를 몇 시부터 사용하시나요?",
    "대상자성명": "경조사 대상자의 성함은 무엇인가요?",
    "경조발생일": "경조사 날짜는 언제인가요?",
    "휴가일수": "휴일을 제외한 휴가 일수는 며칠인가요?",
    "구분": "어떤 경조사인가요?",
    "대상": "경조사 대상은 누구인가요?",
    "시작일": "휴가는 언제부터인가요?",
    "종료일": "휴가 마지막 날은 언제인가요?",
    "사용일수": "이번에 연차를 며칠 사용하시나요? 반차는 0.5, 반반차는 0.25로 입력해 주세요.",
    "유형": "어떤 근무 방식을 신청하시나요?",
    "적용시작일": "변경한 근무 방식을 언제부터 적용할까요?",
    "적용종료일": "언제까지 적용할까요?",
    "사유": "근무 방식을 변경하려는 이유를 알려 주세요.",
    "재택요일": "어떤 요일에 재택근무를 하시나요?",
    "근무장소": "재택근무 장소를 알려 주세요.",
    "출근시각": "몇 시에 출근하시나요?",
    "퇴근시각": "몇 시에 퇴근하시나요?",
    "신청시점": "시간외근무를 언제 신청하시나요?",
    "보상방식": "어떤 보상 방식을 원하시나요?",
    "근무내역1_근무일": "시간외근무를 하는 날짜는 언제인가요?",
    "근무내역1_시작": "몇 시에 시간외근무를 시작하시나요?",
    "근무내역1_종료": "몇 시에 시간외근무를 마치시나요?",
    "수행업무": "시간외근무 중 수행할 업무를 알려 주세요.",
    "긴급사유": "사후 신청이 필요한 긴급 사유를 알려 주세요.",
    "휴직종류": "어떤 휴직을 신청하시나요?",
    "휴직시작일": "휴직은 언제부터인가요?",
    "휴직종료일": "휴직 마지막 날은 언제인가요?",
    "연장여부": "처음 신청하시나요, 기존 휴직을 연장하시나요?",
    "휴직사유": "휴직 사유를 알려 주세요.",
    "출장구분": "어떤 유형의 출장인가요?",
    "출발일": "언제 출발하시나요?",
    "복귀일": "언제 복귀하시나요?",
    "교통수단": "어떤 교통수단을 이용하시나요?",
    "해외지역등급": "출장지의 해외 지역 등급을 선택해 주세요.",
    "출장신청문서번호": "기존 출장 신청서의 문서번호를 알려 주세요.",
    "주요성과": "출장에서 얻은 주요 성과는 무엇인가요?",
    "총청구액": "이번에 청구할 출장비는 총 얼마인가요?",
    "출장지": "출장지는 어디인가요?",
    "출장목적": "출장 목적을 알려 주세요.",
    "실제기간": "실제 출장 기간을 알려 주세요. 예) 2026-12-14 ~ 2026-12-16",
    "근무내역1_구분": "근무 구분을 알려 주세요. 예) 연장, 야간, 휴일",
    "근무내역1_시간": "총 근무 시간은 몇 시간인가요?",
    "신청금액": "얼마를 신청하시나요?",
    "지원유형": "어떤 교육비 지원을 신청하시나요?",
    "교육명": "교육 과정이나 지원 대상의 이름은 무엇인가요?",
    "교육기관": "어디에서 교육을 받으시나요?",
    "교육기간": "교육 기간을 알려 주세요. 예) 2026-12-14 ~ 2026-12-16",
    "직무연관성": "이번 교육은 담당 업무와 어떤 관련이 있나요?",
    "교육비총액": "전체 교육비는 얼마인가요?",
    "연락처": "신고자에게 연락할 수 있는 전화번호를 알려 주세요.",
    "신분구분": "신고자의 근무 신분을 선택해 주세요.",
    "사고유형": "어떤 보안사고가 발생했나요?",
    "발생일시": "사고가 발생한 날짜와 시각은 언제인가요? 모르면 ‘미상’으로 답해 주세요.",
    "인지일시": "사고를 처음 알게 된 날짜와 시각은 언제인가요?",
    "개인정보포함": "사고와 관련된 정보에 개인정보가 포함되어 있나요?",
    "영향범위": "현재까지 확인한 피해나 영향 범위를 알려 주세요.",
    "즉시조치": "사고를 확인한 직후 어떤 조치를 하셨나요?",
    "경위": "사고 경위를 알려 주세요. 비밀번호나 인증키는 입력하지 마세요.",
}


def validate_answer(name: str, values: dict[str, str]) -> str:
    value = values.get(name, "")
    if name in DATES:
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return "올바른 날짜를 입력해 주세요."
        start = DATE_PAIRS.get(name)
        if start and parsed < date.fromisoformat(values[start]):
            return f"{start}보다 이른 날짜는 사용할 수 없습니다."
        values[name] = parsed.isoformat()
    if name in TIMES:
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError:
            return "올바른 시각을 입력해 주세요."
    if name in {"총청구액", "신청금액", "교육비총액"}:
        if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)\s*원?", value):
            return "금액은 원 단위 숫자로 입력해 주세요."
        values[name] = value.removesuffix("원").strip()
    if name in {"사용일수", "휴가일수", "근무내역1_시간"}:
        number = value.removesuffix("일").removesuffix("시간").strip()
        if not re.fullmatch(r"\d+(?:\.\d+)?", number) or float(number) <= 0:
            return "0보다 큰 숫자로 입력해 주세요."
        values[name] = number
    return ""


def next_question(template: ReportTemplate, values: dict[str, str]) -> dict | None:
    required = template.required(values)
    for index, name in enumerate(required):
        error = validate_answer(name, values) if values.get(name) else ""
        hint = template.hints.get(name, "")
        choices = hint.split(" / ") if " / " in hint and "복수 선택" not in hint else []
        if choices and values.get(name) and values[name] not in choices:
            matches = [choice for choice in choices if choice.split("(")[0].casefold() == values[name].casefold()]
            if len(matches) == 1:
                values[name] = matches[0]
            else:
                error = "보기 중 하나를 선택해 주세요."
        if values.get(name) and not error:
            continue
        if name in DATES:
            hint = "예) 2026-12-14"
        elif name in TIMES:
            hint = "예) 09:00"
        question = QUESTIONS[name]
        message = f"{template.title} · {index + 1}/{len(required)}\n"
        if error:
            message += error + " "
        return {
            "status": "needs_input", "next_field": name, "choices": choices,
            "message": message + question + (f"\n{hint}" if hint and not choices else ""),
            "missing_fields": [field for field in required if field == name or not values.get(field)],
        }
    return None


def fill_report_template(template: ReportTemplate, values: dict[str, str]) -> str:
    filled = dict(values)
    filled["작성일"] = values.get("작성일") or datetime.now(timezone(timedelta(hours=9))).date().isoformat()
    filled["서명자"] = filled["성명"]
    if "사용일수" in filled:
        filled["이번신청"] = filled["사용일수"]

    def replace(match: re.Match[str]) -> str:
        return escape(filled.get(match[1].strip(), "")).replace("\n", "<br>")

    return PLACEHOLDER.sub(replace, template.source)
