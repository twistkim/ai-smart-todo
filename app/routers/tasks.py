# app/routers/tasks.py

from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import models
from app.deps import get_db, get_current_user

router = APIRouter(
    prefix="/tasks",
    tags=["tasks"],
)


# ------------------------
# Pydantic 스키마 & Enum
# ------------------------
class TaskCategory(str):
    """
    DB Enum과 맞춰서 사용:
    - work
    - personal
    - meeting
    - etc
    """
    WORK = "work"
    PERSONAL = "personal"
    MEETING = "meeting"
    ETC = "etc"


class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    category: Optional[str] = TaskCategory.WORK
    due_date: Optional[date] = None
    project_id: Optional[int] = None


class TaskCreate(TaskBase):
    pass


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    due_date: Optional[date] = None
    project_id: Optional[int] = None
    is_completed: Optional[bool] = None


class TaskOut(TaskBase):
    id: int
    is_completed: bool
    source: str

    class Config:
        from_attributes = True  # SQLAlchemy 모델 -> Pydantic 변환 허용


# ------------------------
# 유틸 함수
# ------------------------

# 카테고리 정규화 함수
def normalize_category(raw: Optional[str]) -> Optional[str]:
    """
    AI / 프론트에서 넘어오는 카테고리 문자열을
    DB Enum 에 맞는 값으로 정규화한다.
    - '업무', 'work'       -> 'work'
    - '개인', 'personal'   -> 'personal'
    - '미팅', '회의', 'meeting' -> 'meeting'
    - '기타', 'etc', 'other' -> 'etc'
    알 수 없는 값이면 None 을 반환한다.
    """
    if not raw:
        return None
    s = raw.strip().lower()

    if s in ("업무", "work", "업무용"):
        return TaskCategory.WORK
    if s in ("개인", "personal", "프라이빗"):
        return TaskCategory.PERSONAL
    if s in ("미팅", "회의", "meeting"):
        return TaskCategory.MEETING
    if s in ("기타", "etc", "other"):
        return TaskCategory.ETC

    return None
def get_task_or_404(
    db: Session, task_id: int, user_id: int
) -> models.Task:
    task = (
        db.query(models.Task)
        .filter(
            models.Task.id == task_id,
            models.Task.user_id == user_id,
        )
        .first()
    )
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="할 일을 찾을 수 없습니다.",
        )
    return task


def ensure_project_belongs_to_user(
    db: Session, project_id: int, user_id: int
) -> None:
    """
    project_id가 주어졌을 때, 현재 유저의 프로젝트인지 확인.
    """
    project = (
        db.query(models.Project)
        .filter(
            models.Project.id == project_id,
            models.Project.user_id == user_id,
        )
        .first()
    )
    if not project:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="해당 프로젝트가 없거나, 접근 권한이 없습니다.",
        )


# ------------------------
# 엔드포인트들
# ------------------------
@router.get("/", response_model=List[TaskOut])
def list_tasks(
    project_id: Optional[int] = Query(default=None),
    is_completed: Optional[bool] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    현재 로그인한 유저의 할 일 목록 조회.
    - project_id / is_completed 로 필터 가능.
    """
    query = db.query(models.Task).filter(models.Task.user_id == current_user.id)

    if project_id is not None:
        query = query.filter(models.Task.project_id == project_id)

    if is_completed is not None:
        query = query.filter(models.Task.is_completed == is_completed)

    tasks = query.order_by(models.Task.created_at.asc()).all()
    return tasks


@router.post("/", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    task_in: TaskCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    새 할 일 생성.
    - source는 기본적으로 'manual' 로 설정.
    - project_id가 있을 경우, 해당 프로젝트가 내 것인지 검증.
    """
    if task_in.project_id is not None:
        ensure_project_belongs_to_user(db, task_in.project_id, current_user.id)

    # 카테고리 정규화 (한국어/영어 혼용 대응)
    normalized_category = normalize_category(task_in.category) or TaskCategory.WORK

    task = models.Task(
        user_id=current_user.id,
        project_id=task_in.project_id,
        title=task_in.title,
        description=task_in.description,
        category=normalized_category,
        due_date=task_in.due_date,
        is_completed=False,
        source="manual",
    )

    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("/{task_id}", response_model=TaskOut)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    특정 할 일 상세 조회.
    """
    task = get_task_or_404(db, task_id, current_user.id)
    return task


@router.put("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    task_in: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    할 일 수정.
    - 제목/설명/카테고리/마감일/프로젝트/완료 여부 변경 가능.
    """
    task = get_task_or_404(db, task_id, current_user.id)

    # 프로젝트 변경 시, 해당 프로젝트가 내 것인지 검증
    if task_in.project_id is not None:
        ensure_project_belongs_to_user(db, task_in.project_id, current_user.id)
        task.project_id = task_in.project_id

    if task_in.title is not None:
        task.title = task_in.title
    if task_in.description is not None:
        task.description = task_in.description
    if task_in.category is not None:
        normalized_category = normalize_category(task_in.category)
        # 알 수 없는 값이면 기존 카테고리를 유지
        if normalized_category is not None:
            task.category = normalized_category
    # 마감일(due_date)은 null 로 보내면 제거할 수 있도록
    # __fields_set__ 에 due_date 가 포함되어 있으면, 값이 None 이더라도 적용한다.
    if "due_date" in task_in.__fields_set__:
        task.due_date = task_in.due_date
    if task_in.is_completed is not None:
        task.is_completed = task_in.is_completed

    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    할 일 삭제.
    """
    task = get_task_or_404(db, task_id, current_user.id)
    db.delete(task)
    db.commit()
    return None