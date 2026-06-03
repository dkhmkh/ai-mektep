from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from app.models import Schedule, Class, Subject, User, ClassStudent, Role

router = APIRouter(prefix="/api/schedule", tags=["schedule"])

DAYS = {1: "Пн", 2: "Вт", 3: "Ср", 4: "Чт", 5: "Пт", 6: "Сб"}


class ScheduleCreate(BaseModel):
    class_id: int
    subject_id: int
    teacher_id: int
    day_of_week: int
    lesson_number: int
    room: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None


@router.get("")
async def get_schedule(
    request: Request,
    class_id: Optional[int] = None,
    teacher_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    query = db.query(Schedule)

    if user.role == Role.STUDENT:
        cs = db.query(ClassStudent).filter(ClassStudent.student_id == user.id).first()
        if cs:
            query = query.filter(Schedule.class_id == cs.class_id)
    elif user.role == Role.TEACHER:
        query = query.filter(Schedule.teacher_id == user.id)
    elif user.role == Role.PARENT:
        from app.models import StudentParent
        sp = db.query(StudentParent).filter(StudentParent.parent_id == user.id).first()
        if sp:
            cs = db.query(ClassStudent).filter(ClassStudent.student_id == sp.student_id).first()
            if cs:
                query = query.filter(Schedule.class_id == cs.class_id)
    else:
        if class_id:
            query = query.filter(Schedule.class_id == class_id)
        if teacher_id:
            query = query.filter(Schedule.teacher_id == teacher_id)

    schedules = query.order_by(Schedule.day_of_week, Schedule.lesson_number).all()
    result = []
    for s in schedules:
        cls = db.query(Class).filter(Class.id == s.class_id).first()
        subj = db.query(Subject).filter(Subject.id == s.subject_id).first()
        teacher = db.query(User).filter(User.id == s.teacher_id).first()
        result.append({
            "id": s.id,
            "class_id": s.class_id,
            "class_name": cls.name if cls else "",
            "subject_id": s.subject_id,
            "subject_name": subj.name if subj else "",
            "teacher_id": s.teacher_id,
            "teacher_name": teacher.full_name if teacher else "",
            "day_of_week": s.day_of_week,
            "day_name": DAYS.get(s.day_of_week, ""),
            "lesson_number": s.lesson_number,
            "room": s.room,
            "start_time": s.start_time,
            "end_time": s.end_time
        })
    return result


@router.post("")
async def create_schedule(
    sched: ScheduleCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.ADMIN]:
        raise HTTPException(status_code=403)

    new_sched = Schedule(**sched.dict())
    db.add(new_sched)
    db.commit()
    db.refresh(new_sched)
    return {"id": new_sched.id, "message": "Created"}


@router.delete("/{sched_id}")
async def delete_schedule(
    sched_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.ADMIN]:
        raise HTTPException(status_code=403)
    s = db.query(Schedule).filter(Schedule.id == sched_id).first()
    if not s:
        raise HTTPException(status_code=404)
    db.delete(s)
    db.commit()
    return {"message": "Deleted"}
