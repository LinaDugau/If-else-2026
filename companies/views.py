from django.contrib import messages as django_messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CompanyForm
from .models import Company, CompanyVerificationFile
from opportunities.models import Opportunity


def _require_employer(request):
    if not request.user.is_authenticated:
        return False
    return getattr(request.user, "role", None) == "employer"


@login_required
def employer_dashboard(request):
    if not _require_employer(request):
        return HttpResponseForbidden("Only employer can access this page")

    company, _created = Company.objects.get_or_create(
        owner=request.user,
        defaults={"name": request.user.username},
    )
    company = Company.objects.prefetch_related("verification_files").get(pk=company.pk)

    if request.method == "POST":
        form = CompanyForm(request.POST, request.FILES, instance=company)
        if form.is_valid():
            form.save()
            uploaded = 0
            for f in request.FILES.getlist("verification_pdfs"):
                if not f or not getattr(f, "name", ""):
                    continue
                if not f.name.lower().endswith(".pdf"):
                    django_messages.error(
                        request,
                        f"Файл «{f.name}» пропущен: допускаются только PDF.",
                    )
                    continue
                CompanyVerificationFile.objects.create(company=company, file=f)
                uploaded += 1
            if uploaded:
                django_messages.success(
                    request,
                    f"Загружено файлов: {uploaded}.",
                )
            return redirect("employer_dashboard")
    else:
        form = CompanyForm(instance=company)

    opportunities = list(
        Opportunity.objects.filter(company=company).order_by("-created_at")[:200]
    )

    return render(
        request,
        "companies/employer_dashboard.html",
        {
            "company": company,
            "form": form,
            "opportunities": opportunities,
            "can_manage_opportunities": company.verified,
        },
    )


@login_required
@require_POST
def request_verification(request):
    if not _require_employer(request):
        return HttpResponseForbidden("Only employer can access this page")

    company = get_object_or_404(Company, owner=request.user)
    if not company.verified:
        company.verification_requested = True
        company.save(update_fields=["verification_requested"])

    return redirect("/employer/dashboard/")


@login_required
@require_POST
def delete_verification_file(request, file_id: int):
    if not _require_employer(request):
        return HttpResponseForbidden("Only employer can access this page")

    vf = get_object_or_404(CompanyVerificationFile, id=file_id)
    if vf.company.owner_id != request.user.id:
        return HttpResponseForbidden()

    vf.file.delete(save=False)
    vf.delete()
    django_messages.success(request, "Файл удалён.")
    return redirect("employer_dashboard")
