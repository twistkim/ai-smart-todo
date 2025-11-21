from dotenv import load_dotenv
import os

load_dotenv()   # ← .env 자동 로딩

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.routers import auth as auth_router
from app.routers import projects as projects_router    
from app.routers import tasks as tasks_router   
from app.routers import meetings as meetings_router        
from app.routers import users as users_router 

# FastAPI 앱 생성
app = FastAPI(
    title="AI 스마트 일정관리",
    description="회의록 기반 AI 스마트 할 일/일정 관리 시스템",
    version="0.1.0",
)

# 정적 파일(static) 경로 마운트
app.mount("/static", StaticFiles(directory="static"), name="static")

# 템플릿(Jinja2) 설정
templates = Jinja2Templates(directory="templates")

# 라우터 등록
app.include_router(auth_router.router)
app.include_router(projects_router.router)
app.include_router(tasks_router.router)
app.include_router(meetings_router.router)
app.include_router(users_router.router) 


@app.get("/health")
def health_check():
    """
    헬스 체크용 엔드포인트.
    서버/배포 상태 확인용으로 사용.
    """
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """
    기본 진입 페이지.
    일단은 로그인 화면을 기본으로 보여주도록 설정.
    나중에 로그인 세션 있으면 대시보드로 리다이렉트하도록 바꿀 수 있음.
    """
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/index", response_class=HTMLResponse)
async def index(request: Request):
    """
    로그인 이후 메인 대시보드 페이지.
    /templates/index.html 을 렌더링한다.
    """
    return templates.TemplateResponse("index.html", {"request": request})