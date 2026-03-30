# Трамплин

Платформа для связи соискателей (студентов и выпускников) с работодателями в IT: вакансии и мероприятия на карте, отклики, нетворкинг, сообщения, верификация компаний куратором.

**Стек:** Django 5, MySQL/PostgreSQL, Leaflet (карта), Bootstrap 5.

**Фильтры на главной:** тип, формат и тег/навык реализованы через **django-filter** — класс `HomeOpportunityFilter` в `opportunities/filters.py`. Диапазон зарплаты (`pay_min` / `pay_max`) обрабатывается во view с логикой пересечения диапазонов.

## Требования

- **Python** 3.10 или новее
- **MySQL** 5.7+ или **PostgreSQL** 12+
- **Docker** и **Docker Compose** (для запуска в контейнерах)

## Установка и запуск

### Вариант 1: Локальная разработка

#### 1. Клонирование репозитория

```bash
git clone <url-репозитория>
cd ifelse
```

#### 2. Виртуальное окружение

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### 3. Установка зависимостей

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

#### 4. Настройка переменных окружения

Скопируйте файл с примером и отредактируйте значения:

```bash
# Windows (PowerShell)
copy .env.example .env

# Linux / macOS
cp .env.example .env
```

Основные параметры в `.env`:

```env
DJANGO_SECRET_KEY=ваш-секретный-ключ
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

# Выберите БД: mysql или postgresql
DJANGO_DB_ENGINE=mysql

# Для MySQL
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=trampoline
MYSQL_USER=trampoline
MYSQL_PASSWORD=ваш-пароль

# Для PostgreSQL
# DJANGO_DB_ENGINE=postgresql
# POSTGRES_HOST=127.0.0.1
# POSTGRES_PORT=5432
# POSTGRES_DB=trampoline
# POSTGRES_USER=trampoline
# POSTGRES_PASSWORD=ваш-пароль

DEMO_SEED_PASSWORD=Demo2024!Tr
```

#### 5. Подготовка базы данных

**Для MySQL:**

```sql
CREATE DATABASE trampoline CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'trampoline'@'localhost' IDENTIFIED BY 'ваш-пароль';
GRANT ALL PRIVILEGES ON trampoline.* TO 'trampoline'@'localhost';
FLUSH PRIVILEGES;
```

**Для PostgreSQL:**

```sql
CREATE DATABASE trampoline;
CREATE USER trampoline WITH PASSWORD 'ваш-пароль';
GRANT ALL PRIVILEGES ON DATABASE trampoline TO trampoline;
```

#### 6. Применение миграций

```bash
python manage.py migrate
```

#### 7. Загрузка демо-данных (опционально)

Команда создаёт демонстрационные аккаунты, компании в разных городах, вакансии всех типов, отклики, контакты между студентами, пересылку вакансий, рекомендации кандидатов и переписки:

```bash
python manage.py seed_demo
```

**Демо-аккаунты:**

**Студенты (10 активных):**
- `demo_student` — Алексей Студентов (МГУ, Москва) — Python, Django, Git
- `demo_student2` — Мария Стажёркина (ВШЭ, СПб) — JavaScript, React, TypeScript
- `demo_student3` — Дмитрий Кандидатов (КФУ, Казань) — Go, Kubernetes, Linux, Docker
- `demo_student4` — Анна Программистова (СПбГУ, СПб) — Java, Spring Boot, PostgreSQL
- `demo_student5` — Игорь Разработчиков (МФТИ, Москва) — C++, Algorithms, ML
- `demo_student6` — Елена Тестировщикова (УрФУ, Екатеринбург) — QA, Selenium, Python
- `demo_student7` — Сергей Фронтендов (НГУ, Новосибирск) — Vue.js, Nuxt, CSS
- `demo_student8` — Ольга Аналитикова (РЭУ, Москва) — SQL, Power BI, Excel
- `demo_student9` — Максим Мобильщиков (ИТМО, СПб) — Swift, iOS, UIKit
- `demo_student10` — Виктория Дизайнерова (ВШЭ, Москва) — Figma, UI/UX, HTML/CSS
- `demo_student_blocked` — Пётр Заблокированов (заблокирован, вход недоступен)

**Работодатели (6 активных):**
- `demo_employer` — Иван Работодателев (ТехноСтарт, Москва)
- `demo_employer_kzn` — Ильдар Казанцев (Казань Digital, Казань)
- `demo_employer_ekb` — Анна Уральцева (Уральский Софт, Екатеринбург)
- `demo_employer_nsk` — Павел Сибиряков (Сибирские Технологии, Новосибирск)
- `demo_employer_nn` — Татьяна Волжская (Волга IT, Нижний Новгород)
- `demo_employer_spb` — Ольга Северова (Северный Код, СПб) — заблокирован

**Кураторы:**
- `administrator` — Администратор платформы (ведущий куратор, суперпользователь)
- `demo_curator` — Елена Кураторова (обычный куратор)

**Компании (6 верифицированных):**
- ТехноСтарт (Москва)
- Северный Код (Санкт-Петербург)
- Казань Digital (Казань)
- Уральский Софт (Екатеринбург)
- Сибирские Технологии (Новосибирск)
- Волга IT (Нижний Новгород)

