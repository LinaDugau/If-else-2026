from django.shortcuts import redirect
from django.contrib import messages
from django.http import HttpResponseForbidden


class CompanyVerificationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        # Проверяем если это 403 Forbidden и связан с верификацией компании
        if (response.status_code == 403 and 
            hasattr(response, 'content') and 
            'Доступно только после верификации компании' in response.content.decode('utf-8')):
            
            # Добавляем сообщение для пользователя
            messages.error(request, 
                'Доступно только после верификации компании. '
                'Пожалуйста, пройдите верификацию в вашем кабинете.'
            )
            
            # Перенаправляем в кабинет работодателя
            if request.user.is_authenticated and request.user.role == 'employer':
                return redirect('/employer/dashboard/')
        
        return response
