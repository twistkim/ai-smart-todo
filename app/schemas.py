from pydantic import BaseModel, EmailStr
from typing import Optional, List, Any, Dict
from datetime import date


# ---------------------------
#  User 관련 스키마
# ---------------------------

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    name: Optional[str]

    class Config:
        orm_mode = True


# ---------------------------
#  Token / Auth 관련
# ---------------------------

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[int] = None


# ---------------------------
#  Project 관련
# ---------------------------

class ProjectBase(BaseModel):
    name: str
    # 태그/뱃지 색상 (예: Tailwind 배경색 기준 hex 또는 토큰)
    color: Optional[str] = "#6366F1"


class ProjectCreate(ProjectBase):
    pass


class ProjectResponse(ProjectBase):
    id: int

    class Config:
        orm_mode = True


# 프로젝트 리스트 응답용 스키마
class ProjectListResponse(BaseModel):
    projects: List[ProjectResponse]

    class Config:
        orm_mode = True


# ---------------------------
#  Task / SubTask 관련
# ---------------------------

class SubTaskBase(BaseModel):
    title: str
    is_completed: bool = False


class SubTaskResponse(SubTaskBase):
    id: int

    class Config:
        orm_mode = True


class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    category: Optional[str] = None
    due_date: Optional[date] = None


class TaskCreate(TaskBase):
    project_id: Optional[int] = None


class TaskResponse(TaskBase):
    id: int
    project_id: Optional[int]
    is_completed: bool
    subtasks: List[SubTaskResponse] = []

    class Config:
        orm_mode = True


# Task 리스트용 스키마
class TaskListResponse(BaseModel):
    tasks: List[TaskResponse]

    class Config:
        orm_mode = True

# 🔧 여기 추가: 부분 수정을 위한 스키마
class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    due_date: Optional[date] = None
    is_completed: Optional[bool] = None
    
# ---------------------------
# Meeting 업로드 + 분석 관련
# ---------------------------

class MeetingAnalyzeResponse(BaseModel):
    meeting_id: int
    meeting_title: str
    project_id: Optional[int]
    ai_result: Dict[str, Any]


# 선택된 항목을 실제 Tasks 로 생성할 때
class MeetingCreateTasksRequest(BaseModel):
    selected_indexes: List[int]


# 회의록 목록/단일 응답에 쓸 수 있는 기본 스키마
class MeetingRecordResponse(BaseModel):
    id: int
    title: str
    project_id: Optional[int]
    status: Optional[str] = None

    class Config:
        orm_mode = True