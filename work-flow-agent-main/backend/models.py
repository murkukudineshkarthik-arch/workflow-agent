from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from database import Base


class UserDB(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False, index=True)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)

    workflows = relationship("WorkflowDB", back_populates="user", cascade="all, delete")


class WorkflowDB(Base):
    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, index=True)
    goal = Column(String, nullable=False)
    status = Column(String, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    user = relationship("UserDB", back_populates="workflows")
    tasks = relationship("TaskDB", back_populates="workflow", cascade="all, delete")
    logs = relationship("LogDB", back_populates="workflow", cascade="all, delete")


class TaskDB(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    status = Column(String, nullable=False)
    workflow_id = Column(Integer, ForeignKey("workflows.id"), nullable=False)

    workflow = relationship("WorkflowDB", back_populates="tasks")


class LogDB(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    message = Column(String, nullable=False)
    workflow_id = Column(Integer, ForeignKey("workflows.id"), nullable=False)

    workflow = relationship("WorkflowDB", back_populates="logs")