**Вакансии и мероприятия (19 шт.):**
- Стажировки: Python Backend, QA, Data Engineer, ML Engineer, Бизнес-аналитик
- Вакансии: Middle Python, Frontend React, DevOps/SRE, iOS, Java Backend, UI/UX Designer, Fullstack Node.js+React, QA Automation, Unity Game Developer, Information Security
- Менторство: Django и продакшен
- Мероприятия: IT-митап, Мини-хакатон

**Дополнительно создаётся:**
- Контакты между студентами (10 связей)
- Отклики на вакансии (10 откликов с разными статусами)
- Оценки компаний (8 оценок от студентов)
- Пересылка вакансий между студентами (5 рекомендаций)
- Рекомендация кандидата работодателю (1 referral)
- Переписки: студент↔студент (9 диалогов), студент↔работодатель (10 диалогов)

Пароль для всех: значение из `DEMO_SEED_PASSWORD` в `.env` (по умолчанию `Demo2024!Tr`)

#### 8. Создание суперпользователя (опционально)

```bash
python manage.py createsuperuser
```

Доступ к админ-панели Django: [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)

#### 9. Запуск сервера разработки

```bash
python manage.py runserver
```

Откройте в браузере: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)

---

### Вариант 2: Запуск через Docker

Docker Compose автоматически поднимает приложение и базу данных в контейнерах.

#### 1. Настройка переменных окружения

Создайте файл `.env` в корне проекта:

```bash
cp .env.example .env
```

Отредактируйте `.env` для выбора базы данных:

**Для PostgreSQL (по умолчанию):**

```env
DJANGO_DB_ENGINE=postgresql
DB_IMAGE=postgres:15-alpine
POSTGRES_DB=trampoline
POSTGRES_USER=trampoline
POSTGRES_PASSWORD=trampoline
```

**Для MySQL:**

```env
DJANGO_DB_ENGINE=mysql
DB_IMAGE=mysql:8.0
MYSQL_DATABASE=trampoline
MYSQL_USER=trampoline
MYSQL_PASSWORD=trampoline
MYSQL_ROOT_PASSWORD=root
```

#### 2. Запуск контейнеров

**С PostgreSQL:**

```bash
docker-compose --profile postgres up -d
```

**С MySQL:**

```bash
docker-compose --profile mysql up -d
```

Приложение будет доступно по адресу: [http://localhost:8000/](http://localhost:8000/)

#### 3. Загрузка демо-данных в Docker

```bash
docker-compose exec web python manage.py seed_demo
```

#### 4. Создание суперпользователя в Docker

```bash
docker-compose exec web python manage.py createsuperuser
```

#### 5. Остановка контейнеров

```bash
docker-compose down
```

Для удаления данных БД добавьте флаг `-v`:

```bash
docker-compose down -v
```

---

## Структура проекта

| Путь | Назначение |
|------|------------|
| `users/` | Модель пользователей, роли (студент, работодатель, куратор), аутентификация |
| `companies/` | Компании, верификация, рейтинг, загрузка документов |
| `opportunities/` | Вакансии и мероприятия, теги, избранное, рекомендации |
| `applications/` | Отклики на вакансии, уведомления, статусы |
| `networking/` | Контакты между студентами, запросы в друзья, рекомендации |
| `messaging/` | Система сообщений между пользователями |
| `curator/` | Кабинет куратора для модерации |
| `platform_admin/` | Административная панель платформы |
| `templates/` | HTML-шаблоны |
| `static/` | CSS, JavaScript, изображения |
| `media/` | Загружаемые файлы (аватары, логотипы, документы) |

---

## Основные функции

### Для студентов
- Просмотр вакансий и мероприятий на интерактивной карте
- Фильтрация по типу, формату, городу, тегам и зарплате
- Отклики на вакансии с отслеживанием статуса
- Избранное и рекомендации
- Нетворкинг: добавление контактов, обмен вакансиями
- Личные сообщения с работодателями и другими студентами
- Оценка компаний после прохождения собеседований

### Для работодателей
- Публикация вакансий и мероприятий
- Управление откликами (просмотр, принятие, отклонение)
- Верификация компании через куратора
- Переписка с кандидатами
- Получение рекомендаций студентов от других студентов

### Для кураторов
- Модерация вакансий и мероприятий
- Верификация компаний (проверка документов)
- Управление пользователями (блокировка, редактирование)
- Просмотр статистики платформы

---

## Продакшн

Для развёртывания в продакшн:

1. Установите `DJANGO_DEBUG=False` в `.env`
2. Сгенерируйте надёжный `DJANGO_SECRET_KEY`
3. Укажите реальные домены в `DJANGO_ALLOWED_HOSTS`
4. Соберите статику: `python manage.py collectstatic --noinput`
5. Настройте веб-сервер (Nginx/Apache) для раздачи статики и медиа
6. Используйте WSGI-сервер (Gunicorn, uWSGI) вместо `runserver`
7. Настройте SSL-сертификаты для HTTPS

---

## Технологии

- **Backend:** Django 5.0.3, Python 3.11
- **База данных:** MySQL 8.0 / PostgreSQL 15
- **Frontend:** Bootstrap 5, Leaflet.js
- **Фильтрация:** django-filter
- **Изображения:** Pillow
- **Геокодирование:** Nominatim API
- **Контейнеризация:** Docker, Docker Compose
