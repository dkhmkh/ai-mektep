"""Run once to seed demo data: python seed_data.py"""
from app.database import engine, SessionLocal
from app.models import Base, User, School, Class, Subject, TeacherSubjectClass, ClassStudent, StudentParent, Schedule, Grade, Attendance, AttendanceStatus, Notification
from app.auth import get_password_hash
from datetime import datetime, timedelta
import random

Base.metadata.create_all(bind=engine)
db = SessionLocal()


def seed():
    if db.query(User).first():
        print("Already seeded.")
        return

    # School
    school = School(name="Школа №1 «AI Mektep»", city="Астана", region="Астана", address="ул. Сейфуллина, 1")
    db.add(school)
    db.flush()

    # Users
    admin = User(username="admin", email="admin@mektep.kz", full_name="Администратор Школы",
                 hashed_password=get_password_hash("admin123"), role="admin", school_id=school.id)

    teachers = [
        User(username="teacher1", email="abenova@mektep.kz", full_name="Абенова Гүлнар Сейтқалиқызы",
             hashed_password=get_password_hash("teacher123"), role="teacher", school_id=school.id),
        User(username="teacher2", email="seitkali@mektep.kz", full_name="Сейткали Асхат Маратович",
             hashed_password=get_password_hash("teacher123"), role="teacher", school_id=school.id),
        User(username="teacher3", email="nurova@mektep.kz", full_name="Нурова Айгуль Бекова",
             hashed_password=get_password_hash("teacher123"), role="teacher", school_id=school.id),
    ]

    students = [
        User(username="student1", email="s1@mektep.kz", full_name="Ахметов Алибек Серікұлы",
             hashed_password=get_password_hash("student123"), role="student", school_id=school.id),
        User(username="student2", email="s2@mektep.kz", full_name="Бекова Аяна Нурланқызы",
             hashed_password=get_password_hash("student123"), role="student", school_id=school.id),
        User(username="student3", email="s3@mektep.kz", full_name="Сатыбалдин Дамир Ержанович",
             hashed_password=get_password_hash("student123"), role="student", school_id=school.id),
        User(username="student4", email="s4@mektep.kz", full_name="Жаксыбекова Камила Азаматқызы",
             hashed_password=get_password_hash("student123"), role="student", school_id=school.id),
        User(username="student5", email="s5@mektep.kz", full_name="Омаров Тимур Сериков",
             hashed_password=get_password_hash("student123"), role="student", school_id=school.id),
    ]

    parents = [
        User(username="parent1", email="p1@mektep.kz", full_name="Ахметова Зауреш Берікқызы",
             hashed_password=get_password_hash("parent123"), role="parent", school_id=school.id),
        User(username="parent2", email="p2@mektep.kz", full_name="Беков Нурлан Сейткалиевич",
             hashed_password=get_password_hash("parent123"), role="parent", school_id=school.id),
    ]

    db.add(admin)
    for u in teachers + students + parents:
        db.add(u)
    db.flush()

    # Classes
    class_8a = Class(name="8А", grade_number=8, school_id=school.id, class_teacher_id=teachers[0].id)
    class_9b = Class(name="9Б", grade_number=9, school_id=school.id, class_teacher_id=teachers[1].id)
    db.add_all([class_8a, class_9b])
    db.flush()

    # Subjects
    subjects_data = [
        ("Математика", "Математика", "Mathematics"),
        ("Физика", "Физика", "Physics"),
        ("Химия", "Химия", "Chemistry"),
        ("История Казахстана", "Қазақстан тарихы", "History of Kazakhstan"),
        ("Казахский язык", "Қазақ тілі", "Kazakh Language"),
        ("Русский язык", "Орыс тілі", "Russian Language"),
        ("Биология", "Биология", "Biology"),
        ("Информатика", "Информатика", "Computer Science"),
    ]
    subjects = []
    for name, kk, en in subjects_data:
        s = Subject(name=name, name_kk=kk, name_en=en, school_id=school.id)
        db.add(s)
        subjects.append(s)
    db.flush()

    # Teacher-Subject-Class assignments
    assignments = [
        (teachers[0], subjects[0], class_8a),  # Math 8A
        (teachers[0], subjects[0], class_9b),  # Math 9B
        (teachers[1], subjects[1], class_8a),  # Physics 8A
        (teachers[1], subjects[2], class_8a),  # Chemistry 8A
        (teachers[2], subjects[3], class_8a),  # History 8A
        (teachers[2], subjects[4], class_8a),  # Kazakh 8A
        (teachers[0], subjects[7], class_8a),  # CS 8A
    ]
    for teacher, subject, cls in assignments:
        tsc = TeacherSubjectClass(teacher_id=teacher.id, subject_id=subject.id, class_id=cls.id)
        db.add(tsc)

    # Students in class 8A
    for student in students:
        cs = ClassStudent(class_id=class_8a.id, student_id=student.id)
        db.add(cs)

    # Parent-Student links
    db.add(StudentParent(student_id=students[0].id, parent_id=parents[0].id))
    db.add(StudentParent(student_id=students[1].id, parent_id=parents[1].id))
    db.flush()

    # Schedule 8A (lesson times: 08:00, 09:00, 10:00, ...)
    times = [("08:00","08:45"),("08:55","09:40"),("09:50","10:35"),("10:55","11:40"),("11:50","12:35"),("12:45","13:30")]
    sched_items = [
        # Monday
        (1, 1, subjects[0], teachers[0], "201"),
        (1, 2, subjects[1], teachers[1], "305"),
        (1, 3, subjects[4], teachers[2], "102"),
        (1, 4, subjects[3], teachers[2], "103"),
        (1, 5, subjects[7], teachers[0], "401"),
        # Tuesday
        (2, 1, subjects[2], teachers[1], "305"),
        (2, 2, subjects[0], teachers[0], "201"),
        (2, 3, subjects[5], teachers[2], "102"),
        (2, 4, subjects[6], teachers[2], "104"),
        (2, 5, subjects[1], teachers[1], "305"),
        # Wednesday
        (3, 1, subjects[0], teachers[0], "201"),
        (3, 2, subjects[3], teachers[2], "103"),
        (3, 3, subjects[7], teachers[0], "401"),
        (3, 4, subjects[4], teachers[2], "102"),
        # Thursday
        (4, 1, subjects[1], teachers[1], "305"),
        (4, 2, subjects[0], teachers[0], "201"),
        (4, 3, subjects[2], teachers[1], "305"),
        (4, 4, subjects[5], teachers[2], "102"),
        (4, 5, subjects[6], teachers[2], "104"),
        # Friday
        (5, 1, subjects[0], teachers[0], "201"),
        (5, 2, subjects[4], teachers[2], "102"),
        (5, 3, subjects[3], teachers[2], "103"),
        (5, 4, subjects[1], teachers[1], "305"),
    ]
    for day, lesson, subj, teacher, room in sched_items:
        t = times[lesson - 1]
        s = Schedule(class_id=class_8a.id, subject_id=subj.id, teacher_id=teacher.id,
                     day_of_week=day, lesson_number=lesson, room=room,
                     start_time=t[0], end_time=t[1])
        db.add(s)
    db.flush()

    # Grades (last 30 days)
    grade_types = ["current", "current", "current", "test", "control"]
    periods = ["Q1", "Q2"]
    for student in students:
        for subj in subjects[:6]:
            for _ in range(random.randint(4, 8)):
                days_ago = random.randint(0, 60)
                g = Grade(
                    student_id=student.id,
                    subject_id=subj.id,
                    teacher_id=teachers[0].id,
                    value=float(random.choices([2, 3, 4, 5], weights=[5, 20, 45, 30])[0]),
                    grade_type=random.choice(grade_types),
                    period=random.choice(periods),
                    date=datetime.now() - timedelta(days=days_ago)
                )
                db.add(g)

    # Attendance (last 2 weeks)
    for student in students:
        for days_ago in range(14):
            day = datetime.now() - timedelta(days=days_ago)
            if day.weekday() < 5:
                status = random.choices(
                    [AttendanceStatus.PRESENT, AttendanceStatus.ABSENT_SICK, AttendanceStatus.ABSENT_UNEXCUSED],
                    weights=[85, 10, 5]
                )[0]
                att = Attendance(
                    student_id=student.id,
                    class_date=day,
                    lesson_number=1,
                    status=status,
                    recorded_by=teachers[0].id
                )
                db.add(att)

    # Notifications for parents
    db.add(Notification(user_id=parents[0].id, title="Новая оценка", body="Ахметов Алибек: по Математике выставлена оценка 5", type="grade"))
    db.add(Notification(user_id=parents[0].id, title="Уведомление", body="Завтра в 10А классе пройдёт контрольная работа по Физике", type="info"))
    db.add(Notification(user_id=students[0].id, title="Новая оценка", body="По Математике выставлена оценка 5", type="grade"))
    db.add(Notification(user_id=students[1].id, title="Новая оценка", body="По Физике выставлена оценка 4", type="grade"))

    db.commit()
    print("✅ Seed data created successfully!")
    print("\nДемо-аккаунты:")
    print("  admin     / admin123    (Администратор)")
    print("  teacher1  / teacher123  (Учитель)")
    print("  student1  / student123  (Ученик)")
    print("  parent1   / parent123   (Родитель)")


if __name__ == "__main__":
    seed()
    db.close()
