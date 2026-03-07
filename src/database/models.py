from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship

from src.database.base import Base


class Users(Base):
    __tablename__ = "users"
    user_id = Column(Integer, primary_key=True)

    requirements = relationship("Requirements", back_populates="user")
    resume = relationship("Resumes", back_populates="user")


class Resumes(Base):
    __tablename__ = 'resumes'
    resume_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    requirement_id = Column(Integer, ForeignKey('requirements.requirement_id'), nullable=False)
    resume = Column(String(20000), nullable=False)

    user = relationship("Users", back_populates="resume")
    requirement = relationship("Requirements", back_populates="resume")
    processing = relationship("Processing", uselist=False, back_populates="resume")


class Requirements(Base):
    __tablename__ = "requirements"
    requirement_id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    requirement = Column(String(10000), nullable=False)

    user = relationship("Users", back_populates="requirements")
    resume = relationship("Resumes", back_populates="requirement")
    processing = relationship("Processing", back_populates="requirements")


class Processing(Base):
    __tablename__ = "processing"
    processing_id = Column(Integer, primary_key=True, autoincrement=True)
    requirement_id = Column(Integer, ForeignKey("requirements.requirement_id"), nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.resume_id"), nullable=False)
    user_id = Column(Integer, nullable=False)

    requirements = relationship("Requirements", back_populates="processing")
    resume = relationship("Resumes", back_populates="processing")