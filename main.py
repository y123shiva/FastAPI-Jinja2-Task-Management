import os
import time
import asyncio
import uvicorn
from dotenv import load_dotenv

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import Base, engine
from app.routes import tasks_endpoint, html
from app.auth import router as auth_router
from middleware.middleware import LoggingMiddleware
from middleware import error_handler
from logger import logger

# Load environment variables from .env
load_dotenv()

# Get secret key from environment
SECRET_KEY = os.getenv("SECRET_KEY")

# Initialize FastAPI app
app = FastAPI(title="Tasks Management API")


# Custom logging middleware
# app.add_middleware(LoggingMiddleware)

# Add inline performance logger middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.perf_counter()
    logger.info(f"START {request.method} {request.url.path}")
    response = await call_next(request)
    duration = time.perf_counter() - start_time
    response.headers["X-Process-Time"] = str(duration)
    logger.info(f"END {request.method} {request.url.path} - {response.status_code} - Duration: {duration:.4f}s")
    return response


# Add static directory
app.mount("/static", StaticFiles(directory="static"), name="static")

# Jinja2 templates setup
templates = Jinja2Templates(directory="templates")


# Root route (optional)
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "title": "FastAPI Task App"})


# Register routers
app.include_router(auth_router)
app.include_router(tasks_endpoint.router)
app.include_router(html.router)

# Exception handlers
app.add_exception_handler(StarletteHTTPException, error_handler.http_exception_handler)
app.add_exception_handler(RequestValidationError, error_handler.validation_exception_handler)
app.add_exception_handler(Exception, error_handler.generic_exception_handler)


# Async DB init
async def init_models():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created")


# Entry point
if __name__ == "__main__":
    asyncio.run(init_models())
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
