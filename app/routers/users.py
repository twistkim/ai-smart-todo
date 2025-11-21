# app/routers/users.py

from datetime import datetime
import random
import string

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import models, schemas  # schemas는 나중에 response_model 붙일 때 재활용 가능
from app.deps import get_db, get_current_user

router = APIRouter(
    prefix="/users",
    tags=["users"],
)


def generate_unique_share_code(db: Session, length: int = 8) -> str:
    """Users.share_code가 비어있을 때 생성용 유니크 숫자 코드"""
    while True:
        code = "".join(random.choices(string.digits, k=length))
        exists = (
            db.query(models.User)
            .filter(models.User.share_code == code)
            .first()
        )
        if not exists:
            return code


@router.get("/me")
def get_my_profile(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    마이페이지용 내 프로필 조회
    - name, email, share_code, created_at 등
    - share_code가 없으면 여기서 생성해서 저장
    """
    if not current_user.share_code:
        current_user.share_code = generate_unique_share_code(db)
        db.commit()
        db.refresh(current_user)

    # ORM 객체를 그대로 리턴해도 FastAPI가 dict로 변환해줌
    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name,
        "share_code": current_user.share_code,
        "created_at": current_user.created_at,
    }


class UserUpdateRequest(BaseModel):
    """
    마이페이지에서 수정할 수 있는 필드만 정의
    지금은 name만 수정 (추후 알림/캘린더 옵션 추가 가능)
    """
    name: str | None = None


@router.put("/me")
def update_my_profile(
    payload: UserUpdateRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    내 프로필 수정 (현재는 name만 지원)
    """
    changed = False

    if payload.name is not None and payload.name.strip():
        current_user.name = payload.name.strip()
        changed = True

    if not changed:
        # 바뀐 게 없으면 현재 값 그대로 반환
        return {
            "id": current_user.id,
            "email": current_user.email,
            "name": current_user.name,
            "share_code": current_user.share_code,
            "created_at": current_user.created_at,
        }

    db.commit()
    db.refresh(current_user)

    return {
        "id": current_user.id,
        "email": current_user.email,
        "name": current_user.name,
        "share_code": current_user.share_code,
        "created_at": current_user.created_at,
    }


class ShareSubscribeRequest(BaseModel):
    """친구의 공유코드로 구독 요청"""
    share_code: str


@router.get("/me/subscriptions")
def list_my_subscriptions(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    내가 구독하고 있는 사람들 목록
    프론트에서 기대하는 형태:
    [
      {
        "id": sub_id,
        "target_user": {
          "id": ...,
          "email": ...,
          "name": ...,
          "share_code": ...
        },
        "created_at": ...
      },
      ...
    ]
    """
    rows = (
        db.query(models.SharedSubscription, models.User)
        .join(
            models.User,
            models.SharedSubscription.target_user_id == models.User.id,
        )
        .filter(models.SharedSubscription.subscriber_id == current_user.id)
        .order_by(models.SharedSubscription.created_at.desc())
        .all()
    )

    result = []
    for sub, target in rows:
        result.append(
            {
                "id": sub.id,
                "target_user": {
                    "id": target.id,
                    "email": target.email,
                    "name": target.name,
                    "share_code": target.share_code,
                },
                "created_at": sub.created_at,
            }
        )

    return result


@router.post("/me/subscriptions", status_code=status.HTTP_201_CREATED)
def subscribe_by_share_code(
    payload: ShareSubscribeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    공유 코드로 친구 일정 구독하기
    - share_code -> Users.share_code 매칭
    """
    code = (payload.share_code or "").strip()
    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="공유 코드를 입력해주세요.",
        )

    target = (
        db.query(models.User)
        .filter(models.User.share_code == code)
        .first()
    )

    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 공유 코드를 가진 사용자를 찾을 수 없습니다.",
        )

    if target.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="자기 자신은 구독할 수 없습니다.",
        )

    # 이미 구독 중인지 확인
    exists = (
        db.query(models.SharedSubscription)
        .filter(
            models.SharedSubscription.subscriber_id == current_user.id,
            models.SharedSubscription.target_user_id == target.id,
        )
        .first()
    )

    if exists:
        # 이미 있으면 200으로 그대로 정보 반환
        return {
            "id": exists.id,
            "target_user": {
                "id": target.id,
                "email": target.email,
                "name": target.name,
                "share_code": target.share_code,
            },
            "created_at": exists.created_at,
            "already": True,
        }

    sub = models.SharedSubscription(
        subscriber_id=current_user.id,
        target_user_id=target.id,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)

    return {
        "id": sub.id,
        "target_user": {
            "id": target.id,
            "email": target.email,
            "name": target.name,
            "share_code": target.share_code,
        },
        "created_at": sub.created_at,
        "already": False,
    }


@router.delete("/me/subscriptions/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subscription(
    sub_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    구독 해제
    """
    sub = (
        db.query(models.SharedSubscription)
        .filter(
            models.SharedSubscription.id == sub_id,
            models.SharedSubscription.subscriber_id == current_user.id,
        )
        .first()
    )

    if not sub:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 구독 정보를 찾을 수 없습니다.",
        )

    db.delete(sub)
    db.commit()
    # 204라서 리턴 바디 없음