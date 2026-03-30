from django.db.models import Q, Count, F
from django.utils import timezone
from django.shortcuts import render
from opportunities.models import Opportunity, Tag, Favorite
from applications.models import Application
import re


def parse_skills(skills_string):
    """
    Парсит строку навыков, разделяя по запятой и слову 'или'
    Возвращает список уникальных навыков в нижнем регистре
    """
    if not skills_string:
        return []
    
    # Заменяем " или " на запятую (с пробелами вокруг)
    skills_string = re.sub(r'\s+или\s+', ',', skills_string, flags=re.IGNORECASE)
    
    # Разделяем только по запятой
    skills = [s.strip().lower() for s in skills_string.split(',') if s.strip()]
    
    # Возвращаем уникальные навыки
    return list(dict.fromkeys(skills))  # dict.fromkeys сохраняет порядок


def recommend_opportunities(user, limit=10):
    """
    Строгая система рекомендаций:
    1. Навыки должны совпадать более чем на 80%
    2. Офисные вакансии только в городе пользователя
    3. Удаленные и гибридные вакансии доступны всем
    """
    if not user.is_authenticated or user.role != 'student':
        return Opportunity.objects.none()
    
    print(f"DEBUG: Generating recommendations for user {user.username}")
    print(f"DEBUG: User skills: {user.skills}")
    print(f"DEBUG: User city: {user.city}")
    
    recommendations = []
    
    # Парсим навыки пользователя
    user_skills_lower = parse_skills(user.skills) if user.skills else []
    user_skills = user_skills_lower  # Для обратной совместимости
    
    if user_skills:
        print(f"DEBUG: Parsed user skills: {user_skills}")
    
    # Публичная выдача — только одобренные, не закрытые, уже на витрине по расписанию
    # Исключаем вакансии от заблокированных работодателей
    now = timezone.now()
    all_opportunities = (
        Opportunity.objects.filter(
            status=Opportunity.Status.APPROVED,
            is_closed_by_employer=False,
            company__owner__is_active=True,  # Исключаем заблокированных работодателей
        )
        .filter(Q(scheduled_publish_at__isnull=True) | Q(scheduled_publish_at__lte=now))
        .select_related("company")
        .prefetch_related("tags")
    )
    
    for opp in all_opportunities:
        should_recommend = False
        reason = ""
        
        # 1. Проверяем совпадение навыков (если у пользователя есть навыки)
        skill_match_percentage = 0
        opp_has_skills = False
        
        if user_skills:
            # Собираем все навыки вакансии
            opp_skills = set()
            
            # Из тегов
            for tag in opp.tags.all():
                opp_skills.add(tag.name.lower())
            
            # Из required_skills
            if opp.required_skills:
                req_skills = parse_skills(opp.required_skills)
                opp_skills.update(req_skills)
            
            opp_has_skills = len(opp_skills) > 0
            
            if opp_has_skills:
                # Считаем процент навыков ВАКАНСИИ, которые покрывает студент
                matching_skills = set(user_skills_lower) & opp_skills
                skill_match_percentage = (len(matching_skills) / len(opp_skills)) * 100
                
                print(f"DEBUG: {opp.title} - user skills: {user_skills_lower}, opp skills: {list(opp_skills)}")
                print(f"DEBUG: {opp.title} - matching: {list(matching_skills)}, percentage: {skill_match_percentage:.1f}%")
                
                # Требуем покрытие минимум 80% навыков вакансии
                required_match_percentage = 80
                
                print(f"DEBUG: {opp.title} - opp has {len(opp_skills)} skills, required match: {required_match_percentage}%")
                
                # Если навыки совпадают достаточно
                if skill_match_percentage >= required_match_percentage:
                    # Проверяем формат работы
                    if opp.format == 'remote':
                        should_recommend = True
                        reason = f"Remote job with {skill_match_percentage:.1f}% skill match (required: {required_match_percentage}%)"
                    elif opp.format in ['hybrid', 'office'] and user.city and opp.city:
                        # Офисная и гибридная работа только в городе пользователя
                        if opp.city.lower() == user.city.lower():
                            should_recommend = True
                            reason = f"{opp.format.title()} job in user's city with {skill_match_percentage:.1f}% skill match (required: {required_match_percentage}%)"
                        else:
                            reason = f"{opp.format.title()} job in different city ({opp.city} vs {user.city}), not recommended"
                    else:
                        reason = f"{opp.format.title()} job but city check failed"
                else:
                    reason = f"Insufficient skill match: {skill_match_percentage:.1f}% < {required_match_percentage}%"
            else:
                # У вакансии нет навыков - можем предлагать всем
                print(f"DEBUG: {opp.title} - no skills required, can recommend to anyone")
                if opp.format == 'remote':
                    should_recommend = True
                    reason = f"Remote job with no specific skills required"
                elif opp.format in ['hybrid', 'office'] and user.city and opp.city:
                    if opp.city.lower() == user.city.lower():
                        should_recommend = True
                        reason = f"{opp.format.title()} job in user's city with no specific skills required"
                    else:
                        reason = f"{opp.format.title()} job in different city, not recommended"
        else:
            # У пользователя нет навыков - проверяем только формат и город
            opp_skills = set()
            for tag in opp.tags.all():
                opp_skills.add(tag.name.lower())
            if opp.required_skills:
                req_skills = parse_skills(opp.required_skills)
                opp_skills.update(req_skills)
            
            opp_has_skills = len(opp_skills) > 0
            print(f"DEBUG: {opp.title} - user has no skills, opp has skills: {opp_has_skills}")
        
        # 2. Если навыков нет у пользователя, рекомендуем только вакансии БЕЗ требований к навыкам
        if not user_skills:
            # Проверяем, требует ли вакансия навыки
            if not opp_has_skills:
                # Вакансия не требует навыков - можем рекомендовать
                if opp.format == 'remote':
                    should_recommend = True
                    reason = "Remote job with no skills required (user has no skills)"
                elif opp.format in ['hybrid', 'office'] and user.city and opp.city:
                    # Офисная и гибридная работа только в городе пользователя
                    if opp.city.lower() == user.city.lower():
                        should_recommend = True
                        reason = f"{opp.format.title()} job in user's city with no skills required (user has no skills)"
            else:
                # Вакансия требует навыки, а у пользователя их нет - не рекомендуем
                reason = "User has no skills, but opportunity requires skills"
        
        # 3. Если город совпадает И это не офис/гибрид без навыков, показываем вакансию
        if user.city and opp.city and opp.city.lower() == user.city.lower():
            print(f"DEBUG: CITY MATCH - {opp.title} in {opp.city} matches user city {user.city}")
            # Для офисных и гибридных вакансий требуем совпадение навыков (если у пользователя есть навыки)
            if opp.format in ['office', 'hybrid']:
                if user_skills:
                    # Требуем покрытие минимум 80% навыков вакансии
                    required_match = 80
                    
                    if skill_match_percentage >= required_match or not opp_has_skills:
                        should_recommend = True
                        reason = f"{opp.format.title()} job in user's city ({user.city}) with {skill_match_percentage:.1f}% skill match (required: {required_match}%)"
                        print(f"DEBUG: OFFICE/HYBRID MATCH - {opp.title}: skill match {skill_match_percentage:.1f}% >= {required_match}%")
                    else:
                        reason = f"{opp.format.title()} job in user's city but insufficient skill match ({skill_match_percentage:.1f}% < {required_match}%)"
                        print(f"DEBUG: OFFICE/HYBRID NO MATCH - {opp.title}: skill match {skill_match_percentage:.1f}% < {required_match}%")
                else:
                    # У пользователя нет навыков - показываем все вакансии в городе
                    should_recommend = True
                    reason = f"{opp.format.title()} job in user's city ({user.city}) - no user skills to check"
            else:
                # Для удаленных вакансий город не критичен, но если совпадает - хорошо
                should_recommend = True
                reason = f"Job in user's city ({user.city})"
        
        # 4. Дополнительная проверка: исключаем офис/гибрид в другом городе без достаточного совпадения навыков
        if opp.format in ['office', 'hybrid'] and user.city and opp.city:
            if opp.city.lower() != user.city.lower():
                # Требуем покрытие минимум 80% навыков вакансии
                required_match = 80
                
                if skill_match_percentage < required_match:
                    should_recommend = False
                    reason = f"{opp.format.title()} job in different city ({opp.city} vs {user.city}) with insufficient skill match ({skill_match_percentage:.1f}% < {required_match}%)"
        
        if should_recommend:
            recommendations.append(opp)
            print(f"DEBUG: ✅ RECOMMENDED - {opp.title}: {reason}")
        else:
            if reason:
                print(f"DEBUG: ❌ NOT RECOMMENDED - {opp.title}: {reason}")
            else:
                print(f"DEBUG: ❌ NOT RECOMMENDED - {opp.title}: No matching criteria")
    
    # Сортируем рекомендации по приоритету
    def sort_priority(opp):
        priority = 0
        
        # Приоритет 1: Высокое совпадение навыков (процент навыков ВАКАНСИИ, которые покрывает студент)
        if user_skills:
            opp_skills = set()
            for tag in opp.tags.all():
                opp_skills.add(tag.name.lower())
            if opp.required_skills:
                req_skills = parse_skills(opp.required_skills)
                opp_skills.update(req_skills)
            
            if opp_skills:
                matching_skills = set(user_skills_lower) & opp_skills
                skill_match_percentage = (len(matching_skills) / len(opp_skills)) * 100
                priority += skill_match_percentage
            else:
                # Вакансия без навыков - средний приоритет
                priority += 40
        else:
            # У пользователя нет навыков - все вакансии равны по навыкам
            priority += 30
        
        # Приоритет 2: Город пользователя
        if user.city and opp.city and opp.city.lower() == user.city.lower():
            priority += 50
        
        # Приоритет 3: Удаленная работа
        if opp.format == 'remote':
            priority += 30
        
        # Приоритет 4: Офисная и гибридная работа в городе пользователя
        if opp.format in ['hybrid', 'office'] and user.city and opp.city and opp.city.lower() == user.city.lower():
            priority += 20
        
        return priority
    
    recommendations.sort(key=sort_priority, reverse=True)
    
    print(f"DEBUG: Final recommendations count: {len(recommendations)}")
    
    return recommendations  # Убираем лимит [:limit]


