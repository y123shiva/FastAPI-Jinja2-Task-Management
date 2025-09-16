from fastapi import APIRouter, Depends, HTTPException, status, Request, Body
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database import get_async_db
from app.models import TaskDB, User
from app.schemas import TaskCreate, TaskUpdate, TaskOut
from app.auth import get_current_user
from logger import logger, get_user_task_logger
from fastapi import BackgroundTasks

router = APIRouter(prefix="/task", tags=["Task"])

VALID_STATUSES = {"Failed", "Completed", "In Progress"}


# Background task function to update task status after some logic
async def update_task_status(task_id: int, new_status: str, db: AsyncSession):
    task = await db.get(TaskDB, task_id)
    if task:
        task.status = new_status
        db.add(task)
        await db.commit()
        await db.refresh(task)
        logger.info(f"Task {task_id} status updated to {new_status}")
    else:
        logger.error(f"Task {task_id} not found for status update")


# Create Task
@router.post("/create/", response_model=TaskOut)
async def create_task(
        background_tasks: BackgroundTasks,
        task_in: TaskCreate = Body(...),
        db: AsyncSession = Depends(get_async_db),
        current_user: User = Depends(get_current_user)
):
    try:
        # Set initial status to 'Pending'
        status = "In Progress"

        db_task = TaskDB(**task_in.dict(), owner_id=current_user.id, status=status)
        db.add(db_task)
        await db.commit()
        await db.refresh(db_task)

        task_logger = get_user_task_logger(db_task.id, current_user.id)
        task_logger.info(f"Task created by {current_user.username}: {db_task.title}")

        # Add background task to update status after some logic (e.g., after task completion)
        background_tasks.add_task(update_task_status, db_task.id, "Completed", db)

        return db_task

    except Exception as e:
        logger.error(f"Error creating task in DB for {current_user.username}: {e}")
        raise HTTPException(status_code=500, detail="Failed to create task")


# Fetch all tasks
@router.get("/fetch_all/", response_model=List[TaskOut])
async def read_tasks(
        db: AsyncSession = Depends(get_async_db),
        current_user: User = Depends(get_current_user)
):
    try:
        result = await db.execute(select(TaskDB).where(TaskDB.owner_id == current_user.id))
        tasks = result.scalars().all()

        valid_tasks = []
        for task in tasks:
            if task.status in VALID_STATUSES:
                valid_tasks.append(task)
                task_logger = get_user_task_logger(task.id, current_user.id)
                task_logger.info(f"Task fetched by {current_user.username}")
            else:
                logger.warning(f"Skipping task {task.id} due to invalid status: '{task.status}'")

        return valid_tasks

    except Exception as e:
        logger.error(f"Error fetching tasks for {current_user.username}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch tasks")


# Fetch a single task
@router.get("/fetch/{task_id}", response_model=TaskOut)
async def read_task(
        task_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: User = Depends(get_current_user)
):
    try:
        # Fetch the task for the current user by task_id
        result = await db.execute(
            select(TaskDB).where(TaskDB.id == task_id, TaskDB.owner_id == current_user.id)
        )
        task = result.scalars().first()

        # Check if the task exists, if not raise an exception with a detailed message
        if not task:
            raise HTTPException(
                status_code=404,
                detail=f"Task with ID {task_id} not found for user {current_user.username}"
            )

        # Log the task fetch action
        task_logger = get_user_task_logger(task.id, current_user.id)
        task_logger.info(f"Task fetched by {current_user.username}: {task.id}")

        return task

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching task {task_id} for {current_user.username}: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch task")


# Update Task
@router.put("/update/{task_id}", response_model=TaskOut)
async def update_task(
        task_id: int,
        task_in: TaskUpdate = Body(...),
        db: AsyncSession = Depends(get_async_db),
        current_user: User = Depends(get_current_user)
):
    logger.info(f"Update request received for task_id={task_id} by user={current_user.username}")

    try:
        result = await db.execute(
            select(TaskDB).where(TaskDB.id == task_id, TaskDB.owner_id == current_user.id)
        )
        task = result.scalars().first()

        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        updated_fields = []

        if task_in.title and task_in.title != task.title:
            updated_fields.append(f"title: '{task.title}' -> '{task_in.title}'")
            task.title = task_in.title

        if task_in.description and task_in.description != task.description:
            updated_fields.append(f"description: '{task.description}' -> '{task_in.description}'")
            task.description = task_in.description

        if task_in.status:
            if task_in.status not in VALID_STATUSES:
                raise HTTPException(status_code=400, detail="Invalid status.")
            if task.status != task_in.status:
                updated_fields.append(f"status: '{task.status}' -> '{task_in.status}'")
                task.status = task_in.status

        if not updated_fields:
            raise HTTPException(status_code=400, detail="No changes to update")

        await db.commit()
        await db.refresh(task)

        task_logger = get_user_task_logger(task.id, current_user.id)
        task_logger.info(f"[UPDATED] by {current_user.username} | Changes: {', '.join(updated_fields)}")

        return task

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unhandled error updating task {task_id} for {current_user.username}: {e}")
        raise HTTPException(status_code=500, detail="Failed to update task")


# Delete Task
@router.delete("/delete/{task_id}", response_model=dict)
async def delete_task(
        task_id: int,
        db: AsyncSession = Depends(get_async_db),
        current_user: User = Depends(get_current_user)
):
    try:
        result = await db.execute(
            select(TaskDB).where(TaskDB.id == task_id, TaskDB.owner_id == current_user.id)
        )
        task = result.scalars().first()

        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        await db.delete(task)
        await db.commit()

        task_logger = get_user_task_logger(task.id, current_user.id)
        task_logger.info(f"Task deleted by {current_user.username}: '{task.title}'")

        return {"message": "Task deleted successfully", "id": task.id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting task {task_id} for {current_user.username}: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete task")
