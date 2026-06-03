from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional
from datetime import datetime
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from app.models import Grade, User, Subject, Class, ClassStudent, Role, TeacherSubjectClass

router = APIRouter(prefix="/api/grades", tags=["grades"])


class GradeCreate(BaseModel):
    student_id: int
    subject_id: int
    value: float
    grade_type: str = "current"
    comment: Optional[str] = None
    period: str = "Q1"


class GradeUpdate(BaseModel):
    value: Optional[float] = None
    grade_type: Optional[str] = None
    comment: Optional[str] = None


@router.get("")
async def get_grades(
    request: Request,
    class_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    student_id: Optional[int] = None,
    period: Optional[str] = None,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    query = db.query(Grade)

    if user.role == Role.STUDENT:
        query = query.filter(Grade.student_id == user.id)
    elif user.role == Role.PARENT:
        from app.models import StudentParent
        child_ids = [sp.student_id for sp in
                     db.query(StudentParent).filter(StudentParent.parent_id == user.id).all()]
        query = query.filter(Grade.student_id.in_(child_ids))
    elif user.role == Role.TEACHER:
        if student_id:
            query = query.filter(Grade.student_id == student_id)
        if class_id:
            student_ids = [cs.student_id for cs in
                           db.query(ClassStudent).filter(ClassStudent.class_id == class_id).all()]
            query = query.filter(Grade.student_id.in_(student_ids))
    elif user.role == Role.ADMIN:
        if student_id:
            query = query.filter(Grade.student_id == student_id)
        if class_id:
            student_ids = [cs.student_id for cs in
                           db.query(ClassStudent).filter(ClassStudent.class_id == class_id).all()]
            query = query.filter(Grade.student_id.in_(student_ids))

    if subject_id:
        query = query.filter(Grade.subject_id == subject_id)
    if period:
        query = query.filter(Grade.period == period)

    grades = query.order_by(Grade.date.desc()).all()
    result = []
    for g in grades:
        student = db.query(User).filter(User.id == g.student_id).first()
        subject = db.query(Subject).filter(Subject.id == g.subject_id).first()
        result.append({
            "id": g.id,
            "student_id": g.student_id,
            "student_name": student.full_name if student else "",
            "subject_id": g.subject_id,
            "subject_name": subject.name if subject else "",
            "value": g.value,
            "grade_type": g.grade_type,
            "comment": g.comment,
            "period": g.period,
            "date": g.date.isoformat() if g.date else None
        })
    return result


@router.post("")
async def create_grade(
    grade: GradeCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.TEACHER, Role.ADMIN]:
        raise HTTPException(status_code=403)

    new_grade = Grade(
        student_id=grade.student_id,
        subject_id=grade.subject_id,
        teacher_id=user.id,
        value=grade.value,
        grade_type=grade.grade_type,
        comment=grade.comment,
        period=grade.period
    )
    db.add(new_grade)

    # Notify student
    from app.models import Notification
    student = db.query(User).filter(User.id == grade.student_id).first()
    subject = db.query(Subject).filter(Subject.id == grade.subject_id).first()
    if student and subject:
        notif = Notification(
            user_id=student.id,
            title="Новая оценка",
            body=f"По предмету «{subject.name}» выставлена оценка {grade.value}",
            type="grade"
        )
        db.add(notif)
        # Notify parents
        from app.models import StudentParent
        parents = db.query(StudentParent).filter(StudentParent.student_id == student.id).all()
        for sp in parents:
            p_notif = Notification(
                user_id=sp.parent_id,
                title=f"Оценка {student.full_name}",
                body=f"По предмету «{subject.name}» выставлена оценка {grade.value}",
                type="grade"
            )
            db.add(p_notif)

    db.commit()
    db.refresh(new_grade)
    return {"id": new_grade.id, "message": "Grade created"}


@router.put("/{grade_id}")
async def update_grade(
    grade_id: int,
    grade: GradeUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.TEACHER, Role.ADMIN]:
        raise HTTPException(status_code=403)

    db_grade = db.query(Grade).filter(Grade.id == grade_id).first()
    if not db_grade:
        raise HTTPException(status_code=404)

    if grade.value is not None:
        db_grade.value = grade.value
    if grade.grade_type is not None:
        db_grade.grade_type = grade.grade_type
    if grade.comment is not None:
        db_grade.comment = grade.comment

    db.commit()
    return {"message": "Updated"}


@router.delete("/{grade_id}")
async def delete_grade(
    grade_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.TEACHER, Role.ADMIN]:
        raise HTTPException(status_code=403)

    db_grade = db.query(Grade).filter(Grade.id == grade_id).first()
    if not db_grade:
        raise HTTPException(status_code=404)
    db.delete(db_grade)
    db.commit()
    return {"message": "Deleted"}


@router.get("/students/class/{class_id}")
async def get_students_by_class(
    class_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)
    students = (
        db.query(User)
        .join(ClassStudent, ClassStudent.student_id == User.id)
        .filter(ClassStudent.class_id == class_id)
        .all()
    )
    return [{"id": s.id, "full_name": s.full_name} for s in students]
