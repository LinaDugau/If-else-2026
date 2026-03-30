from django.core.management.base import BaseCommand
from opportunities.models import Opportunity, Tag
from users.models import User
import re


def parse_skills(skills_string):
    """
    Парсит строку навыков, разделяя по запятой и слову 'или'
    Возвращает список уникальных навыков
    """
    if not skills_string:
        return []
    
    # Заменяем " или " на запятую (с пробелами вокруг)
    skills_string = re.sub(r'\s+или\s+', ',', skills_string, flags=re.IGNORECASE)
    
    # Разделяем только по запятой
    skills = [s.strip() for s in skills_string.split(',') if s.strip()]
    
    # Возвращаем уникальные навыки (case-insensitive)
    seen = set()
    unique_skills = []
    for skill in skills:
        skill_lower = skill.lower()
        if skill_lower not in seen:
            seen.add(skill_lower)
            unique_skills.append(skill)
    
    return unique_skills


class Command(BaseCommand):
    help = 'Удаляет все теги и пересоздает их с правильным парсингом'

    def handle(self, *args, **options):
        # Удаляем все существующие теги
        deleted_count = Tag.objects.count()
        Tag.objects.all().delete()
        self.stdout.write(f'Удалено {deleted_count} старых тегов')
        
        all_skills = {}  # Используем dict для сохранения оригинального регистра
        
        # Собираем навыки из вакансий
        for opportunity in Opportunity.objects.all():
            if opportunity.required_skills:
                skills = parse_skills(opportunity.required_skills)
                for skill in skills:
                    skill_lower = skill.lower()
                    if skill_lower not in all_skills:
                        all_skills[skill_lower] = skill
        
        # Собираем навыки из профилей студентов
        for user in User.objects.filter(role='student', skills__isnull=False).exclude(skills=''):
            if user.skills:
                skills = parse_skills(user.skills)
                for skill in skills:
                    skill_lower = skill.lower()
                    if skill_lower not in all_skills:
                        all_skills[skill_lower] = skill
        
        # Создаем теги
        created_count = 0
        for skill in all_skills.values():
            tag, created = Tag.objects.get_or_create(name=skill)
            if created:
                created_count += 1
                self.stdout.write(f'Создан тег: {skill}')
        
        # Пересоздаем связи между вакансиями и тегами
        self.stdout.write('\nПересоздание связей вакансий с тегами...')
        for opportunity in Opportunity.objects.all():
            if opportunity.required_skills:
                # Очищаем старые связи
                opportunity.tags.clear()
                
                # Создаем новые связи
                skills = parse_skills(opportunity.required_skills)
                for skill in skills:
                    try:
                        tag = Tag.objects.get(name__iexact=skill)
                        opportunity.tags.add(tag)
                    except Tag.DoesNotExist:
                        self.stdout.write(self.style.WARNING(f'Тег не найден: {skill}'))
        
        self.stdout.write(
            self.style.SUCCESS(f'\nУспешно создано {created_count} новых тегов из {len(all_skills)} уникальных навыков')
        )
