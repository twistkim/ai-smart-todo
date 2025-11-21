# app/database.py

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

# .env 파일 로드
load_dotenv()

# 예시:
# DATABASE_URL="mysql+pymysql://user:password@localhost:3306/ai_smart_todo?charset=utf8mb4"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://user:password@localhost:3306/ai_smart_todo?charset=utf8mb4",
)

if not DATABASE_URL:
    raise ValueError("DATABASE_URL 환경변수가 설정되어 있지 않습니다.")

# MySQL 엔진 생성
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,  # 연결 체크
    echo=False,          # 디버깅용으로 True로 바꾸면 SQL 로그가 찍힘
)

# 세션 팩토리
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base 클래스 (모든 모델이 상속)
Base = declarative_base()