def get_recommended_for_home(request):
    """
    Возвращает рекомендованные вакансии для главной страницы
    Использует ту же логику, что и страница рекомендаций
    """
    if request.user.is_authenticated and request.user.role == 'student':
        return get_personalized_recommendations(request.user, 10)
    return Opportunity.objects.none()


def get_personalized_recommendations(user, limit=20):
    """
    Персонализированные рекомендации с учетом всех факторов
    """
    if not user.is_authenticated or user.role != 'student':
        return Opportunity.objects.none()
    
    # Получаем ID вакансий на которые есть активные отклики (исключаем отклоненные)
    from applications.models import Application
    active_application_ids = list(
        Application.objects.filter(user=user)
        .exclude(status='rejected')  # Исключаем только отклоненные, остальные статусы блокируют повторную подачу
        .values_list('opportunity_id', flat=True)
    )
    
    # Получаем базовые рекомендации без лимита
    recommendations = recommend_opportunities(user, 1000)  # Большой лимит
    
    # Фильтруем вакансии на которые есть активные отклики
    filtered_recommendations = [opp for opp in recommendations if opp.id not in active_application_ids]
    
    return filtered_recommendations  # Убираем лимит [:limit]


def get_similar_opportunities(opportunity_id, limit=5):
    """
    Похожие вакансии на основе тегов и компании
    """
    try:
        opportunity = Opportunity.objects.get(id=opportunity_id)
    except Opportunity.DoesNotExist:
        return Opportunity.objects.none()
    
    # Получаем теги текущей вакансии
    opportunity_tags = [tag.name for tag in opportunity.tags.all()]
    
    if not opportunity_tags:
        return Opportunity.objects.none()
    
    # Ищем похожие вакансии
    now = timezone.now()
    similar = (
        Opportunity.objects.filter(
            status=Opportunity.Status.APPROVED,
            is_closed_by_employer=False,
            tags__name__in=opportunity_tags,
            company__owner__is_active=True,  # Исключаем заблокированных работодателей
        )
        .filter(Q(scheduled_publish_at__isnull=True) | Q(scheduled_publish_at__lte=now))
        .exclude(id=opportunity_id)
    )
    
    # Учитываем тип и формат
    similar = similar.filter(
        Q(type=opportunity.type) | Q(format=opportunity.format)
    )
    
    similar = similar.annotate(
        matching_tags=Count('tags', filter=Q(tags__name__in=opportunity_tags))
    ).order_by('-matching_tags', '-created_at')
    
    return similar[:limit]
