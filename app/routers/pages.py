from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from app.database import get_db
from app.auth import get_current_user
from app.models import Role, Class, Subject, User, ClassStudent

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def get_user_context(user):
    return {
        "current_user": {
            "id": user.id,
            "full_name": user.full_name,
            "username": user.username,
            "email": user.email,
            "role": user.role.value,
            "school_id": user.school_id
        }
    }


@router.get("/", response_class=HTMLResponse)
async def root(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if user:
        return RedirectResponse(url=f"/{user.role.value}", status_code=302)
    return RedirectResponse(url="/login", status_code=302)


# ─── TEACHER PAGES ───────────────────────────────────────────
@router.get("/teacher", response_class=HTMLResponse)
async def teacher_dashboard(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user:
        return RedirectResponse(url="/login")
    if user.role != Role.TEACHER:
        return RedirectResponse(url=f"/{user.role.value}")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("teacher/dashboard.html", ctx)


@router.get("/teacher/journal", response_class=HTMLResponse)
async def teacher_journal(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.TEACHER:
        return RedirectResponse(url="/login")
    from app.models import TeacherSubjectClass
    tsc = db.query(TeacherSubjectClass).filter(TeacherSubjectClass.teacher_id == user.id).all()
    classes = list({t.class_id for t in tsc})
    class_list = db.query(Class).filter(Class.id.in_(classes)).all()
    subject_ids = list({t.subject_id for t in tsc})
    subject_list = db.query(Subject).filter(Subject.id.in_(subject_ids)).all()
    ctx = get_user_context(user)
    ctx.update({
        "request": request,
        "classes": [{"id": c.id, "name": c.name} for c in class_list],
        "subjects": [{"id": s.id, "name": s.name} for s in subject_list]
    })
    return templates.TemplateResponse("teacher/journal.html", ctx)


@router.get("/teacher/attendance", response_class=HTMLResponse)
async def teacher_attendance(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.TEACHER:
        return RedirectResponse(url="/login")
    from app.models import TeacherSubjectClass
    tsc = db.query(TeacherSubjectClass).filter(TeacherSubjectClass.teacher_id == user.id).all()
    classes = list({t.class_id for t in tsc})
    class_list = db.query(Class).filter(Class.id.in_(classes)).all()
    ctx = get_user_context(user)
    ctx.update({"request": request, "classes": [{"id": c.id, "name": c.name} for c in class_list]})
    return templates.TemplateResponse("teacher/attendance.html", ctx)


@router.get("/teacher/schedule", response_class=HTMLResponse)
async def teacher_schedule(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.TEACHER:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("teacher/schedule.html", ctx)


@router.get("/teacher/ai", response_class=HTMLResponse)
async def teacher_ai(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.TEACHER:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("teacher/ai_assistant.html", ctx)


# ─── STUDENT PAGES ────────────────────────────────────────────
@router.get("/student", response_class=HTMLResponse)
async def student_dashboard(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.STUDENT:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("student/dashboard.html", ctx)


@router.get("/student/grades", response_class=HTMLResponse)
async def student_grades(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.STUDENT:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("student/grades.html", ctx)


@router.get("/student/schedule", response_class=HTMLResponse)
async def student_schedule(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.STUDENT:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("student/schedule.html", ctx)


@router.get("/student/ai", response_class=HTMLResponse)
async def student_ai(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.STUDENT:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("student/ai_chat.html", ctx)


# ─── PARENT PAGES ─────────────────────────────────────────────
@router.get("/parent", response_class=HTMLResponse)
async def parent_dashboard(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.PARENT:
        return RedirectResponse(url="/login")
    from app.models import StudentParent
    children_links = db.query(StudentParent).filter(StudentParent.parent_id == user.id).all()
    children = [db.query(User).filter(User.id == sp.student_id).first() for sp in children_links]
    ctx = get_user_context(user)
    ctx.update({
        "request": request,
        "children": [{"id": c.id, "full_name": c.full_name} for c in children if c]
    })
    return templates.TemplateResponse("parent/dashboard.html", ctx)


@router.get("/parent/notifications", response_class=HTMLResponse)
async def parent_notifications(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.PARENT:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("parent/notifications.html", ctx)


# ─── ADMIN PAGES ──────────────────────────────────────────────
@router.get("/admin", response_class=HTMLResponse)
async def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.ADMIN:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("admin/dashboard.html", ctx)


@router.get("/admin/users", response_class=HTMLResponse)
async def admin_users(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.ADMIN:
        return RedirectResponse(url="/login")
    ctx = get_user_context(user)
    ctx["request"] = request
    return templates.TemplateResponse("admin/users.html", ctx)


@router.get("/admin/classes", response_class=HTMLResponse)
async def admin_classes(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user or user.role != Role.ADMIN:
        return RedirectResponse(url="/login")
    classes = db.query(Class).filter(Class.school_id == user.school_id).all()
    ctx = get_user_context(user)
    ctx.update({
        "request": request,
        "classes": [{"id": c.id, "name": c.name, "grade_number": c.grade_number} for c in classes]
    })
    return templates.TemplateResponse("admin/classes.html", ctx)
