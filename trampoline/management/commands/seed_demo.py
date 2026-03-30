"""Демо-данные: пользователи, компании, возможности, контакты, пересылка вакансий, рекомендации."""

import os
from contextlib import contextmanager
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models.signals import post_save

from applications.models import Application, Notification
from companies.models import Company, CompanyRating
from messaging.services import (
    get_or_create_contact_thread,
    get_or_create_employer_direct_thread,
    get_or_create_employer_thread,
    send_message,
)
from networking.models import Contact, OpportunityShare, StudentReferral
from opportunities.models import Opportunity, Tag

User = get_user_model()

DEMO_PREFIX = "[Демо]"


@contextmanager
def _without_opportunity_post_save():
    import opportunities.signals as opp_signals
    from opportunities.models import Opportunity

    post_save.disconnect(opp_signals.create_tags_from_opportunity, sender=Opportunity)
    try:
        yield
    finally:
        post_save.connect(opp_signals.create_tags_from_opportunity, sender=Opportunity)


def _ensure_contact(u1, u2):
    a, b = (u1, u2) if u1.pk < u2.pk else (u2, u1)
    Contact.objects.get_or_create(user1=a, user2=b)


class Command(BaseCommand):
    help = (
        "Создаёт демо-пользователей, несколько компаний в разных городах, возможности, "
        "контакты, пересылку вакансии студент→студент, рекомендацию кандидата работодателю с перепиской, "
        "оценки компаний у части из них."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            dest="password",
            default=None,
            help="Пароль для всех демо-аккаунтов (по умолчанию: DEMO_SEED_PASSWORD или Demo2024!Tr)",
        )

    def handle(self, *args, **options):
        tables = set(connection.introspection.table_names())
        if "users_user" not in tables:
            raise CommandError(
                "В базе нет таблиц Django (миграции не применены). "
                "Сначала выполните: python manage.py migrate"
            )

        raw_pw = options.get("password") or os.getenv("DEMO_SEED_PASSWORD") or "Demo2024!Tr"
        password = str(raw_pw)

        with transaction.atomic():
            student = self._upsert_user(
                username="demo_student",
                email="demo_student@example.com",
                role="student",
                password=password,
                full_name="Алексей Студентов",
                university="МГУ",
                city="Москва",
                skills="Python, Django, Git",
            )
            student2 = self._upsert_user(
                username="demo_student2",
                email="demo_student2@example.com",
                role="student",
                password=password,
                full_name="Мария Стажёркина",
                university="ВШЭ",
                city="Санкт-Петербург",
                skills="JavaScript, React, TypeScript",
            )
            student3 = self._upsert_user(
                username="demo_student3",
                email="demo_student3@example.com",
                role="student",
                password=password,
                full_name="Дмитрий Кандидатов",
                university="КФУ",
                city="Казань",
                skills="Go, Kubernetes, Linux, Docker",
            )
            student4 = self._upsert_user(
                username="demo_student4",
                email="demo_student4@example.com",
                role="student",
                password=password,
                full_name="Анна Программистова",
                university="СПбГУ",
                city="Санкт-Петербург",
                skills="Java, Spring Boot, PostgreSQL",
            )
            student5 = self._upsert_user(
                username="demo_student5",
                email="demo_student5@example.com",
                role="student",
                password=password,
                full_name="Игорь Разработчиков",
                university="МФТИ",
                city="Москва",
                skills="C++, Algorithms, Machine Learning",
            )
            student6 = self._upsert_user(
                username="demo_student6",
                email="demo_student6@example.com",
                role="student",
                password=password,
                full_name="Елена Тестировщикова",
                university="УрФУ",
                city="Екатеринбург",
                skills="QA, Selenium, Python",
            )
            student7 = self._upsert_user(
                username="demo_student7",
                email="demo_student7@example.com",
                role="student",
                password=password,
                full_name="Сергей Фронтендов",
                university="НГУ",
                city="Новосибирск",
                skills="Vue.js, Nuxt, CSS",
            )
            student8 = self._upsert_user(
                username="demo_student8",
                email="demo_student8@example.com",
                role="student",
                password=password,
                full_name="Ольга Аналитикова",
                university="РЭУ им. Плеханова",
                city="Москва",
                skills="SQL, Power BI, Excel",
            )
            student9 = self._upsert_user(
                username="demo_student9",
                email="demo_student9@example.com",
                role="student",
                password=password,
                full_name="Максим Мобильщиков",
                university="ИТМО",
                city="Санкт-Петербург",
                skills="Swift, iOS, UIKit",
            )
            student10 = self._upsert_user(
                username="demo_student10",
                email="demo_student10@example.com",
                role="student",
                password=password,
                full_name="Виктория Дизайнерова",
                university="ВШЭ",
                city="Москва",
                skills="Figma, UI/UX, HTML/CSS",
            )
            student_blocked = self._upsert_user(
                username="demo_student_blocked",
                email="demo_student_blocked@example.com",
                role="student",
                password=password,
                full_name="Пётр Заблокированов",
                university="МТУСИ",
                city="Москва",
                skills="Python",
            )
            student_blocked.is_active = False
            student_blocked.save(update_fields=["is_active"])

            employer = self._upsert_user(
                username="demo_employer",
                email="demo_employer@example.com",
                role="employer",
                password=password,
                full_name="Иван Работодателев",
            )
            employer_spb = self._upsert_user(
                username="demo_employer_spb",
                email="demo_employer_spb@example.com",
                role="employer",
                password=password,
                full_name="Ольга Северова",
            )
            employer_spb.is_active = False
            employer_spb.save(update_fields=["is_active"])

            employer_kzn = self._upsert_user(
                username="demo_employer_kzn",
                email="demo_employer_kzn@example.com",
                role="employer",
                password=password,
                full_name="Ильдар Казанцев",
            )
            employer_ekb = self._upsert_user(
                username="demo_employer_ekb",
                email="demo_employer_ekb@example.com",
                role="employer",
                password=password,
                full_name="Анна Уральцева",
            )
            employer_nsk = self._upsert_user(
                username="demo_employer_nsk",
                email="demo_employer_nsk@example.com",
                role="employer",
                password=password,
                full_name="Павел Сибиряков",
            )
            employer_nn = self._upsert_user(
                username="demo_employer_nn",
                email="demo_employer_nn@example.com",
                role="employer",
                password=password,
                full_name="Татьяна Волжская",
            )
            # Ведущий куратор (администратор платформы) — по ТЗ минимум один; назначает других кураторов
            self._upsert_user(
                username="administrator",
                email="administrator@example.com",
                role="curator",
                password=password,
                full_name="Администратор платформы",
                is_lead_curator=True,
                is_staff=True,
                is_superuser=True,
            )
            self._upsert_user(
                username="demo_curator",
                email="demo_curator@example.com",
                role="curator",
                password=password,
                full_name="Елена Кураторова",
                is_lead_curator=False,
                is_staff=False,
                is_superuser=False,
            )

            company_msk, _ = Company.objects.update_or_create(
                owner=employer,
                defaults={
                    "name": f"{DEMO_PREFIX} ТехноСтарт",
                    "description": "Продуктовая IT-компания, Москва.",
                    "website": "https://example.com/technostart",
                    "city": "Москва",
                    "verified": True,
                    "verification_requested": False,
                    "verification_rejected": False,
                    "corporate_email": "hr@technostart.example",
                },
            )
            company_spb, _ = Company.objects.update_or_create(
                owner=employer_spb,
                defaults={
                    "name": f"{DEMO_PREFIX} Северный Код",
                    "description": "Разработка веб-сервисов и мобильных клиентов, Санкт-Петербург.",
                    "website": "https://example.com/sever",
                    "city": "Санкт-Петербург",
                    "verified": True,
                    "verification_requested": False,
                    "verification_rejected": False,
                    "corporate_email": "jobs@sever.example",
                },
            )
            company_kzn, _ = Company.objects.update_or_create(
                owner=employer_kzn,
                defaults={
                    "name": f"{DEMO_PREFIX} Казань Digital",
                    "description": "Облачная инфраструктура и highload, Казань.",
                    "website": "https://example.com/kazandigital",
                    "city": "Казань",
                    "verified": True,
                    "verification_requested": False,
                    "verification_rejected": False,
                    "corporate_email": "team@kazandigital.example",
                },
            )
            company_ekb, _ = Company.objects.update_or_create(
                owner=employer_ekb,
                defaults={
                    "name": f"{DEMO_PREFIX} Уральский Софт",
                    "description": "Корпоративные системы и аналитика, Екатеринбург.",
                    "website": "https://example.com/uralsoft",
                    "city": "Екатеринбург",
                    "verified": True,
                    "verification_requested": False,
                    "verification_rejected": False,
                    "corporate_email": "hello@uralsoft.example",
                },
            )
            company_nsk, _ = Company.objects.update_or_create(
                owner=employer_nsk,
                defaults={
                    "name": f"{DEMO_PREFIX} Сибирские Технологии",
                    "description": "Разработка мобильных приложений и игр, Новосибирск.",
                    "website": "https://example.com/sibtech",
                    "city": "Новосибирск",
                    "verified": True,
                    "verification_requested": False,
                    "verification_rejected": False,
                    "corporate_email": "info@sibtech.example",
                },
            )
            company_nn, _ = Company.objects.update_or_create(
                owner=employer_nn,
                defaults={
                    "name": f"{DEMO_PREFIX} Волга IT",
                    "description": "Финтех и банковские решения, Нижний Новгород.",
                    "website": "https://example.com/volgait",
                    "city": "Нижний Новгород",
                    "verified": True,
                    "verification_requested": False,
                    "verification_rejected": False,
                    "corporate_email": "hr@volgait.example",
                },
            )

            deadline_far = date.today() + timedelta(days=120)

        # --- возможности (без post_save уведомлений) ---
        with _without_opportunity_post_save():
            msk_intern = self._upsert_opportunity(
                company=company_msk,
                title=f"{DEMO_PREFIX} Стажировка Python (бэкенд)",
                description=(
                    "Оплачиваемая стажировка 3 месяца: REST API, тесты, code review. "
                    "Наставник из команды разработки."
                ),
                type_=Opportunity.Type.INTERNSHIP,
                format_=Opportunity.Format.HYBRID,
                city="Москва",
                address="Москва, Пресненская наб., 12",
                latitude=55.7496,
                longitude=37.5407,
                deadline=deadline_far,
                required_skills="Python, Git, основы SQL",
                salary_min=40000,
                salary_max=60000,
            )
            msk_mentor = self._upsert_opportunity(
                company=company_msk,
                title=f"{DEMO_PREFIX} Менторство: Django и продакшен",
                description=(
                    "Раз в неделю созвон 1:1, разбор архитектуры, деплоя и карьерных шагов."
                ),
                type_=Opportunity.Type.MENTOR,
                format_=Opportunity.Format.REMOTE,
                city="Москва",
                address="Москва, Ленинский проспект, 15",
                latitude=55.7060,
                longitude=37.5880,
                deadline=deadline_far,
                required_skills="Django, Docker",
            )
            msk_job = self._upsert_opportunity(
                company=company_msk,
                title=f"{DEMO_PREFIX} Middle Python Backend",
                description=(
                    "Микросервисы, интеграции, проектирование API. Стек: Python, Django/FastAPI, PostgreSQL."
                ),
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.REMOTE,
                city="Москва",
                address="Москва, ул. Тверская, 7",
                latitude=55.7601,
                longitude=37.6146,
                deadline=deadline_far,
                required_skills="Python, Django, PostgreSQL, Redis",
                salary_min=200000,
                salary_max=280000,
            )
            msk_event = self._upsert_opportunity(
                company=company_msk,
                title=f"{DEMO_PREFIX} IT-митап: карьера и нетворкинг",
                description="Доклады, кофе-брейк, speed networking.",
                type_=Opportunity.Type.EVENT,
                format_=Opportunity.Format.OFFICE,
                city="Москва",
                address="Москва, Красная площадь, 3 (ГУМ, конференц-зона)",
                latitude=55.7539,
                longitude=37.6208,
                deadline=date.today() + timedelta(days=14),
                required_skills="",
            )

            spb_front = self._upsert_opportunity(
                company=company_spb,
                title=f"{DEMO_PREFIX} Frontend (React, TypeScript)",
                description="Продуктовая команда: React 18, RTK Query, дизайн-система, a11y.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.HYBRID,
                city="Санкт-Петербург",
                address="Санкт-Петербург, Невский проспект, 28",
                latitude=59.9343,
                longitude=30.3351,
                deadline=deadline_far,
                required_skills="React, TypeScript, HTML/CSS",
                salary_min=150000,
                salary_max=220000,
            )
            spb_qa = self._upsert_opportunity(
                company=company_spb,
                title=f"{DEMO_PREFIX} Стажировка QA (ручное тестирование)",
                description="Чек-листы, регрессы, работа с баг-трекером, основы автотестов.",
                type_=Opportunity.Type.INTERNSHIP,
                format_=Opportunity.Format.OFFICE,
                city="Санкт-Петербург",
                address="Санкт-Петербург, Большой проспект Васильевского острова, 16",
                latitude=59.9419,
                longitude=30.2759,
                deadline=deadline_far,
                required_skills="Внимательность, Postman",
                salary_min=35000,
                salary_max=50000,
            )
            spb_event = self._upsert_opportunity(
                company=company_spb,
                title=f"{DEMO_PREFIX} Мини-хакатон: 12 часов кода",
                description="Команды по 3–4 человека, кейсы от партнёров, призы.",
                type_=Opportunity.Type.EVENT,
                format_=Opportunity.Format.OFFICE,
                city="Санкт-Петербург",
                address="Санкт-Петербург, наб. реки Фонтанки, 20",
                latitude=59.9320,
                longitude=30.3450,
                deadline=date.today() + timedelta(days=21),
                required_skills="",
            )

            kzn_devops = self._upsert_opportunity(
                company=company_kzn,
                title=f"{DEMO_PREFIX} DevOps / SRE (Kubernetes)",
                description="Кластеры k8s, CI/CD, мониторинг, on-call по ротации.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.HYBRID,
                city="Казань",
                address="Казань, ул. Баумана, 58",
                latitude=55.7963,
                longitude=49.1088,
                deadline=deadline_far,
                required_skills="Kubernetes, Linux, Go или Python, CI/CD",
                salary_min=180000,
                salary_max=260000,
            )
            kzn_data = self._upsert_opportunity(
                company=company_kzn,
                title=f"{DEMO_PREFIX} Стажировка Data Engineer",
                description="ETL, Airflow, DWH, поддержка пайплайнов.",
                type_=Opportunity.Type.INTERNSHIP,
                format_=Opportunity.Format.OFFICE,
                city="Казань",
                address="Казань, ул. Пушкина, 4",
                latitude=55.7887,
                longitude=49.1221,
                deadline=deadline_far,
                required_skills="SQL, Python",
                salary_min=45000,
                salary_max=65000,
            )

            ekb_python = self._upsert_opportunity(
                company=company_ekb,
                title=f"{DEMO_PREFIX} Python-разработчик (промышленная аналитика)",
                description="Интеграции с ERP, отчёты, внутренние сервисы на Django.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.OFFICE,
                city="Екатеринбург",
                address="Екатеринбург, ул. Вайнера, 1",
                latitude=56.8386,
                longitude=60.5985,
                deadline=deadline_far,
                required_skills="Python, Django, PostgreSQL",
                salary_min=130000,
                salary_max=190000,
            )
            
            # Дополнительные вакансии
            nsk_mobile = self._upsert_opportunity(
                company=company_nsk,
                title=f"{DEMO_PREFIX} iOS-разработчик",
                description="Разработка мобильных приложений на Swift, работа с UIKit и SwiftUI.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.HYBRID,
                city="Новосибирск",
                address="Новосибирск, Красный проспект, 35",
                latitude=55.0415,
                longitude=82.9346,
                deadline=deadline_far,
                required_skills="Swift, iOS, UIKit, SwiftUI",
                salary_min=160000,
                salary_max=240000,
            )
            
            nn_java = self._upsert_opportunity(
                company=company_nn,
                title=f"{DEMO_PREFIX} Java Backend Developer",
                description="Разработка микросервисов для банковских систем на Spring Boot.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.REMOTE,
                city="Нижний Новгород",
                address="Нижний Новгород, ул. Большая Покровская, 60",
                latitude=56.3269,
                longitude=44.0059,
                deadline=deadline_far,
                required_skills="Java, Spring Boot, Kafka, PostgreSQL",
                salary_min=200000,
                salary_max=300000,
            )
            
            msk_ml = self._upsert_opportunity(
                company=company_msk,
                title=f"{DEMO_PREFIX} ML Engineer (стажировка)",
                description="Обучение моделей, работа с данными, внедрение в продакшен.",
                type_=Opportunity.Type.INTERNSHIP,
                format_=Opportunity.Format.HYBRID,
                city="Москва",
                address="Москва, Ленинский проспект, 32",
                latitude=55.7060,
                longitude=37.5880,
                deadline=deadline_far,
                required_skills="Python, PyTorch, NumPy, Pandas",
                salary_min=50000,
                salary_max=70000,
            )
            
            spb_designer = self._upsert_opportunity(
                company=company_spb,
                title=f"{DEMO_PREFIX} UI/UX Designer",
                description="Проектирование интерфейсов, работа с дизайн-системой, прототипирование.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.OFFICE,
                city="Санкт-Петербург",
                address="Санкт-Петербург, Лиговский проспект, 74",
                latitude=59.9272,
                longitude=30.3600,
                deadline=deadline_far,
                required_skills="Figma, UI/UX, Prototyping",
                salary_min=120000,
                salary_max=180000,
            )
            
            kzn_fullstack = self._upsert_opportunity(
                company=company_kzn,
                title=f"{DEMO_PREFIX} Fullstack Developer (Node.js + React)",
                description="Разработка веб-приложений полного цикла.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.REMOTE,
                city="Казань",
                address="Казань, ул. Петербургская, 1",
                latitude=55.7963,
                longitude=49.1088,
                deadline=deadline_far,
                required_skills="Node.js, React, TypeScript, MongoDB",
                salary_min=170000,
                salary_max=250000,
            )
            
            ekb_qa_auto = self._upsert_opportunity(
                company=company_ekb,
                title=f"{DEMO_PREFIX} QA Automation Engineer",
                description="Автоматизация тестирования, CI/CD, Selenium, Pytest.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.HYBRID,
                city="Екатеринбург",
                address="Екатеринбург, ул. Малышева, 51",
                latitude=56.8389,
                longitude=60.6057,
                deadline=deadline_far,
                required_skills="Python, Selenium, Pytest, CI/CD",
                salary_min=140000,
                salary_max=200000,
            )
            
            nsk_game = self._upsert_opportunity(
                company=company_nsk,
                title=f"{DEMO_PREFIX} Unity Game Developer",
                description="Разработка мобильных игр на Unity, работа с 2D/3D графикой.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.OFFICE,
                city="Новосибирск",
                address="Новосибирск, ул. Каменская, 50",
                latitude=55.0415,
                longitude=82.9346,
                deadline=deadline_far,
                required_skills="Unity, C#, Game Development",
                salary_min=150000,
                salary_max=220000,
            )
            
            nn_analyst = self._upsert_opportunity(
                company=company_nn,
                title=f"{DEMO_PREFIX} Бизнес-аналитик (стажировка)",
                description="Анализ данных, построение отчётов, работа с SQL и Power BI.",
                type_=Opportunity.Type.INTERNSHIP,
                format_=Opportunity.Format.OFFICE,
                city="Нижний Новгород",
                address="Нижний Новгород, пл. Минина и Пожарского, 7",
                latitude=56.3269,
                longitude=44.0059,
                deadline=deadline_far,
                required_skills="SQL, Excel, Power BI",
                salary_min=40000,
                salary_max=55000,
            )
            
            msk_security = self._upsert_opportunity(
                company=company_msk,
                title=f"{DEMO_PREFIX} Information Security Specialist",
                description="Аудит безопасности, пентесты, работа с SIEM системами.",
                type_=Opportunity.Type.JOB,
                format_=Opportunity.Format.HYBRID,
                city="Москва",
                address="Москва, ул. Тверская, 12",
                latitude=55.7601,
                longitude=37.6146,
                deadline=deadline_far,
                required_skills="Security, Penetration Testing, SIEM",
                salary_min=180000,
                salary_max=280000,
            )

            # Теги создаются автоматически из required_skills каждой вакансии
            all_opportunities = [
                msk_intern, msk_mentor, msk_job, msk_event,
                spb_front, spb_qa, spb_event,
                kzn_devops, kzn_data,
                ekb_python,
                nsk_mobile, nn_java, msk_ml, spb_designer,
                kzn_fullstack, ekb_qa_auto, nsk_game, nn_analyst, msk_security
            ]
            
            for opp in all_opportunities:
                if opp.required_skills:
                    # Разбиваем навыки по запятым и создаем теги
                    skills = [s.strip() for s in opp.required_skills.split(',') if s.strip()]
                    tags_to_add = []
                    for skill in skills:
                        tag, _ = Tag.objects.get_or_create(name=skill)
                        tags_to_add.append(tag)
                    opp.tags.set(tags_to_add)

        with transaction.atomic():
            _ensure_contact(student, student2)
            _ensure_contact(student, student3)
            _ensure_contact(student2, student3)
            _ensure_contact(student, student4)
            _ensure_contact(student2, student5)
            _ensure_contact(student3, student6)
            _ensure_contact(student4, student7)
            _ensure_contact(student5, student8)
            _ensure_contact(student6, student9)
            _ensure_contact(student7, student10)

            CompanyRating.objects.update_or_create(
                user=student,
                company=company_msk,
                defaults={"score": 5},
            )
            CompanyRating.objects.update_or_create(
                user=student2,
                company=company_msk,
                defaults={"score": 4},
            )
            CompanyRating.objects.update_or_create(
                user=student3,
                company=company_msk,
                defaults={"score": 5},
            )
            CompanyRating.objects.update_or_create(
                user=student,
                company=company_spb,
                defaults={"score": 4},
            )
            CompanyRating.objects.update_or_create(
                user=student2,
                company=company_spb,
                defaults={"score": 5},
            )
            CompanyRating.objects.update_or_create(
                user=student4,
                company=company_kzn,
                defaults={"score": 5},
            )
            CompanyRating.objects.update_or_create(
                user=student5,
                company=company_ekb,
                defaults={"score": 4},
            )
            CompanyRating.objects.update_or_create(
                user=student6,
                company=company_nsk,
                defaults={"score": 5},
            )

            app_msk, _ = Application.objects.update_or_create(
                user=student,
                opportunity=msk_job,
                defaults={"status": "viewed"},
            )
            Application.objects.update_or_create(
                user=student2,
                opportunity=spb_front,
                defaults={"status": "sent"},
            )
            Application.objects.update_or_create(
                user=student3,
                opportunity=kzn_data,
                defaults={"status": "viewed"},
            )
            Application.objects.update_or_create(
                user=student4,
                opportunity=nn_java,
                defaults={"status": "sent"},
            )
            Application.objects.update_or_create(
                user=student5,
                opportunity=msk_ml,
                defaults={"status": "viewed"},
            )
            Application.objects.update_or_create(
                user=student6,
                opportunity=ekb_qa_auto,
                defaults={"status": "sent"},
            )
            Application.objects.update_or_create(
                user=student7,
                opportunity=kzn_fullstack,
                defaults={"status": "viewed"},
            )
            Application.objects.update_or_create(
                user=student8,
                opportunity=nn_analyst,
                defaults={"status": "sent"},
            )
            Application.objects.update_or_create(
                user=student9,
                opportunity=nsk_mobile,
                defaults={"status": "viewed"},
            )
            Application.objects.update_or_create(
                user=student10,
                opportunity=spb_designer,
                defaults={"status": "sent"},
            )

            share_msg = "Привет! Вакансия на Невском — React/TS, как раз под твой стек. Глянь описание."
            share, sh_created = OpportunityShare.objects.get_or_create(
                from_user=student,
                to_user=student2,
                opportunity=spb_front,
                defaults={"message": share_msg},
            )
            if sh_created:
                Notification.objects.create(
                    user=student2,
                    message=(
                        f"{student.username} рекомендует вам вакансию «{spb_front.title}» "
                        f"({company_spb.name}). Комментарий: {share_msg}"
                    ),
                    notification_type="vacancy_shared",
                    opportunity_title=spb_front.title,
                    opportunity_id=spb_front.id,
                    company_name=company_spb.name,
                )
            
            # Дополнительные пересылки вакансий
            share2_msg = "Смотри, Java в Нижнем, хорошие условия!"
            share2, sh2_created = OpportunityShare.objects.get_or_create(
                from_user=student3,
                to_user=student4,
                opportunity=nn_java,
                defaults={"message": share2_msg},
            )
            if sh2_created:
                Notification.objects.create(
                    user=student4,
                    message=(
                        f"{student3.username} рекомендует вам вакансию «{nn_java.title}» "
                        f"({company_nn.name}). Комментарий: {share2_msg}"
                    ),
                    notification_type="vacancy_shared",
                    opportunity_title=nn_java.title,
                    opportunity_id=nn_java.id,
                    company_name=company_nn.name,
                )
            
            share3_msg = "Стажировка по ML в Москве, отличный старт!"
            share3, sh3_created = OpportunityShare.objects.get_or_create(
                from_user=student2,
                to_user=student5,
                opportunity=msk_ml,
                defaults={"message": share3_msg},
            )
            if sh3_created:
                Notification.objects.create(
                    user=student5,
                    message=(
                        f"{student2.username} рекомендует вам вакансию «{msk_ml.title}» "
                        f"({company_msk.name}). Комментарий: {share3_msg}"
                    ),
                    notification_type="vacancy_shared",
                    opportunity_title=msk_ml.title,
                    opportunity_id=msk_ml.id,
                    company_name=company_msk.name,
                )
            
            share4_msg = "QA автоматизация в Екб, подходит под твои навыки"
            share4, sh4_created = OpportunityShare.objects.get_or_create(
                from_user=student5,
                to_user=student6,
                opportunity=ekb_qa_auto,
                defaults={"message": share4_msg},
            )
            if sh4_created:
                Notification.objects.create(
                    user=student6,
                    message=(
                        f"{student5.username} рекомендует вам вакансию «{ekb_qa_auto.title}» "
                        f"({company_ekb.name}). Комментарий: {share4_msg}"
                    ),
                    notification_type="vacancy_shared",
                    opportunity_title=ekb_qa_auto.title,
                    opportunity_id=ekb_qa_auto.id,
                    company_name=company_ekb.name,
                )
            
            share5_msg = "iOS разработка в Новосибирске, интересный проект"
            share5, sh5_created = OpportunityShare.objects.get_or_create(
                from_user=student7,
                to_user=student9,
                opportunity=nsk_mobile,
                defaults={"message": share5_msg},
            )
            if sh5_created:
                Notification.objects.create(
                    user=student9,
                    message=(
                        f"{student7.username} рекомендует вам вакансию «{nsk_mobile.title}» "
                        f"({company_nsk.name}). Комментарий: {share5_msg}"
                    ),
                    notification_type="vacancy_shared",
                    opportunity_title=nsk_mobile.title,
                    opportunity_id=nsk_mobile.id,
                    company_name=company_nsk.name,
                )

            ct12, _ = get_or_create_contact_thread(student, student2)
            if not ct12.messages.filter(body__icontains="обменяемся контактами").exists():
                send_message(
                    ct12,
                    student,
                    "Привет! Видел твой профиль — давай обменяемся контактами.",
                )
                send_message(
                    ct12,
                    student2,
                    "Привет! Да, с удовольствием. На какой стек смотришь сейчас?",
                )

            if not ct12.messages.filter(body__icontains="Вакансия:").exists():
                link = f"http://127.0.0.1:8000/opportunities/{spb_front.id}/"
                body_share = f"Вакансия: «{spb_front.title}»\n{link}\n{share_msg}"
                send_message(ct12, student, body_share)
            
            # Дополнительные диалоги между студентами
            ct34, _ = get_or_create_contact_thread(student3, student4)
            if not ct34.messages.exists():
                send_message(ct34, student3, "Привет! Как проходит поиск работы?")
                send_message(ct34, student4, "Привет! Откликнулась на несколько вакансий, жду ответа.")
                link_java = f"http://127.0.0.1:8000/opportunities/{nn_java.id}/"
                send_message(ct34, student3, f"Вакансия: «{nn_java.title}»\n{link_java}\n{share2_msg}")
            
            ct25, _ = get_or_create_contact_thread(student2, student5)
            if not ct25.messages.exists():
                send_message(ct25, student2, "Привет! Интересуешься ML?")
                send_message(ct25, student5, "Да, изучаю PyTorch сейчас.")
                link_ml = f"http://127.0.0.1:8000/opportunities/{msk_ml.id}/"
                send_message(ct25, student2, f"Вакансия: «{msk_ml.title}»\n{link_ml}\n{share3_msg}")
            
            ct56, _ = get_or_create_contact_thread(student5, student6)
            if not ct56.messages.exists():
                send_message(ct56, student5, "Привет! Ты в QA, верно?")
                send_message(ct56, student6, "Да, занимаюсь автоматизацией тестирования.")
                link_qa = f"http://127.0.0.1:8000/opportunities/{ekb_qa_auto.id}/"
                send_message(ct56, student5, f"Вакансия: «{ekb_qa_auto.title}»\n{link_qa}\n{share4_msg}")
            
            ct79, _ = get_or_create_contact_thread(student7, student9)
            if not ct79.messages.exists():
                send_message(ct79, student7, "Привет! Разрабатываешь под iOS?")
                send_message(ct79, student9, "Да, работаю со Swift и UIKit.")
                link_ios = f"http://127.0.0.1:8000/opportunities/{nsk_mobile.id}/"
                send_message(ct79, student7, f"Вакансия: «{nsk_mobile.title}»\n{link_ios}\n{share5_msg}")
            
            ct13, _ = get_or_create_contact_thread(student, student3)
            if not ct13.messages.exists():
                send_message(ct13, student, "Привет! Как дела с DevOps?")
                send_message(ct13, student3, "Отлично! Изучаю Kubernetes.")
            
            ct47, _ = get_or_create_contact_thread(student4, student7)
            if not ct47.messages.exists():
                send_message(ct47, student4, "Привет! Работаешь с Vue?")
                send_message(ct47, student7, "Да, делаю проекты на Nuxt.")
            
            ct58, _ = get_or_create_contact_thread(student5, student8)
            if not ct58.messages.exists():
                send_message(ct58, student5, "Привет! Занимаешься аналитикой?")
                send_message(ct58, student8, "Да, работаю с SQL и Power BI.")

            ref_note = "Сильный в Linux и Kubernetes; pet-проекты на Go; ответственный."
            referral, ref_created = StudentReferral.objects.get_or_create(
                referrer=student,
                referred=student3,
                opportunity=kzn_devops,
                defaults={"note": ref_note},
            )
            if ref_created:
                ref_name = student3.full_name or student3.username
                Notification.objects.create(
                    user=employer_kzn,
                    message=(
                        f"Студент {student.username} рекомендует кандидата {ref_name} "
                        f"на вакансию «{kzn_devops.title}». Комментарий: {ref_note}"
                    ),
                    notification_type="student_referral",
                    opportunity_title=kzn_devops.title,
                    opportunity_id=kzn_devops.id,
                    company_name=company_kzn.name,
                )

            thr_ref, _ = get_or_create_employer_thread(
                student=student,
                employer=employer_kzn,
                opportunity=kzn_devops,
                referral=referral,
            )
            if not thr_ref.messages.exists():
                ref_name = student3.full_name or student3.username
                send_message(
                    thr_ref,
                    student,
                    f"Рекомендую кандидата {ref_name} на «{kzn_devops.title}». ({ref_note})",
                )
                send_message(
                    thr_ref,
                    employer_kzn,
                    (
                        f"Спасибо за рекомендацию! Посмотрел профиль {ref_name} — релевантный опыт по k8s. "
                        "Передал в HR: приглашаем на техническое интервью на следующей неделе."
                    ),
                )

            dt_kzn_to_referred, _ = get_or_create_employer_direct_thread(employer_kzn, student3)
            if not dt_kzn_to_referred.messages.exists():
                opp_link = f"http://127.0.0.1:8000/opportunities/{kzn_devops.id}/"
                send_message(
                    dt_kzn_to_referred,
                    employer_kzn,
                    f"{opp_link}\n\n"
                    "Добрый день! Пишем вам по рекомендации. "
                    "Приглашаем на техническое интервью на следующей неделе.",
                )

            et_msk, _ = get_or_create_employer_thread(
                student=student,
                employer=employer,
                opportunity=msk_job,
                application=app_msk,
            )
            if not et_msk.messages.exists():
                send_message(
                    et_msk,
                    student,
                    "Здравствуйте! Откликнулся на вакансию Middle Python — готов к тестовому заданию.",
                )
                send_message(
                    et_msk,
                    employer,
                    "Добрый день! Спасибо за отклик. Отправлю ТЗ на почту в течение дня.",
                )

            dt, _ = get_or_create_employer_direct_thread(employer, student2)
            if not dt.messages.exists():
                send_message(
                    dt,
                    employer,
                    "Здравствуйте! Увидели ваш профиль — есть подходящий проект на фронтенд.",
                )
                send_message(
                    dt,
                    student2,
                    "Добрый день! Интересно, пришлите, пожалуйста, детали.",
                )

            dt_spb_s2, _ = get_or_create_employer_direct_thread(employer_spb, student2)
            if not dt_spb_s2.messages.exists():
                send_message(
                    dt_spb_s2,
                    student2,
                    "Здравствуйте! Вопрос по вакансиям Северного Кода.",
                )

            dt_spb_s1, _ = get_or_create_employer_direct_thread(employer_spb, student)
            if not dt_spb_s1.messages.exists():
                send_message(
                    dt_spb_s1,
                    student,
                    "Добрый день! Есть вопрос по вакансии Frontend в СПб.",
                )
            
            # Дополнительные диалоги с работодателями
            dt_nsk_s9, _ = get_or_create_employer_direct_thread(employer_nsk, student9)
            if not dt_nsk_s9.messages.exists():
                send_message(
                    dt_nsk_s9,
                    employer_nsk,
                    "Здравствуйте! Увидели ваш профиль, интересует iOS разработка?",
                )
                send_message(
                    dt_nsk_s9,
                    student9,
                    "Да, интересно! Расскажите подробнее о проекте.",
                )
            
            dt_nn_s4, _ = get_or_create_employer_direct_thread(employer_nn, student4)
            if not dt_nn_s4.messages.exists():
                send_message(
                    dt_nn_s4,
                    employer_nn,
                    "Добрый день! Приглашаем на собеседование по Java позиции.",
                )
                send_message(
                    dt_nn_s4,
                    student4,
                    "Здравствуйте! Спасибо, готова к собеседованию.",
                )
            
            dt_ekb_s6, _ = get_or_create_employer_direct_thread(employer_ekb, student6)
            if not dt_ekb_s6.messages.exists():
                send_message(
                    dt_ekb_s6,
                    student6,
                    "Здравствуйте! Интересует позиция QA автоматизатора.",
                )
                send_message(
                    dt_ekb_s6,
                    employer_ekb,
                    "Добрый день! Отлично, отправлю детали на почту.",
                )
            
            dt_msk_s5, _ = get_or_create_employer_direct_thread(employer, student5)
            if not dt_msk_s5.messages.exists():
                send_message(
                    dt_msk_s5,
                    employer,
                    "Здравствуйте! Видели ваше резюме, есть стажировка по ML.",
                )
                send_message(
                    dt_msk_s5,
                    student5,
                    "Добрый день! Очень интересно, хочу узнать больше.",
                )
            
            dt_kzn_s7, _ = get_or_create_employer_direct_thread(employer_kzn, student7)
            if not dt_kzn_s7.messages.exists():
                send_message(
                    dt_kzn_s7,
                    student7,
                    "Здравствуйте! Вопрос по fullstack позиции.",
                )
                send_message(
                    dt_kzn_s7,
                    employer_kzn,
                    "Добрый день! Слушаю вас.",
                )
            
            dt_nn_s8, _ = get_or_create_employer_direct_thread(employer_nn, student8)
            if not dt_nn_s8.messages.exists():
                send_message(
                    dt_nn_s8,
                    employer_nn,
                    "Здравствуйте! Приглашаем на стажировку бизнес-аналитика.",
                )
                send_message(
                    dt_nn_s8,
                    student8,
                    "Здравствуйте! С удовольствием, когда можно начать?",
                )

        self.stdout.write(self.style.SUCCESS("Демо-данные созданы."))
        self.stdout.write(
            "Студенты: demo_student, demo_student2, demo_student3, demo_student4, demo_student5, "
            "demo_student6, demo_student7, demo_student8, demo_student9, demo_student10 | "
            "demo_student_blocked (заблокирован, вход недоступен) | "
            "Работодатели: demo_employer, demo_employer_kzn, demo_employer_ekb, demo_employer_nsk, demo_employer_nn | "
            "demo_employer_spb (заблокирован) | administrator (ведущий куратор) | demo_curator"
        )
        self.stdout.write("Пароль: как при запуске --password или переменная DEMO_SEED_PASSWORD")

    def _upsert_user(self, username, email, role, password, **extra):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": email, "role": role, **extra},
        )
        if not created:
            user.email = email
            user.role = role
            for k, v in extra.items():
                setattr(user, k, v)
            user.save()
        user.set_password(password)
        user.save()
        return user

    def _upsert_opportunity(self, company, title, **fields):
        type_ = fields.pop("type_")
        format_ = fields.pop("format_")
        opp, _ = Opportunity.objects.update_or_create(
            company=company,
            title=title,
            defaults={
                "type": type_,
                "format": format_,
                "status": Opportunity.Status.APPROVED,
                "submitted_for_verification": False,
                "is_closed_by_employer": False,
                "listing_notification_sent": True,
                **fields,
            },
        )
        return opp
