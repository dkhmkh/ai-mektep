from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel
from app.database import get_db
from app.auth import get_current_user
from app.models import AIConversation, Role
from app.config import settings

router = APIRouter(prefix="/api/ai", tags=["ai"])


class TeacherAIRequest(BaseModel):
    task_type: str  # lesson_plan, assignment, announcement, report_template
    subject: Optional[str] = None
    class_name: Optional[str] = None
    topic: Optional[str] = None
    duration: Optional[int] = 45
    extra: Optional[str] = None


class StudentChatRequest(BaseModel):
    message: str
    conversation_id: Optional[int] = None
    subject: Optional[str] = None


def get_ai_client():
    try:
        import anthropic
        if settings.ANTHROPIC_API_KEY:
            return anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    except Exception:
        pass
    return None


TASK_PROMPTS = {
    "lesson_plan": """Ты опытный методист. Составь подробный поурочный план по следующим параметрам:
Предмет: {subject}
Класс: {class_name}
Тема: {topic}
Продолжительность: {duration} минут

Структура плана:
1. Цели и задачи урока
2. Оборудование и материалы
3. Ход урока (с временными рамками)
4. Домашнее задание
5. Критерии оценивания

Отвечай на русском языке.""",

    "assignment": """Составь набор заданий и упражнений для урока:
Предмет: {subject}
Класс: {class_name}
Тема: {topic}

Включи: задания разных уровней сложности (базовый, средний, продвинутый).
Отвечай на русском языке.""",

    "announcement": """Напиши информационное письмо для родителей на тему:
{topic}
Класс: {class_name}
{extra}

Тон письма: официальный, дружелюбный. Отвечай на русском языке.""",

    "slides": """Составь план презентации для урока:
Предмет: {subject}
Класс: {class_name}
Тема: {topic}

Для каждого слайда укажи: заголовок, основные тезисы, визуальный контент.
Отвечай на русском языке.""",
}

STUDENT_SYSTEM = """Ты — AI-помощник учащегося казахстанской школы «AI Mektep».
Помогаешь разобраться в учебном материале, объясняешь темы доступным языком.
НЕ даёшь готовых ответов на домашние задания — только объясняешь как решать.
Программа соответствует казахстанскому стандарту образования.
Отвечай на том языке, на котором задан вопрос (казахский, русский или английский)."""


@router.post("/teacher/generate")
async def teacher_generate(
    req: TeacherAIRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.TEACHER, Role.ADMIN]:
        raise HTTPException(status_code=403)

    prompt_template = TASK_PROMPTS.get(req.task_type)
    if not prompt_template:
        raise HTTPException(status_code=400, detail="Unknown task type")

    prompt = prompt_template.format(
        subject=req.subject or "",
        class_name=req.class_name or "",
        topic=req.topic or "",
        duration=req.duration or 45,
        extra=req.extra or ""
    )

    client = get_ai_client()
    if client:
        try:
            response = client.messages.create(
                model="claude-opus-4-8",
                max_tokens=2048,
                messages=[{"role": "user", "content": prompt}]
            )
            result_text = response.content[0].text
        except Exception as e:
            result_text = _mock_teacher_response(req.task_type, req.subject, req.topic, req.class_name)
    else:
        result_text = _mock_teacher_response(req.task_type, req.subject, req.topic, req.class_name)

    # Save to history
    conv = AIConversation(
        user_id=user.id,
        role_type="teacher",
        title=f"{req.task_type}: {req.topic or req.subject}",
        messages=[
            {"role": "user", "content": prompt},
            {"role": "assistant", "content": result_text}
        ]
    )
    db.add(conv)
    db.commit()

    return {"result": result_text, "conversation_id": conv.id}


