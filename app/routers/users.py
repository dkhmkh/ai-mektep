from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user, get_password_hash
from app.models import User, Role, Class, School, ClassStudent

router = APIRouter(prefix="/api/users", tags=["users"])


class UserCreate(BaseModel):
    username: str
    email: str
    full_name: str
    password: str
    role: str
    school_id: Optional[int] = None
    class_id: Optional[int] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    is_active: Optional[bool] = None


@router.get("")
async def list_users(
    request: Request,
    role: Optional[str] = None,
    school_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role != Role.ADMIN:
        raise HTTPException(status_code=403)

    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if school_id:
        query = query.filter(User.school_id == school_id)
    elif user.school_id:
        query = query.filter(User.school_id == user.school_id)

    users = query.order_by(User.full_name).all()
    return [{
        "id": u.id,
        "username": u.username,
        "full_name": u.full_name,
        "email": u.email,
        "role": u.role.value,
        "is_active": u.is_active,
        "school_id": u.school_id,
        "created_at": u.created_at.isoformat() if u.created_at else None
    } for u in users]


@router.post("")
async def create_user(
    data: UserCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role != Role.ADMIN:
        raise HTTPException(status_code=403)

    existing = db.query(User).filter(
        (User.username == data.username) | (User.email == data.email)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username or email already exists")

    new_user = User(
        username=data.username,
        email=data.email,
        full_name=data.full_name,
        hashed_password=get_password_hash(data.password),
        role=Role(data.role),
        school_id=data.school_id or user.school_id
    )
    db.add(new_user)
    db.flush()

    if data.class_id and data.role == "student":
        cs = ClassStudent(class_id=data.class_id, student_id=new_user.id)
        db.add(cs)

    db.commit()
    return {"id": new_user.id, "message": "User created"}


@router.put("/{user_id}")
async def update_user(
    user_id: int,
    data: UserUpdate,
    request: Request,
    db: Session = Depends(get_db)
):
    current = await get_current_user(request, db)
    if not current or current.role != Role.ADMIN:
        raise HTTPException(status_code=403)

    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404)

    if data.full_name is not None:
        u.full_name = data.full_name
    if data.email is not None:
        u.email = data.email
    if data.is_active is not None:
        u.is_active = data.is_active

    db.commit()
    return {"message": "Updated"}


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    current = await get_current_user(request, db)
    if not current or current.role != Role.ADMIN:
        raise HTTPException(status_code=403)
    u = db.query(User).filter(User.id == user_id).first()
    if not u:
        raise HTTPException(status_code=404)
    u.is_active = False
    db.commit()
    return {"message": "Deactivated"}


@router.get("/classes")
async def list_classes(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    school_id = user.school_id
    classes = db.query(Class).filter(Class.school_id == school_id).order_by(Class.grade_number, Class.name).all()
    return [{"id": c.id, "name": c.name, "grade_number": c.grade_number} for c in classes]


@router.get("/subjects")
async def list_subjects(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    from app.models import Subject, TeacherSubjectClass
    if user.role == Role.TEACHER:
        tsc_list = db.query(TeacherSubjectClass).filter(TeacherSubjectClass.teacher_id == user.id).all()
        subject_ids = list({t.subject_id for t in tsc_list})
        subjects = db.query(Subject).filter(Subject.id.in_(subject_ids)).all()
    else:
        from app.models import Subject
        subjects = db.query(Subject).filter(Subject.school_id == user.school_id).all()
    return [{"id": s.id, "name": s.name} for s in subjects]
