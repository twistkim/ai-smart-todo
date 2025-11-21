import os
import json
import requests

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
)



class GeminiError(Exception):
    """Gemini API 관련 예외"""
    pass


# 안전한 Gemini JSON 파싱 함수
def _parse_gemini_json(raw_text: str) -> dict:
    """
    Gemini가 ```json ... ``` 형태로 응답해도 안전하게 JSON 부분만 뽑아서 파싱한다.
    """
    s = raw_text.strip()

    # 1) 코드펜스(``` 또는 ```json) 제거
    if s.startswith("```"):
        lines = s.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()

    # 2) 그대로 JSON 파싱 시도
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        # 3) 실패하면 { ... } 범위만 잘라서 다시 시도
        start = s.find("{")
        end = s.rfind("}")
        if start != -1 and end != -1 and end > start:
            inner = s[start : end + 1]
            return json.loads(inner)
        # 그래도 안 되면 그대로 예외 발생
        raise


def _build_prompt(meeting_text: str) -> str:
    """
    회의록을 바탕으로 할 일 목록을 JSON 구조로 뽑아달라는 프롬프트.
    """
    return f"""
너는 한국어 업무 비서야. 아래 회의록을 읽고,
실행해야 할 할 일(Task)들을 JSON 형식으로만 출력해줘.

JSON 형식 예시는 다음과 같아:

{{
  "tasks": [
    {{
      "title": "간단한 할 일 제목",
      "description": "할 일 상세 설명 (선택)",
      "category": "업무 | 개인 | 미팅 | 기타 중 하나",
      "due_date": "YYYY-MM-DD 또는 null",
      "subtasks": [
        {{
          "title": "하위 체크리스트 항목",
          "is_completed": false
        }}
      ]
    }}
  ]
}}

규칙:
- 최상위에는 반드시 "tasks" 키만 있어야 한다.
- 마감일이 명확하지 않으면 "due_date": null 로 설정한다.
- 할 일이 없다면 "tasks": [] 로 응답한다.
- 절대 설명 문장이나 마크다운 없이 순수 JSON만 출력해라.

회의록:
{meeting_text}
    """.strip()


def analyze_meeting_text(meeting_text: str) -> dict:
    """
    회의록 원문 텍스트를 받아서 Gemini로 분석하고,
    JSON(dict) 형태의 결과를 반환한다.
    """
    if not GEMINI_API_KEY:
        raise GeminiError("GEMINI_API_KEY 환경 변수가 설정되어 있지 않습니다.")

    prompt = _build_prompt(meeting_text)

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ]
    }

    params = {"key": GEMINI_API_KEY}

    try:
        resp = requests.post(GEMINI_API_URL, params=params, json=payload, timeout=60)
    except requests.RequestException as e:
        raise GeminiError(f"Gemini HTTP 요청 실패: {e}") from e

    if resp.status_code != 200:
        raise GeminiError(f"Gemini HTTP {resp.status_code}: {resp.text}")

    data = resp.json()

    try:
        text = (
            data["candidates"][0]["content"]["parts"][0]["text"]
        )
    except (KeyError, IndexError) as e:
        raise GeminiError(f"Gemini 응답 형식이 예상과 다릅니다: {e}, raw={data}") from e

    # 모델이 순수 JSON만 응답한다고 가정하지만,
    # ```json ... ``` 코드블록 형태로 응답해도 안전하게 처리
    text = text.strip()

    try:
        result = _parse_gemini_json(text)
    except json.JSONDecodeError as e:
        # 원본 텍스트도 함께 보여줘서 디버깅 가능하게
        raise GeminiError(f"Gemini 응답 JSON 파싱 실패: {e}\n응답 내용: {text}") from e

    # 안전장치: 항상 dict 형태 & tasks 키 보장
    if not isinstance(result, dict):
        result = {"tasks": []}
    elif "tasks" not in result:
        result["tasks"] = []

    return result