from datetime import datetime
from fastapi import Query, APIRouter, Request, Depends, Form, Cookie
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from jose import jwt, JWTError

from app.database import get_async_db
from app.models import User, TaskDB
from app.auth import verify_password, create_access_token
from config import SECRET_KEY
from app.auth import ALGORITHM

router = APIRouter(prefix="/app", tags=["HTML Pages"])
templates = Jinja2Templates(directory="templates")


# Utility to get user from JWT cookie
async def get_user_from_token(token: str, db: AsyncSession) -> User | None:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if not username:
            return None
        result = await db.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()
    except JWTError:
        return None


@router.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.post("/login")
async def login_user(
        request: Request,
        username: str = Form(...),
        password: str = Form(...),
        db: AsyncSession = Depends(get_async_db)
):
    try:
        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()

        if not user or not verify_password(password, user.hashed_password):
            return templates.TemplateResponse("login.html", {
                "request": request,
                "error": "Invalid username or password"
            })

        token = create_access_token(data={"sub": user.username})
        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("access_token", token)
        response.set_cookie("flash_message", "Login Successful!")
        return response

    except Exception as e:
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error": f"Login failed: {str(e)}"
        })


@router.get("/dashboard")
async def dashboard(
        request: Request,
        access_token: str = Cookie(None),
        status: str = Query(None),
        limit: int = Query(10, ge=1),
        offset: int = Query(0, ge=0),
        db: AsyncSession = Depends(get_async_db)
):
    try:
        if not access_token:
            return RedirectResponse("/app/login")

        user = await get_user_from_token(access_token, db)
        if not user:
            return RedirectResponse("/app/login")

        query = select(TaskDB).where(TaskDB.owner_id == user.id)
        if status in ["In Progress", "Completed", "Failed"]:
            query = query.where(TaskDB.status == status)

        result = await db.execute(query)
        all_tasks = result.scalars().all()
        total_tasks = len(all_tasks)
        tasks = all_tasks[offset:offset + limit]

        flash_message = request.cookies.get("flash_message")
        response = templates.TemplateResponse("dashboard.html", {
            "request": request,
            "username": user.username,
            "tasks": tasks,
            "status": status,
            "flash_message": flash_message,
            "limit": limit,
            "offset": offset,
            "total_tasks": total_tasks
        })

        if flash_message:
            response.delete_cookie("flash_message")
        return response

    except Exception as e:
        return templates.TemplateResponse("dashboard.html", {
            "request": request,
            "username": "",
            "tasks": [],
            "status": status,
            "flash_message": f"Error loading dashboard: {str(e)}",
            "limit": 10,
            "offset": 0,
            "total_tasks": 0
        })


@router.post("/dashboard")
async def create_task_from_form(
        request: Request,
        title: str = Form(...),
        description: str = Form(""),
        access_token: str = Cookie(None),
        db: AsyncSession = Depends(get_async_db)
):
    try:
        if not access_token:
            return RedirectResponse("/app/login")

        user = await get_user_from_token(access_token, db)
        if not user:
            return RedirectResponse("/app/login")

        task = TaskDB(title=title, description=description, owner_id=user.id, status="In Progress")
        db.add(task)
        await db.commit()
        await db.refresh(task)

        task.status = "Completed"
        await db.commit()

        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("flash_message", "Task created and marked as Completed!")
        return response

    except Exception as e:
        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("flash_message", f"Error creating task: {str(e)}")
        return response


@router.get("/task/update/{task_id}")
async def edit_task_page(task_id: int, request: Request, access_token: str = Cookie(None),
                         db: AsyncSession = Depends(get_async_db)):
    try:
        user = await get_user_from_token(access_token, db)
        if not user:
            return RedirectResponse("/app/login")

        result = await db.execute(select(TaskDB).where(TaskDB.id == task_id, TaskDB.owner_id == user.id))
        task = result.scalar_one_or_none()
        if not task:
            return RedirectResponse("/app/dashboard")

        return templates.TemplateResponse("edit_task.html", {"request": request, "task": task})
    except Exception as e:
        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("flash_message", f"Error loading edit page: {str(e)}")
        return response


@router.post("/task/update/{task_id}")
async def update_task_from_form(
        task_id: int,
        request: Request,
        title: str = Form(...),
        description: str = Form(""),
        status: str = Form(...),
        access_token: str = Cookie(None),
        db: AsyncSession = Depends(get_async_db)
):
    try:
        user = await get_user_from_token(access_token, db)
        if not user:
            return RedirectResponse("/app/login")

        result = await db.execute(select(TaskDB).where(TaskDB.id == task_id, TaskDB.owner_id == user.id))
        task = result.scalar_one_or_none()
        if not task:
            return RedirectResponse("/app/dashboard")

        task.title = title
        task.description = description
        task.status = status
        await db.commit()
        await db.refresh(task)

        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("flash_message", "Task updated successfully!")
        return response
    except Exception as e:
        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("flash_message", f"Error updating task: {str(e)}")
        return response


@router.post("/task/delete/{task_id}")
async def delete_task_from_form(
        task_id: int,
        access_token: str = Cookie(None),
        db: AsyncSession = Depends(get_async_db)
):
    try:
        user = await get_user_from_token(access_token, db)
        if not user:
            return RedirectResponse("/app/login")

        result = await db.execute(select(TaskDB).where(TaskDB.id == task_id, TaskDB.owner_id == user.id))
        task = result.scalar_one_or_none()
        if task:
            await db.delete(task)
            await db.commit()

        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("flash_message", "Task deleted successfully!")
        return response
    except Exception as e:
        response = RedirectResponse("/app/dashboard", status_code=302)
        response.set_cookie("flash_message", f"Error deleting task: {str(e)}")
        return response


@router.get("/logout")
async def logout():
    response = RedirectResponse(url="/app/login", status_code=302)
    response.delete_cookie("access_token")
    response.delete_cookie("flash_message")
    return response
