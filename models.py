from sqlalchemy import Column, Integer, String, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, index=True)
    hashed_password = Column(String(255))

    task = relationship("TaskDB", back_populates="owner", cascade="all, delete")


class TaskDB(Base):
    __tablename__ = "taskdb"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255))
    description = Column(String(1000), nullable=True)

    # Add status string column
    status = Column(String(50), default="In Progress")  # Allowed: In Progress, Failed, Completed

    owner_id = Column(Integer, ForeignKey("users.id"))
    owner = relationship("User", back_populates="task")
