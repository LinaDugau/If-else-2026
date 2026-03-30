from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import Opportunity, Tag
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


@receiver(post_save, sender=Opportunity)
def create_tags_from_opportunity(sender, instance, created, **kwargs):
    """
    Создает теги из навыков вакансии при создании или обновлении
    """
    if instance.required_skills:
        # Парсим навыки: разделяем по запятым, пробелам и "или"
        skills = parse_skills(instance.required_skills)
        
        # Создаем теги с проверкой на повторение
        for skill in skills:
            Tag.objects.get_or_create(name=skill)
            print(f"DEBUG: Created/found tag: {skill}")
    
    # Уведомляем студентов только когда карточка реально на витрине (не будущее «запланировано»)
    if (
        created
        and instance.company.verified
        and instance.status == Opportunity.Status.APPROVED
        and instance.is_listed_on_site()
    ):
        from applications.notifications import notify_students_about_new_opportunity

        notify_students_about_new_opportunity(instance)


@receiver(post_save, sender='users.User')
def create_tags_from_user_skills(sender, instance, created, **kwargs):
    """
    Создает теги из навыков студента при создании или обновлении профиля
    """
    if instance.role == 'student' and instance.skills:
        # Парсим навыки: разделяем по запятым, пробелам и "или"
        skills = parse_skills(instance.skills)
        
        # Создаем теги с проверкой на повторение
        for skill in skills:
            Tag.objects.get_or_create(name=skill)
            print(f"DEBUG: Created/found tag from user skills: {skill}")