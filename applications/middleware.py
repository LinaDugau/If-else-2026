from django.utils.deprecation import MiddlewareMixin
from django.contrib import messages
from django.contrib.messages import constants as messages


class NotificationMiddleware(MiddlewareMixin):
    """Middleware для показа уведомлений студентам"""
    
    def process_response(self, request, response):
        # Проверяем есть ли уведомления для текущего пользователя
        if hasattr(request, 'user') and request.user.is_authenticated and request.user.role == 'student':
            user_id = request.user.id
            
            # Получаем все уведомления об отклонениях
            from django.contrib.sessions.models import Session
            notifications = []
            
            # Ищем все сессии с уведомлениями об отклонениях
            sessions = Session.objects.filter(
                session_key__startswith=f'rejection_notification_{user_id}_'
            )
            
            for session in sessions:
                try:
                    session_data = session.get_decoded()
                    for key, data in session_data.items():
                        if key.startswith('rejection_') and isinstance(data, dict):
                            notifications.append(data)
                            # Удаляем показанное уведомление
                            del session_data[key]
                            session.session_data = session_data
                            session.save()
                except:
                    # Если не удалось декодировать, пропускаем
                    continue
            
            # Показываем уведомления
            for notification in notifications:
                messages.add_message(
                    request,
                    messages.WARNING,
                    notification['message'],
                    extra_tags=f'user_{user_id}',
                    fail_silently=True
                )
        
        return response
