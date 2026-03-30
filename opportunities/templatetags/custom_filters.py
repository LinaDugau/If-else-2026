from django import template

register = template.Library()

@register.filter
def split_string(value, arg):
    """Разделяет строку по указанному разделителю"""
    if value:
        return value.split(arg)
    return []


@register.filter
def trim(value):
    """Удаляет пробелы в начале и конце строки"""
    if value:
        return value.strip()
    return value


@register.filter
def get_item(mapping, key):
    if mapping is None:
        return None
    try:
        return mapping.get(key)
    except AttributeError:
        return None
