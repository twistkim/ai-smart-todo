# app/deps.py

from typing import Generator, Optional

import os
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app import models

# .env 로드
load_dotenv()

# JWT 설정 (auth.py에서 토큰 만들 때 이 값과 동일하게 써야 함)
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "change_this_secret_key")
ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

# 로그인 시 토큰을 발급해 줄 엔드포인트 경로와 맞춰야 함
# 나중에 /auth/login 으로 토큰 발급 API 만들 예정
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_db() -> Generator[Session, None, None]:
    """
    요청마다 독립적인 DB 세션을 열고,
    요청 처리가 끝난 후에는 반드시 닫아주는 의존성.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def decode_token(token: str) -> Optional[int]:
    """
    JWT 토큰을 디코드해서 user_id를 추출하는 헬퍼 함수.
    - 'sub' 클레임에 user_id(int)를 넣는다는 가정 하에 작성.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        if sub is None:
            return None

        # user_id를 문자열로 넣어둘 것이므로 int로 캐스팅
        user_id = int(sub)
        return user_id
    except (JWTError, ValueError):
        return None


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """
    Authorization 헤더에 담긴 Bearer 토큰(JWT)을 검증하고,
    해당 유저를 DB에서 조회해서 반환.

    - 나중에 auth.py에서 토큰 발급 시, payload에 'sub': user_id 를 넣도록 맞출 예정.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="인증 정보가 유효하지 않습니다.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user_id = decode_token(token)
    if user_id is None:
        raise credentials_exception

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise credentials_exception

    return user


def get_current_active_user(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    """
    필요하다면 '비활성 사용자' 개념(예: is_active 필드)을 도입했을 때 확장용.
    지금은 단순히 current_user를 그대로 반환.
    """
    # 예: if not current_user.is_active: raise HTTPException(...)
    return current_user