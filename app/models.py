# app/models.py

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Enum,
    JSON,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base


# 1) Users (사용자)
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    name = Column(String(100), nullable=False)

    # 구글 캘린더 연동 토큰 (JSON 문자열로 저장하거나 토큰 raw로 저장 가능)
    google_token = Column(Text, nullable=True)

    # 공유 코드 (난수, 초대/공유용)
    share_code = Column(String(32), unique=True, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # 관계들
    projects = relationship("Project", back_populates="owner", cascade="all, delete-orphan")
    tasks = relationship("Task", back_populates="owner", cascade="all, delete-orphan")
    meeting_records = relationship(
        "MeetingRecord", back_populates="owner", cascade="all, delete-orphan"
    )

    # 내가 다른 사람을 구독하는 관계 (subscriber_id = 나)
    subscriptions = relationship(
        "SharedSubscription",
        foreign_keys="SharedSubscription.subscriber_id",
        back_populates="subscriber",
        cascade="all, delete-orphan",
    )

    # 나를 구독하는 사람들 (target_user_id = 나)
    subscribers = relationship(
        "SharedSubscription",
        foreign_keys="SharedSubscription.target_user_id",
        back_populates="target_user",
        cascade="all, delete-orphan",
    )


# 2) Projects (프로젝트)
class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    title = Column(String(255), nullable=False)
    color = Column(String(20), nullable=True)  # 예: "#FF5733" 또는 tailwind 색상 이름 등

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # 관계
    owner = relationship("User", back_populates="projects")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    meeting_records = relationship(
        "MeetingRecord",
        back_populates="project",
        cascade="all, delete-orphan",
    )


# 3) Tasks (할 일)
class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)

    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)

    # 업무, 개인, 미팅 등
    category = Column(
        Enum("work", "personal", "meeting", "etc", name="task_category"),
        nullable=False,
        server_default="work",
    )

    due_date = Column(Date, nullable=True)
    is_completed = Column(Boolean, nullable=False, server_default="0")

    # 'manual' 또는 'ai'
    source = Column(String(20), nullable=False, server_default="manual")

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # 관계
    owner = relationship("User", back_populates="tasks")
    project = relationship("Project", back_populates="tasks")
    subtasks = relationship(
        "SubTask",
        back_populates="task",
        cascade="all, delete-orphan",
    )


# 4) SubTasks (세부 항목)
class SubTask(Base):
    __tablename__ = "subtasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False)

    title = Column(String(255), nullable=False)
    is_completed = Column(Boolean, nullable=False, server_default="0")

    # 관계
    task = relationship("Task", back_populates="subtasks")


# 5) MeetingRecords (회의록)
class MeetingRecord(Base):
    __tablename__ = "meeting_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)

    title = Column(String(255), nullable=False)

    # 업로드한 원본 텍스트
    original_text = Column(Text, nullable=False)

    # AI가 분석한 JSON 결과 (할 일 후보, 요약 등)
    ai_result_json = Column(JSON, nullable=True)

    # 'PENDING'(검토 전), 'PROCESSED'(등록 완료)
    status = Column(
        Enum("PENDING", "PROCESSED", name="meeting_status"),
        nullable=False,
        server_default="PENDING",
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # 관계
    owner = relationship("User", back_populates="meeting_records")
    project = relationship("Project", back_populates="meeting_records")


# 6) SharedSubscriptions (공유 구독)
class SharedSubscription(Base):
    __tablename__ = "shared_subscriptions"

    id = Column(Integer, primary_key=True, index=True)

    # 보는 사람 (나)
    subscriber_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # 보여주는 사람 (친구)
    target_user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # 관계 (같은 User를 두 번 참조하므로 foreign_keys 지정)
    subscriber = relationship(
        "User",
        foreign_keys=[subscriber_id],
        back_populates="subscriptions",
    )
    target_user = relationship(
        "User",
        foreign_keys=[target_user_id],
        back_populates="subscribers",
    )