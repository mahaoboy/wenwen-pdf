"""保险证明字段提取：LLM 结构化提取为主，正则启发式为兜底。

输出始终是「建议值」——用户必须在界面确认后才会用于提醒，
所以这里宁可保守（多个到期日取最早的一个），也不静默给出一个看似确定的错误日期。
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime

logger = logging.getLogger(__name__)

FIELDS = ("insurer", "policy_number", "coverage_type", "coverage_amount", "effective_date", "expiry_date")

_DATE_RE = re.compile(r"\b(0?[1-9]|1[0-2])[/\-](0?[1-9]|[12]\d|3[01])[/\-](\d{4}|\d{2})\b")
_ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_EXP_KEY = re.compile(r"EXP(?:IRATION|IRES|\.)?|POLICY\s+EXP", re.I)
_EFF_KEY = re.compile(r"EFF(?:ECTIVE|\.)?|POLICY\s+EFF", re.I)
_INSURER_RE = re.compile(r"INSURER(?:\(S\))?\s*(?:[A-F])?\s*[:\-]\s*([^\n]{3,80})", re.I)
_POLICY_RE = re.compile(r"POLICY\s*(?:NUMBER|NO\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-]{4,29})", re.I)
_AMOUNT_RE = re.compile(r"\$\s?\d{1,3}(?:,\d{3})+(?:\.\d{2})?")


def _to_date(m: re.Match) -> date | None:
    mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if y < 100:
        y += 2000
    try:
        return date(y, mo, d)
    except ValueError:
        return None


def parse_date(value: str | None) -> date | None:
    """宽松解析：ISO / MM/DD/YYYY。无法解析返回 None。"""
    if not value:
        return None
    value = value.strip()
    m = _ISO_RE.search(value)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = _DATE_RE.search(value)
    return _to_date(m) if m else None


def _dates_after(text: str, key: re.Pattern, window: int = 40) -> list[date]:
    """每个标签只取其后最近的一个日期，避免把相邻保单的生效日误当到期日。"""
    found: list[date] = []
    for km in key.finditer(text):
        seg = text[km.end(): km.end() + window]
        dm = _DATE_RE.search(seg)
        if dm:
            d = _to_date(dm)
            if d:
                found.append(d)
    return found


def heuristic_extract(text: str) -> dict:
    """无 LLM Key 时的兜底：ACORD 25 类证明常见格式。

    到期日取「EXP 标签后出现的日期」中最早的一个（最先失效的险种决定合规状态）；
    没找到标签就只返回候选日期，expiry_date 留空，让用户自己选。
    """
    all_dates: list[date] = []
    for dm in _DATE_RE.finditer(text):
        d = _to_date(dm)
        if d:
            all_dates.append(d)
    exp = _dates_after(text, _EXP_KEY)
    eff = _dates_after(text, _EFF_KEY)
    exp_set = sorted(set(exp))
    eff_set = sorted(set(eff))

    insurer = ""
    m = _INSURER_RE.search(text)
    if m:
        insurer = m.group(1).strip(" .:-")
    policy = ""
    m = _POLICY_RE.search(text)
    if m:
        policy = m.group(1)
    amounts = _AMOUNT_RE.findall(text)

    return {
        "insurer": insurer,
        "policy_number": policy,
        "coverage_type": "",
        "coverage_amount": amounts[0].replace(" ", "") if amounts else "",
        "effective_date": eff_set[0] if eff_set else None,
        "expiry_date": exp_set[0] if exp_set else None,
        "candidate_dates": sorted(set(all_dates)),
    }


_SYSTEM = (
    "You extract fields from a US certificate of insurance (ACORD 25 or similar). "
    "Reply with ONE JSON object only, no prose. Keys: insurer, policy_number, coverage_type, "
    "coverage_amount, effective_date, expiry_date, all_expiry_dates. "
    "Dates must be ISO YYYY-MM-DD. If the certificate lists several policies, put the EARLIEST "
    "expiry in expiry_date and every expiry in all_expiry_dates. Use an empty string when a field "
    "is not present. Never guess a value that is not in the text."
)


def _llm_extract(text: str, api_key: str | None) -> dict | None:
    from app.core.config import get_settings
    from app.services.generation.llm import chat_completion

    if not (api_key or get_settings().deepseek_api_key):
        return None
    try:
        raw = chat_completion(
            [{"role": "system", "content": _SYSTEM}, {"role": "user", "content": text[:12000]}],
            api_key=api_key,
            temperature=0.0,
        )
    except Exception:
        logger.exception("LLM 提取失败，回落启发式")
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    cands = [parse_date(x) for x in (data.get("all_expiry_dates") or []) if isinstance(x, str)]
    return {
        "insurer": str(data.get("insurer") or "").strip(),
        "policy_number": str(data.get("policy_number") or "").strip(),
        "coverage_type": str(data.get("coverage_type") or "").strip(),
        "coverage_amount": str(data.get("coverage_amount") or "").strip(),
        "effective_date": parse_date(str(data.get("effective_date") or "")),
        "expiry_date": parse_date(str(data.get("expiry_date") or "")),
        "candidate_dates": sorted({d for d in cands if d}),
    }


def extract_certificate_fields(text: str, api_key: str | None = None) -> tuple[dict, str]:
    """返回 (字段字典, 方法名 llm|heuristic)。LLM 结果缺到期日时用启发式补全。"""
    heur = heuristic_extract(text)
    llm = _llm_extract(text, api_key)
    if llm is None:
        return heur, "heuristic"
    for k in FIELDS:
        if not llm.get(k) and heur.get(k):
            llm[k] = heur[k]
    llm["candidate_dates"] = sorted(set(llm["candidate_dates"]) | set(heur["candidate_dates"]))
    return llm, "llm"
