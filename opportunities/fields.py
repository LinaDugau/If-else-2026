from django import forms
from django.db import models

class CommaSeparatedCharField(models.CharField):
    def __init__(self, *args, **kwargs):
        self.delimiter = kwargs.pop('delimiter', ',')
        # Устанавливаем max_length по умолчанию если не указан
        if 'max_length' not in kwargs:
            kwargs['max_length'] = 500
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        if value is None:
            return ''
        # Разделяем по запятым и удаляем пустые элементы
        skills = [skill.strip() for skill in value.split(self.delimiter) if skill.strip()]
        return self.delimiter.join(skills)

    def get_prep_value(self, value):
        if value is None:
            return ''
        return value

    def formfield(self, **kwargs):
        kwargs.setdefault('widget', forms.Textarea)
        return super().formfield(**kwargs)
