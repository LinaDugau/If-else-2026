from django import forms

from .models import Company


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ("name", "description", "website", "city", "corporate_email", "inn", "verification_documents", "logo")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "class": "form-control"}),
            "verification_documents": forms.Textarea(attrs={"rows": 3, "placeholder": "Ссылки на документы через запятую", "class": "form-control"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "website": forms.URLInput(attrs={"class": "form-control"}),
            "city": forms.TextInput(attrs={"class": "form-control"}),
            "corporate_email": forms.EmailInput(attrs={"class": "form-control"}),
            "inn": forms.TextInput(attrs={"class": "form-control"}),
            "logo": forms.FileInput(attrs={"class": "form-control"}),
        }
