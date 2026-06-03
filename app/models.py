from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text,
    ForeignKey, Enum as SAEnum, JSON
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import enum


class Role(str, enum.Enum):
    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"
    PARENT = "parent"


class AttendanceStatus(str, enum.Enum):
    PRESENT = "present"
    ABSENT_SICK = "absent_sick"
    ABSENT_EXCUSED = "absent_excused"
    ABSENT_UNEXCUSED = "absent_unexcused"


class DayOfWeek(int, enum.Enum):
    MONDAY = 1
    TUESDAY = 2
    WEDNESDAY = 3
    THURSDAY = 4
    FRIDAY = 5
    SATURDAY = 6


class School(Base):
    __tablename__ = "schools"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    city = Column(String(100))
    region = Column(String(100))
    address = Column(String(300))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    users = relationship("User", back_populates="school")
    classes = relationship("Class", back_populates="school")
    subjects = relationship("Subject", back_populates="school")


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    full_name = Column(String(200), nullable=False)
    hashed_password = Column(String(200), nullable=False)
    role = Column(SAEnum(Role), nullable=False)
    school_id = Column(Integer, ForeignKey("schools.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    lang = Column(String(5), default="ru")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    school = relationship("School", back_populates="users")
    taught_classes = relationship("TeacherSubjectClass", back_populates="teacher",
                                  foreign_keys="TeacherSubjectClass.teacher_id")
    student_grades = relationship("Grade", back_populates="student",
                                  foreign_keys="Grade.student_id")
    teacher_grades = relationship("Grade", back_populates="teacher",
                                  foreign_keys="Grade.teacher_id")
    attendances = relationship("Attendance", back_populates="student")
    notifications = relationship("Notification", back_populates="user")
    ai_conversations = relationship("AIConversation", back_populates="user")
    class_membership = relationship("ClassStudent", back_populates="student")


class Class(Base):
    __tablename__ = "classes"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(20), nullable=False)
    grade_number = Column(Integer, nullable=False)
    school_id = Column(Integer, ForeignKey("schools.id"), nullable=False)
    class_teacher_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    academic_year = Column(String(10), default="2025-2026")

    school = relationship("School", back_populates="classes")
    class_teacher = relationship("User", foreign_keys=[class_teacher_id])
    students = relationship("ClassStudent", back_populates="class_")
    schedules = relationship("Schedule", back_populates="class_")
    subject_classes = relationship("TeacherSubjectClass", back_populates="class_")


class ClassStudent(Base):
    __tablename__ = "class_students"
    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=False)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    class_ = relationship("Class", back_populates="students")
    student = relationship("User", back_populates="class_membership")


class Subject(Base):
    __tablename__ = "subjects"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    name_kk = Column(String(100))
    name_en = Column(String(100))
    school_id = Column(Integer, ForeignKey("schools.id"), nullable=False)

    school = relationship("School", back_populates="subjects")
    teacher_classes = relationship("TeacherSubjectClass", back_populates="subject")
    grades = relationship("Grade", back_populates="subject")
    attendances = relationship("Attendance", back_populates="subject")
    schedules = relationship("Schedule", back_populates="subject")
    homeworks = relationship("Homework", back_populates="subject")


class TeacherSubjectClass(Base):
    __tablename__ = "teacher_subject_classes"
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=False)

    teacher = relationship("User", back_populates="taught_classes",
                           foreign_keys=[teacher_id])
    subject = relationship("Subject", back_populates="teacher_classes")
    class_ = relationship("Class", back_populates="subject_classes")


class Grade(Base):
    __tablename__ = "grades"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    value = Column(Float, nullable=False)
    grade_type = Column(String(50), default="current")
    comment = Column(Text)
    date = Column(DateTime(timezone=True), server_default=func.now())
    period = Column(String(20), default="Q1")

    student = relationship("User", back_populates="student_grades",
                           foreign_keys=[student_id])
    teacher = relationship("User", back_populates="teacher_grades",
                           foreign_keys=[teacher_id])
    subject = relationship("Subject", back_populates="grades")


class Attendance(Base):
    __tablename__ = "attendances"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=True)
    class_date = Column(DateTime(timezone=True), nullable=False)
    lesson_number = Column(Integer, default=1)
    status = Column(SAEnum(AttendanceStatus), default=AttendanceStatus.PRESENT)
    note = Column(Text)
    recorded_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    student = relationship("User", back_populates="attendances", foreign_keys=[student_id])
    subject = relationship("Subject", back_populates="attendances")


class Schedule(Base):
    __tablename__ = "schedules"
    id = Column(Integer, primary_key=True, index=True)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    day_of_week = Column(Integer, nullable=False)
    lesson_number = Column(Integer, nullable=False)
    room = Column(String(20))
    start_time = Column(String(10))
    end_time = Column(String(10))

    class_ = relationship("Class", back_populates="schedules")
    subject = relationship("Subject", back_populates="schedules")
    teacher = relationship("User", foreign_keys=[teacher_id])


class Homework(Base):
    __tablename__ = "homeworks"
    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    class_id = Column(Integer, ForeignKey("classes.id"), nullable=False)
    teacher_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    due_date = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    subject = relationship("Subject", back_populates="homeworks")
    teacher = relationship("User", foreign_keys=[teacher_id])


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=False)
    body = Column(Text, nullable=False)
    type = Column(String(50), default="info")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="notifications")


class AIConversation(Base):
    __tablename__ = "ai_conversations"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    role_type = Column(String(20))
    title = Column(String(200))
    messages = Column(JSON, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", back_populates="ai_conversations")


class StudentParent(Base):
    __tablename__ = "student_parents"
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    parent_id = Column(Integer, ForeignKey("users.id"), nullable=False)
