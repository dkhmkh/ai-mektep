from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime, date
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from app.models import Attendance, User, ClassStudent, AttendanceStatus, Role, Notification

router = APIRouter(prefix="/api/attendance", tags=["attendance"])


class AttendanceRecord(BaseModel):
    student_id: int
    subject_id: Optional[int] = None
    class_date: str
    lesson_number: int = 1
    status: str = "present"
    note: Optional[str] = None


class BulkAttendance(BaseModel):
    records: List[AttendanceRecord]


@router.get("")
async def get_attendance(
    request: Request,
    class_id: Optional[int] = None,
    student_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    query = db.query(Attendance)

    if user.role == Role.STUDENT:
        query = query.filter(Attendance.student_id == user.id)
    elif user.role == Role.PARENT:
        from app.models import StudentParent
        child_ids = [sp.student_id for sp in
                     db.query(StudentParent).filter(StudentParent.parent_id == user.id).all()]
        query = query.filter(Attendance.student_id.in_(child_ids))
    else:
        if class_id:
            student_ids = [cs.student_id for cs in
                           db.query(ClassStudent).filter(ClassStudent.class_id == class_id).all()]
            query = query.filter(Attendance.student_id.in_(student_ids))
        if student_id:
            query = query.filter(Attendance.student_id == student_id)

    if date_from:
        query = query.filter(Attendance.class_date >= datetime.fromisoformat(date_from))
    if date_to:
        query = query.filter(Attendance.class_date <= datetime.fromisoformat(date_to))

    records = query.order_by(Attendance.class_date.desc()).all()
    result = []
    for a in records:
        student = db.query(User).filter(User.id == a.student_id).first()
        result.append({
            "id": a.id,
            "student_id": a.student_id,
            "student_name": student.full_name if student else "",
            "class_date": a.class_date.isoformat() if a.class_date else None,
            "lesson_number": a.lesson_number,
            "status": a.status.value if a.status else "present",
            "note": a.note
        })
    return result


@router.post("/bulk")
async def bulk_attendance(
    data: BulkAttendance,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.TEACHER, Role.ADMIN]:
        raise HTTPException(status_code=403)

    created = 0
    for rec in data.records:
        status_val = AttendanceStatus(rec.status) if rec.status in [e.value for e in AttendanceStatus] else AttendanceStatus.PRESENT
        att = Attendance(
            student_id=rec.student_id,
            subject_id=rec.subject_id,
            class_date=datetime.fromisoformat(rec.class_date),
            lesson_number=rec.lesson_number,
            status=status_val,
            note=rec.note,
            recorded_by=user.id
        )
        db.add(att)

        # Notify parent if absent
        if status_val != AttendanceStatus.PRESENT:
            from app.models import StudentParent
            student = db.query(User).filter(User.id == rec.student_id).first()
            parents = db.query(StudentParent).filter(StudentParent.student_id == rec.student_id).all()
            for sp in parents:
                notif = Notification(
                    user_id=sp.parent_id,
                    title="Отсутствие ученика",
                    body=f"{student.full_name if student else 'Ученик'} отсутствует на занятии ({rec.class_date[:10]})",
                    type="attendance"
                )
                db.add(notif)
        created += 1

    db.commit()
    return {"message": f"Saved {created} records"}


@router.post("")
async def create_attendance(
    rec: AttendanceRecord,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.TEACHER, Role.ADMIN]:
        raise HTTPException(status_code=403)

    status_val = AttendanceStatus(rec.status) if rec.status in [e.value for e in AttendanceStatus] else AttendanceStatus.PRESENT
    att = Attendance(
        student_id=rec.student_id,
        subject_id=rec.subject_id,
        class_date=datetime.fromisoformat(rec.class_date),
        lesson_number=rec.lesson_number,
        status=status_val,
        note=rec.note,
        recorded_by=user.id
    )
    db.add(att)
    db.commit()
    return {"message": "Saved"}


@router.get("/stats")
async def attendance_stats(
    request: Request,
    class_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    query = db.query(Attendance)
    if class_id:
        student_ids = [cs.student_id for cs in
                       db.query(ClassStudent).filter(ClassStudent.class_id == class_id).all()]
        query = query.filter(Attendance.student_id.in_(student_ids))
    elif user.role == Role.STUDENT:
        query = query.filter(Attendance.student_id == user.id)

    total = query.count()
    present = query.filter(Attendance.status == AttendanceStatus.PRESENT).count()
    absent = total - present

    return {
        "total": total,
        "present": present,
        "absent": absent,
        "attendance_rate": round(present / total * 100, 1) if total > 0 else 0
    }
