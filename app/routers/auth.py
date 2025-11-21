from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from app import models
from app import auth as auth_service
from app.deps import get_db, get_current_user

from fastapi.responses import RedirectResponse
import secrets

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
)


# ------------------------
# Pydantic 스키마 (임시)
# 나중에 app/schemas.py로 옮길 수 있음
# ------------------------
class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: str
    share_code: str | None = None

    class Config:
        from_attributes = True  # SQLAlchemy 모델 -> Pydantic 변환 허용


# ------------------------
# 회원가입
# ------------------------
@router.post("/register", response_model=Token)
def register(
    user_in: UserCreate,
    db: Session = Depends(get_db),
) -> Any:
    """
    이메일/비밀번호/이름으로 회원가입 후, 바로 액세스 토큰 발급.
    """

    # 이메일 중복 체크
    existing = db.query(models.User).filter(models.User.email == user_in.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="이미 사용 중인 이메일입니다.",
        )

    user = auth_service.create_user(
        db=db,
        email=user_in.email,
        password=user_in.password,
        name=user_in.name,
    )

    # JWT 토큰 생성 (sub = user.id)
    access_token_expires = timedelta(
        minutes=auth_service.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    access_token = auth_service.create_access_token(
        data={"sub": str(user.id)}, expires_delta=access_token_expires
    )

    return {"access_token": access_token, "token_type": "bearer"}


# ------------------------
# 로그인 (폼 방식 / JSON 둘 다 가능하게 확장 가능)
# ------------------------
@router.post("/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Any:
    """
    OAuth2PasswordRequestForm 방식 로그인 (username=email).
    - 클라이언트는 x-www-form-urlencoded 로 username, password 전송.
    - deps.py의 OAuth2PasswordBearer(tokenUrl="/auth/login") 과 맞춰져 있음.
    """
    # username 필드에 이메일을 받는 방식
    user = auth_service.authenticate_user(db, email=form_data.username, password=form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="이메일 또는 비밀번호가 올바르지 않습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(
        minutes=auth_service.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    access_token = auth_service.create_access_token(
        data={"sub": str(user.id)}, expires_delta=access_token_expires
    )

    return {"access_token": access_token, "token_type": "bearer"}


# ------------------------
# 현재 로그인한 유저 정보
# ------------------------
@router.get("/me", response_model=UserOut)
def read_me(
    current_user: models.User = Depends(get_current_user),
) -> Any:
    """
    Bearer 토큰을 통해 현재 로그인한 유저 정보 조회.
    """
    return current_user


# ------------------------
# Google OAuth2 로그인 시작
# ------------------------
@router.get("/google/login")
def google_login():
  """
  구글 로그인 페이지로 리다이렉트.
  """
  try:
      url = auth_service.get_google_auth_url()
  except RuntimeError as e:
      raise HTTPException(
          status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
          detail=str(e),
      )
  return RedirectResponse(url=url)


# ------------------------
# Google OAuth2 콜백
# ------------------------
@router.get("/google/callback")
def google_callback(
    code: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    """
    구글에서 리다이렉트해주는 콜백 엔드포인트.
    - code로 구글 유저정보를 가져오고
    - 우리 서비스의 User와 매칭/생성한 뒤
    - JWT 발급 후 /#token=... 으로 리다이렉트
    """
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Google OAuth 오류: {error}",
        )

    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google OAuth code가 없습니다.",
        )

    try:
        userinfo = auth_service.get_google_userinfo_by_code(code)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Google 인증에 실패했습니다: {e}",
        )

    email = userinfo.get("email")
    name = userinfo.get("name") or email

    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google 계정에서 이메일 정보를 가져올 수 없습니다.",
        )

    # 1) 기존 유저 있는지 확인
    user = db.query(models.User).filter(models.User.email == email).first()

    # 2) 없으면 새 계정 생성 (임시 랜덤 비밀번호)
    if not user:
        user = auth_service.create_user(
            db=db,
            email=email,
            password=None,
            name=name,
        )

    # 3) JWT 발급 (sub = user.id)
    access_token_expires = timedelta(
        minutes=auth_service.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    access_token = auth_service.create_access_token(
        data={"sub": str(user.id)}, expires_delta=access_token_expires
    )

    # 4) 프론트로 리다이렉트: /index#token=JWT
    redirect_url = f"/index#token={access_token}"
    return RedirectResponse(url=redirect_url)