@router.post("/student/chat")
async def student_chat(
    req: StudentChatRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    user = await get_current_user(request, db)
    if not user or user.role not in [Role.STUDENT, Role.PARENT]:
        raise HTTPException(status_code=403)

    messages = []
    conv = None
    if req.conversation_id:
        conv = db.query(AIConversation).filter(
            AIConversation.id == req.conversation_id,
            AIConversation.user_id == user.id
        ).first()
        if conv:
            messages = list(conv.messages or [])

    messages.append({"role": "user", "content": req.message})

    client = get_ai_client()
    if client:
        try:
            response = client.messages.create(
                model="claude-opus-4-8",
                max_tokens=1024,
                system=STUDENT_SYSTEM,
                messages=messages
            )
            reply = response.content[0].text
        except Exception as e:
            reply = _mock_student_response(req.message)
    else:
        reply = _mock_student_response(req.message)

    messages.append({"role": "assistant", "content": reply})

    if conv:
        conv.messages = messages
        db.commit()
    else:
        conv = AIConversation(
            user_id=user.id,
            role_type="student",
            title=req.message[:50],
            messages=messages
        )
        db.add(conv)
        db.commit()

    return {"reply": reply, "conversation_id": conv.id}


@router.get("/conversations")
async def get_conversations(request: Request, db: Session = Depends(get_db)):
    user = await get_current_user(request, db)
    if not user:
        raise HTTPException(status_code=401)

    convs = db.query(AIConversation).filter(
        AIConversation.user_id == user.id
    ).order_by(AIConversation.created_at.desc()).limit(30).all()

    return [{"id": c.id, "title": c.title, "role_type": c.role_type,
             "created_at": c.created_at.isoformat() if c.created_at else None,
             "message_count": len(c.messages or [])} for c in convs]


def _mock_teacher_response(task_type: str, subject: str, topic: str, class_name: str) -> str:
    subject = subject or "предмет"
    topic = topic or "тема урока"
    class_name = class_name or "класс"

    if task_type == "lesson_plan":
        return f"""# Поурочный план

**Предмет:** {subject}
**Класс:** {class_name}
**Тема:** {topic}
**Продолжительность:** 45 минут

## 1. Цели урока
- Образовательная: познакомить учащихся с понятием {topic}
- Развивающая: развить навыки анализа и логического мышления
- Воспитательная: воспитать интерес к предмету

## 2. Оборудование
- Учебник, тетрадь
- Мультимедийный проектор
- Дидактические материалы

## 3. Ход урока

**Организационный момент (2 мин):** Приветствие, проверка присутствующих.

**Проверка домашнего задания (8 мин):** Фронтальный опрос по предыдущей теме.

**Изучение нового материала (20 мин):**
- Введение темы {topic}
- Объяснение ключевых понятий
- Разбор примеров и задач

**Закрепление (12 мин):**
- Самостоятельная работа учащихся
- Проверка и обсуждение результатов

**Подведение итогов (3 мин):**
- Рефлексия
- Выставление оценок

## 4. Домашнее задание
§ по теме «{topic}», упражнения из учебника.

## 5. Критерии оценивания
- «5» — полное понимание темы, нет ошибок
- «4» — незначительные погрешности
- «3» — базовые знания, есть ошибки
"""
    elif task_type == "assignment":
        return f"""# Задания по теме «{topic}»
**Предмет:** {subject} | **Класс:** {class_name}

## Уровень 1 — Базовый
1. Дайте определение понятию «{topic}»
2. Приведите 2–3 примера из повседневной жизни
3. Выполните упражнение №1 из учебника

## Уровень 2 — Средний
4. Решите задачи №2–5 по теме «{topic}»
5. Составьте схему/таблицу основных понятий
6. Объясните связь данной темы с предыдущей

## Уровень 3 — Продвинутый
7. Проведите мини-исследование по теме «{topic}»
8. Подготовьте презентацию (5–7 слайдов)
9. Придумайте собственные задачи по теме
"""
    else:
        return f"""**Тема:** {topic}

Уважаемые родители!

Настоящим сообщаем вам о {topic}. Ваш ребёнок ({class_name}) является частью этого процесса.

Просим вас уделить внимание данному вопросу и при необходимости связаться с классным руководителем.

С уважением,
Администрация школы AI Mektep
"""


def _mock_student_response(message: str) -> str:
    return f"""Хороший вопрос! Давайте разберём это вместе.

Чтобы понять **«{message[:40]}...»**, нужно рассмотреть несколько ключевых аспектов:

1. **Основная концепция** — сначала вспомним базовые понятия по этой теме из учебника.
2. **Метод решения** — существует несколько подходов. Попробуем начать с самого простого.
3. **Практика** — лучший способ закрепить знание — решить несколько похожих задач самостоятельно.

Попробуй сначала сам применить метод, а потом я проверю твоё рассуждение. Какой шаг вызывает затруднение? 😊

_(Подсказка: ответ прямо не даётся — это поможет тебе лучше запомнить материал)_
"""
