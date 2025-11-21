# app/auth.py

import httpx
from urllib.parse import urlencode

from datetime import datetime, timedelta, timezone
from typing import Optional

import os
from dotenv import load_dotenv
from jose import jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app import models

# .env 로드
load_dotenv()

# JWT 설정: deps.py와 동일한 값이어야 함
from app.deps import SECRET_KEY, ALGORITHM  # 한 곳에서만 관리하도록 deps에서 가져옴

# 토큰 만료 시간 (분)
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))

# 비밀번호 해싱용 컨텍스트 (Bcrypt)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ------------------------
# 비밀번호 관련 유틸
# ------------------------
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    사용자가 입력한 평문 비밀번호와 DB에 저장된 해시를 비교.
    """
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """
    비밀번호를 Bcrypt로 해시.
    """
    return pwd_context.hash(password)


# ------------------------
# JWT 토큰 생성
# ------------------------
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    JWT 액세스 토큰 생성.
    - data 딕셔너리를 복사해서 'exp' 클레임을 추가한 뒤 인코딩.
    - 일반적으로 data에 {"sub": str(user.id)} 와 같이 user_id를 넣어서 사용.
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


# ------------------------
# 유저 인증 & 생성 로직
# ------------------------
def authenticate_user(db: Session, email: str, password: str) -> Optional[models.User]:
    """
    이메일과 비밀번호로 사용자를 인증.
    - 이메일로 유저를 찾고
    - 비밀번호가 맞는지 확인해서
    - 성공 시 User 객체, 실패 시 None 반환.
    """
    user = db.query(models.User).filter(models.User.email == email).first()
    if not user:
        return None

    # 소셜 로그인 유저처럼 password_hash 가 없을 수도 있으므로 방어
    if not user.password_hash:
        return None

    if not verify_password(password, user.password_hash):
        return None

    return user


def generate_unique_share_code(db: Session, length: int = 8) -> str:
    """
    Users.share_code에 저장할 고유 공유코드 생성.
    - uuid4 기반으로 난수 생성 후 중복 확인.
    """
    import uuid

    while True:
        code = uuid.uuid4().hex[:length]
        exists = db.query(models.User).filter(models.User.share_code == code).first()
        if not exists:
            return code


def create_user(db: Session, email: str, password: str | None, name: str) -> models.User:
    """ 
    새 유저 생성.
    - 이메일/비밀번호 회원가입: password가 문자열로 들어옴 → bcrypt 해싱.
    - 소셜 로그인(구글 등): password가 None이면 비밀번호 해싱 없이 생성.
    """
    if password is not None:
        hashed_password = get_password_hash(password)
    else:
        hashed_password = None  # 소셜 로그인 유저는 비밀번호 로그인 불가

    share_code = generate_unique_share_code(db)

    db_user = models.User(
        email=email,
        password_hash=hashed_password,
        name=name,
        share_code=share_code,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user


# ------------------------
# Google OAuth2 헬퍼
# ------------------------
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI")


def get_google_auth_url() -> str:
    """
    구글 로그인 페이지 URL 생성.
    """
    if not GOOGLE_CLIENT_ID or not GOOGLE_REDIRECT_URI:
        raise RuntimeError("GOOGLE_CLIENT_ID 또는 GOOGLE_REDIRECT_URI가 설정되지 않았습니다.")

    base = "https://accounts.google.com/o/oauth2/v2/auth"
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
        "prompt": "consent",
    }
    return f"{base}?{urlencode(params)}"


def get_google_userinfo_by_code(code: str) -> dict:
    """
    구글에서 authorization code를 받아서
    액세스 토큰 교환 → 유저 정보 가져오기.
    """
    if not (GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI):
        raise RuntimeError("Google OAuth 설정(GOOGLE_CLIENT_*)이 누락되었습니다.")

    token_url = "https://oauth2.googleapis.com/token"
    data = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code",
    }

    # 1) 코드로 토큰 교환
    token_resp = httpx.post(token_url, data=data, timeout=10)
    token_resp.raise_for_status()
    token_data = token_resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("Google access_token을 가져오지 못했습니다.")

    # 2) 토큰으로 userinfo 조회
    userinfo_url = "https://www.googleapis.com/oauth2/v2/userinfo"
    userinfo_resp = httpx.get(
        userinfo_url,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=10,
    )
    userinfo_resp.raise_for_status()
    return userinfo_resp.json()