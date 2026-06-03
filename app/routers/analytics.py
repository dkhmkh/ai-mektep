from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.auth import get_current_user
from app.models import (User, Grade, Attendance, AttendanceStatus,
                         Class, ClassStudent, Role, Subject)

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/school")
async def school_analytics(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.ADMIN]:
        raise HTTPException(status_code=403)

    school_id = user.school_id
    total_students = db.query(User).filter(User.role == Role.STUDENT, User.school_id == school_id).count()
    total_teachers = db.query(User).filter(User.role == Role.TEACHER, User.school_id == school_id).count()
    total_classes = db.query(Class).filter(Class.school_id == school_id).count()

    # Average grade
    students = db.query(User).filter(User.role == Role.STUDENT, User.school_id == school_id).all()
    student_ids = [s.id for s in students]

    avg = db.query(func.avg(Grade.value)).filter(Grade.student_id.in_(student_ids)).scalar()
    avg_grade = round(float(avg), 2) if avg else 0

    # Attendance rate
    total_att = db.query(Attendance).filter(Attendance.student_id.in_(student_ids)).count()
    present_att = db.query(Attendance).filter(
        Attendance.student_id.in_(student_ids),
        Attendance.status == AttendanceStatus.PRESENT
    ).count()
    attendance_rate = round(present_att / total_att * 100, 1) if total_att > 0 else 0

    # Grades by subject
    subjects = db.query(Subject).filter(Subject.school_id == school_id).all()
    grades_by_subject = []
    for s in subjects:
        avg_s = db.query(func.avg(Grade.value)).filter(
            Grade.subject_id == s.id,
            Grade.student_id.in_(student_ids)
        ).scalar()
        if avg_s:
            grades_by_subject.append({"subject": s.name, "avg": round(float(avg_s), 2)})

    return {
        "total_students": total_students,
        "total_teachers": total_teachers,
        "total_classes": total_classes,
        "avg_grade": avg_grade,
        "attendance_rate": attendance_rate,
        "grades_by_subject": grades_by_subject
    }


@router.get("/student/{student_id}")
async def student_analytics(student_id: int, request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    target_id = student_id
    if user.role == Role.STUDENT:
        target_id = user.id
    elif user.role == Role.PARENT:
        from app.models import StudentParent
        sp = db.query(StudentParent).filter(
            StudentParent.parent_id == user.id,
            StudentParent.student_id == student_id
        ).first()
        if not sp:
            raise HTTPException(status_code=403)

    # Grades per subject
    grades = db.query(Grade).filter(Grade.student_id == target_id).all()
    subject_map = {}
    for g in grades:
        subj = db.query(Subject).filter(Subject.id == g.subject_id).first()
        key = subj.name if subj else f"Subject {g.subject_id}"
        if key not in subject_map:
            subject_map[key] = []
        subject_map[key].append(g.value)

    subject_avgs = [
        {"subject": k, "avg": round(sum(v) / len(v), 2), "count": len(v)}
        for k, v in subject_map.items()
    ]

    # Attendance
    total = db.query(Attendance).filter(Attendance.student_id == target_id).count()
    present = db.query(Attendance).filter(
        Attendance.student_id == target_id,
        Attendance.status == AttendanceStatus.PRESENT
    ).count()

    return {
        "grades_by_subject": subject_avgs,
        "total_grades": len(grades),
        "overall_avg": round(sum(g.value for g in grades) / len(grades), 2) if grades else 0,
        "attendance": {
            "total": total,
            "present": present,
            "absent": total - present,
            "rate": round(present / total * 100, 1) if total > 0 else 0
        }
    }
