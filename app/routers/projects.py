# app/routers/projects.py

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import models
from app.deps import get_db, get_current_user

router = APIRouter(
    prefix="/projects",
    tags=["projects"],
)


# ------------------------
# Pydantic 스키마
# ------------------------
class ProjectBase(BaseModel):
    title: str
    color: Optional[str] = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    title: Optional[str] = None
    color: Optional[str] = None


class ProjectOut(ProjectBase):
    id: int

    class Config:
        from_attributes = True  # SQLAlchemy 모델 -> Pydantic 변환 허용


# ------------------------
# 유틸 함수
# ------------------------
def get_project_or_404(
    db: Session, project_id: int, user_id: int
) -> models.Project:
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
            status_code=status.HTTP_404_NOT_FOUND,
            detail="프로젝트를 찾을 수 없습니다.",
        )
    return project


# ------------------------
# 엔드포인트들
# ------------------------
@router.get("/", response_model=List[ProjectOut])
def list_projects(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    현재 로그인한 유저의 모든 프로젝트 목록 조회.
    """
    projects = (
        db.query(models.Project)
        .filter(models.Project.user_id == current_user.id)
        .order_by(models.Project.created_at.asc())
        .all()
    )
    return projects


@router.post("/", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    project_in: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    새 프로젝트 생성.
    """
    project = models.Project(
        user_id=current_user.id,
        title=project_in.title,
        color=project_in.color,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    특정 프로젝트 상세 조회.
    """
    project = get_project_or_404(db, project_id, current_user.id)
    return project


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    project_in: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    프로젝트 수정 (제목/색상).
    """
    project = get_project_or_404(db, project_id, current_user.id)

    if project_in.title is not None:
        project.title = project_in.title
    if project_in.color is not None:
        project.color = project_in.color

    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    프로젝트 삭제.
    - 연결된 Tasks, MeetingRecords는 cascade 설정 덕분에 같이 삭제됨.
    """
    project = get_project_or_404(db, project_id, current_user.id)
    db.delete(project)
    db.commit()
    return None