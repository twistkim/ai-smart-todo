from datetime import datetime, date
import json
from typing import Optional, List

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.deps import get_db, get_current_user
from app import models, schemas
from app.services import gemini

router = APIRouter(
    prefix="/meetings",
    tags=["meetings"],
)


@router.post("/analyze")
async def analyze_meeting(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    project_id: Optional[int] = Form(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    회의록(.txt)을 업로드 받아 Gemini로 분석하고,
    MeetingRecords에 저장한 뒤 AI 결과(JSON)를 그대로 반환.
    """
    try:
        content_bytes = await file.read()
        text = content_bytes.decode("utf-8", errors="ignore")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="업로드된 파일을 읽을 수 없습니다.",
        )

    # Gemini 분석 호출
    try:
        ai_result = gemini.analyze_meeting_text(text)
    except gemini.GeminiError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI 분석 중 오류가 발생했습니다: {e}",
        )

    # MeetingRecord 저장
    meeting = models.MeetingRecord(
        user_id=current_user.id,
        project_id=project_id,
        title=title or (file.filename or "회의록"),
        original_text=text,
        ai_result_json=ai_result,
        status="PENDING",
        created_at=datetime.utcnow(),
    )
    db.add(meeting)
    db.commit()
    db.refresh(meeting)

    # 프론트에서 사용할 meeting_id + ai_result 반환
    return {
        "meeting_id": meeting.id,
        "ai_result": ai_result,
    }


@router.post("/{meeting_id}/create_tasks")
def create_tasks_from_meeting(
    meeting_id: int,
    payload: schemas.MeetingCreateTasksRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    MeetingRecords.ai_result_json 안에 있는 tasks 배열 중
    선택된 인덱스만 실제 Tasks 테이블에 생성.
    """
    meeting = (
        db.query(models.MeetingRecord)
        .filter(
            models.MeetingRecord.id == meeting_id,
            models.MeetingRecord.user_id == current_user.id,
        )
        .first()
    )
    if not meeting:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 회의록을 찾을 수 없습니다.",
        )

    # ai_result_json 이 dict 또는 JSON 문자열일 수 있으므로 안전하게 변환
    ai_data = meeting.ai_result_json

    if isinstance(ai_data, str):
        try:
            ai_data = json.loads(ai_data)
        except json.JSONDecodeError as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"AI 분석 결과 JSON 파싱에 실패했습니다: {e}",
            )

    if not isinstance(ai_data, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="AI 분석 결과 형식이 올바르지 않습니다.",
        )

    tasks_data = ai_data.get("tasks") or []
    if not isinstance(tasks_data, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="AI 분석 결과의 tasks 형식이 올바르지 않습니다.",
        )

    created_tasks: List[models.Task] = []

    for idx in payload.selected_indexes:
        if idx < 0 or idx >= len(tasks_data):
            # 범위를 벗어난 인덱스는 무시
            continue

        item = tasks_data[idx] or {}
        title = item.get("title") or item.get("task") or "AI 생성 할 일"
        description = item.get("description") or ""

        # ----- 카테고리 정규화 시작 -----
        raw_category = item.get("category")
        category = None

        if isinstance(raw_category, str):
            raw = raw_category.strip().lower()

            # 여기에서 실제 DB ENUM 값에 맞게 매핑
            # (예상: 'work', 'personal', 'meeting', 'urgent', 'etc')
            if raw in ("업무", "work", "업무용"):
                category = "work"
            elif raw in ("개인", "personal", "프라이빗"):
                category = "personal"
            elif raw in ("미팅", "회의", "meeting"):
                category = "meeting"
            elif raw in ("긴급", "위급", "urgent"):
                category = "urgent"
            elif raw in ("기타", "etc", "other"):
                category = "etc"
        # ----- 카테고리 정규화 끝 -----

        due_date_str = item.get("due_date")

        parsed_due_date: Optional[date] = None
        if isinstance(due_date_str, str) and due_date_str:
            try:
                parsed_due_date = date.fromisoformat(due_date_str)
            except ValueError:
                parsed_due_date = None

        task = models.Task(
            user_id=current_user.id,
            project_id=meeting.project_id,
            title=title,
            description=description,
            category=category,
            due_date=parsed_due_date,
            is_completed=False,
            source="ai",
            created_at=datetime.utcnow(),
        )
        db.add(task)
        created_tasks.append(task)

    if not created_tasks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="선택된 할 일이 없거나 생성할 수 있는 항목이 없습니다.",
        )

    # meeting 상태 업데이트 (선택적으로)
    meeting.status = "PROCESSED"
    db.add(meeting)

    db.commit()

    return {
        "created_count": len(created_tasks),
        "created_task_ids": [t.id for t in created_tasks],
    }