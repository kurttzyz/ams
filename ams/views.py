"""
AMS views — deliberately registry-driven instead of one view class per model.

WHY: with 12+ models (and more likely to be added later — new activity/
collection/charge types are lookup *rows*, but the entry models themselves
may also grow), writing ListView/CreateView/UpdateView/DeleteView x N is a
lot of near-duplicate code to maintain. Instead, MODEL_REGISTRY maps a URL
slug to a model, and four generic views + modelform_factory handle CRUD for
anything in the registry. Add a model to the registry -> it immediately gets
working list/add/edit/delete pages and a nav entry (via context_processors.py)
with zero new view or template code.

No admin.py by design — this *is* the data-entry interface, styled with the
corporate theme instead of the default Django admin look.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.forms import modelform_factory
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django import forms
from .models import *
from django.core.paginator import Paginator
from .models import AccountsOfficer
from django.db.models import Sum, Count


# slug -> {model, label, group}
# `group` controls which nav dropdown (and dashboard section) the model
# appears under. Add a new model here to wire it into nav + dashboard + CRUD
# all at once.
MODEL_REGISTRY = {
    "officers": {"model": AccountsOfficer, "label": "Accounts Officers", "group": "Setup"},
    "activity-types": {"model": ActivityType, "label": "Activity Types", "group": "Setup"},
    "collection-types": {"model": CollectionType, "label": "Collection Types", "group": "Setup"},
    "charge-types": {"model": ChargeType, "label": "Charge Types", "group": "Setup"},
    "targets": {"model": Target, "label": "Targets", "group": "Setup"},

    "activities": {"model": ActivityEntry, "label": "Activity Entries", "group": "Data Entry"},
    "coverage": {"model": CoverageEntry, "label": "Coverage Entries", "group": "Data Entry"},
    "collections": {"model": CollectionEntry, "label": "Collection Entries", "group": "Data Entry"},
    "delinquency": {"model": DelinquencyEntry, "label": "Delinquency Entries", "group": "Data Entry"},
  
}

# Fields to hide from the auto-generated list table (still editable via the form).
LIST_EXCLUDE = {"id"}

# Set to True (and uncomment @login_required below) once you've decided on
# an auth strategy. Left open for now since no admin/auth was requested.
REQUIRE_LOGIN = False


def _get_entry(model_slug):
    entry = MODEL_REGISTRY.get(model_slug)
    if not entry:
        raise Http404(f"Unknown model section '{model_slug}'")
    return entry


def home(request):
    groups = {}
    for slug, entry in MODEL_REGISTRY.items():
        groups.setdefault(entry["group"], []).append({
            "slug": slug,
            "label": entry["label"],
            "count": entry["model"].objects.count(),
        })
    return render(request, "ams/home.html", {"groups": groups})




def object_list(request, model_slug):
    entry = _get_entry(model_slug)
    model = entry["model"]

    field_names = [f.name for f in model._meta.fields if f.name != "id"]

    qs = model.objects.all()

    # Filter by officer, if the model has an officer FK
    has_officer_field = any(f.name == "officer" for f in model._meta.fields)
    selected_officer_id = request.GET.get("officer", "")
    if has_officer_field and selected_officer_id:
        qs = qs.filter(officer_id=selected_officer_id)

    paginator = Paginator(qs, 20)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    rows = []
    for obj in page_obj:
        row = [getattr(obj, name) for name in field_names]
        row.append(obj.pk)  # last item = pk, used by {{ row|last }} in template
        rows.append(row)

    return render(request, "ams/object_list.html", {
        "entry": entry,
        "model_slug": model_slug,
        "field_names": field_names,
        "rows": rows,
        "page_obj": page_obj,
        "has_officer_field": has_officer_field,
        "officers": AccountsOfficer.objects.filter(is_active=True) if has_officer_field else None,
        "selected_officer_id": selected_officer_id,
    })



from decimal import Decimal, InvalidOperation
from django.db import transaction
from .models import (
    ChargeType, DelinquencyEntry, ActivityType, ActivityEntry,
    CollectionType, CollectionEntry, AccountsOfficer, Month,
)


def object_form(request, model_slug, pk=None):
    entry = _get_entry(model_slug)
    model = entry["model"]

    if model is DelinquencyEntry:
        return delinquency_form(request, entry, model_slug, pk)
    if model is ActivityEntry:
        return activity_form(request, entry, model_slug, pk)
    if model is CollectionEntry:
        return collection_form(request, entry, model_slug, pk)

    # --- unchanged generic path for every other model ---
    instance = get_object_or_404(model, pk=pk) if pk else None
    Form = modelform_factory(model, fields="__all__")

    if request.method == "POST":
        form = Form(request.POST, instance=instance)
        if form.is_valid():
            form.save()
            messages.success(request, f"{entry['label']} saved.")
            return redirect("ams:object_list", model_slug=model_slug)
    else:
        form = Form(instance=instance)

    return render(request, "ams/object_form.html", {
        "entry": entry,
        "model_slug": model_slug,
        "form": form,
        "instance": instance,
    })

def collection_form(request, entry, model_slug, pk=None):
    """
    One form = officer + year + month + a record_count and amount input for
    every active CollectionType. Leave record_count blank for types where it
    doesn't apply (e.g. SEVM_CC) — stored as null, same as the model allows.
    """
    instance = get_object_or_404(CollectionEntry, pk=pk) if pk else None
    officer = instance.officer if instance else None
    year = instance.year if instance else 2026
    month = instance.month if instance else None

    collection_types = CollectionType.objects.filter(is_active=True)

    if request.method == "POST":
        officer = get_object_or_404(AccountsOfficer, pk=request.POST.get("officer"))
        year = request.POST.get("year")
        month = request.POST.get("month")

        with transaction.atomic():
            for ct in collection_types:
                raw_amount = request.POST.get(f"collection_amount_{ct.id}", "").strip()
                raw_count = request.POST.get(f"collection_count_{ct.id}", "").strip()

                try:
                    amount = Decimal(raw_amount) if raw_amount else Decimal("0")
                except InvalidOperation:
                    amount = Decimal("0")

                record_count = None
                if raw_count:
                    try:
                        record_count = int(raw_count)
                    except ValueError:
                        record_count = None

                CollectionEntry.objects.update_or_create(
                    officer=officer, collection_type=ct, year=year, month=month,
                    defaults={"amount": amount, "record_count": record_count},
                )

        messages.success(request, "Collection entry saved.")
        return redirect("ams:object_list", model_slug=model_slug)

    existing = {}
    if officer and month:
        existing = {
            e.collection_type_id: e
            for e in CollectionEntry.objects.filter(officer=officer, year=year, month=month)
        }
    collection_rows = [(ct, existing.get(ct.id)) for ct in collection_types]

    return render(request, "ams/collection_form.html", {
        "entry": entry, "model_slug": model_slug, "instance": instance,
        "officers": AccountsOfficer.objects.filter(is_active=True),
        "months": Month.choices,
        "selected_officer": officer, "selected_year": year, "selected_month": month,
        "collection_rows": collection_rows,
    })

def delinquency_form(request, entry, model_slug, pk=None):
    """One form = officer + year + month + an amount input per active ChargeType."""
    instance = get_object_or_404(DelinquencyEntry, pk=pk) if pk else None
    officer = instance.officer if instance else None
    year = instance.year if instance else 2026
    month = instance.month if instance else None

    charge_types = ChargeType.objects.filter(is_active=True)

    if request.method == "POST":
        officer = get_object_or_404(AccountsOfficer, pk=request.POST.get("officer"))
        year = request.POST.get("year")
        month = request.POST.get("month")

        with transaction.atomic():
            for ct in charge_types:
                raw = request.POST.get(f"charge_amount_{ct.id}", "").strip()
                try:
                    amount = Decimal(raw) if raw else Decimal("0")
                except InvalidOperation:
                    amount = Decimal("0")

                DelinquencyEntry.objects.update_or_create(
                    officer=officer, charge_type=ct, year=year, month=month,
                    defaults={"amount": amount},
                )

        messages.success(request, "Delinquency entry saved.")
        return redirect("ams:object_list", model_slug=model_slug)

    existing_amounts = {}
    if officer and month:
        existing_amounts = {
            e.charge_type_id: e.amount
            for e in DelinquencyEntry.objects.filter(officer=officer, year=year, month=month)
        }
    charge_rows = [(ct, existing_amounts.get(ct.id)) for ct in charge_types]

    return render(request, "ams/delinquency_form.html", {
        "entry": entry, "model_slug": model_slug, "instance": instance,
        "officers": AccountsOfficer.objects.filter(is_active=True),
        "months": Month.choices,
        "selected_officer": officer, "selected_year": year, "selected_month": month,
        "charge_rows": charge_rows,
    })


def activity_form(request, entry, model_slug, pk=None):
    """One form = officer + year + month + a count input per active ActivityType."""
    instance = get_object_or_404(ActivityEntry, pk=pk) if pk else None
    officer = instance.officer if instance else None
    year = instance.year if instance else 2026
    month = instance.month if instance else None

    activity_types = ActivityType.objects.filter(is_active=True)

    if request.method == "POST":
        officer = get_object_or_404(AccountsOfficer, pk=request.POST.get("officer"))
        year = request.POST.get("year")
        month = request.POST.get("month")

        with transaction.atomic():
            for at in activity_types:
                raw = request.POST.get(f"activity_count_{at.id}", "").strip()
                try:
                    count = int(raw) if raw else 0
                except ValueError:
                    count = 0

                ActivityEntry.objects.update_or_create(
                    officer=officer, activity_type=at, year=year, month=month,
                    defaults={"count": count},
                )

        messages.success(request, "Activity entry saved.")
        return redirect("ams:object_list", model_slug=model_slug)

    existing_counts = {}
    if officer and month:
        existing_counts = {
            e.activity_type_id: e.count
            for e in ActivityEntry.objects.filter(officer=officer, year=year, month=month)
        }
    activity_rows = [(at, existing_counts.get(at.id)) for at in activity_types]

    return render(request, "ams/activity_form.html", {
        "entry": entry, "model_slug": model_slug, "instance": instance,
        "officers": AccountsOfficer.objects.filter(is_active=True),
        "months": Month.choices,
        "selected_officer": officer, "selected_year": year, "selected_month": month,
        "activity_rows": activity_rows,
    })


def delinquency_form(request, entry, model_slug, pk=None):
    """
    One form = officer + year + month + an amount input for every active
    ChargeType (Principal, Penalty, Interest, ...). Saving fans out into one
    DelinquencyEntry row per charge type via update_or_create.
    """
    instance = get_object_or_404(DelinquencyEntry, pk=pk) if pk else None
    officer = instance.officer if instance else None
    year = instance.year if instance else 2026
    month = instance.month if instance else None

    charge_types = ChargeType.objects.filter(is_active=True)

    if request.method == "POST":
        officer = get_object_or_404(AccountsOfficer, pk=request.POST.get("officer"))
        year = request.POST.get("year")
        month = request.POST.get("month")

        with transaction.atomic():
            for ct in charge_types:
                raw = request.POST.get(f"charge_amount_{ct.id}", "").strip()
                try:
                    amount = Decimal(raw) if raw else Decimal("0")
                except InvalidOperation:
                    amount = Decimal("0")

                DelinquencyEntry.objects.update_or_create(
                    officer=officer, charge_type=ct, year=year, month=month,
                    defaults={"amount": amount},
                )

        messages.success(request, "Delinquency entry saved.")
        return redirect("ams:object_list", model_slug=model_slug)

    existing_amounts = {}
    if officer and month:
        existing_amounts = {
            e.charge_type_id: e.amount
            for e in DelinquencyEntry.objects.filter(officer=officer, year=year, month=month)
        }

    charge_rows = [(ct, existing_amounts.get(ct.id)) for ct in charge_types]

    return render(request, "ams/delinquency_form.html", {
        "entry": entry,
        "model_slug": model_slug,
        "instance": instance,
        "officers": AccountsOfficer.objects.filter(is_active=True),
        "months": Month.choices,
        "selected_officer": officer,
        "selected_year": year,
        "selected_month": month,
        "charge_rows": charge_rows,
    })

def object_delete(request, model_slug, pk):
    entry = _get_entry(model_slug)
    model = entry["model"]
    instance = get_object_or_404(model, pk=pk)

    if request.method == "POST":
        instance.delete()
        messages.success(request, f"{entry['label']} deleted.")
        return redirect("ams:object_list", model_slug=model_slug)

    return render(request, "ams/object_confirm_delete.html", {
        "entry": entry,
        "model_slug": model_slug,
        "instance": instance,
    })





def _monthly_series(qs, value_field, year):
    """12-item list, one total per month (Jan..Dec), 0 where no data."""
    data = {
        row["month"]: row["total"]
        for row in qs.filter(year=year).values("month").annotate(total=Sum(value_field))
    }
    return [float(data.get(m) or 0) for m in range(1, 13)]


def _type_breakdown(qs, type_field, value_field, year):
    """(labels, values) grouped by a related LookupType's label, highest first."""
    rows = (
        qs.filter(year=year)
        .values(f"{type_field}__label")
        .annotate(total=Sum(value_field))
        .order_by("-total")
    )
    labels = [r[f"{type_field}__label"] for r in rows]
    values = [float(r["total"] or 0) for r in rows]
    return labels, values


def reports_overview(request):
    year = int(request.GET.get("year", 2026))
    officers = AccountsOfficer.objects.filter(is_active=True)

    coverage_qs = CoverageEntry.objects.filter(year=year)
    coverage_monthly = _monthly_series(coverage_qs, "actual", year)
    coverage_target_total = float(
        Target.objects.filter(domain=Target.Domain.COVERAGE, year=year)
        .aggregate(t=Sum("annual_target"))["t"] or 0
    )

    collection_qs = CollectionEntry.objects.filter(year=year)
    collection_monthly = _monthly_series(collection_qs, "amount", year)
    collection_target_total = float(
        Target.objects.filter(domain=Target.Domain.COLLECTION, year=year)
        .aggregate(t=Sum("annual_target"))["t"] or 0
    )
    collection_type_labels, collection_type_values = _type_breakdown(
        collection_qs, "collection_type", "amount", year
    )

    delinquency_qs = DelinquencyEntry.objects.filter(year=year)
    delinquency_monthly = _monthly_series(delinquency_qs, "amount", year)
    charge_type_labels, charge_type_values = _type_breakdown(
        delinquency_qs, "charge_type", "amount", year
    )

    activity_qs = ActivityEntry.objects.filter(year=year)
    activity_type_labels, activity_type_values = _type_breakdown(
        activity_qs, "activity_type", "count", year
    )

    officer_rows = []
    for o in officers:
        officer_rows.append({
            "officer": o,
            "coverage": CoverageEntry.objects.filter(officer=o, year=year).aggregate(t=Sum("actual"))["t"] or 0,
            "collection": CollectionEntry.objects.filter(officer=o, year=year).aggregate(t=Sum("amount"))["t"] or 0,
            "delinquency": DelinquencyEntry.objects.filter(officer=o, year=year).aggregate(t=Sum("amount"))["t"] or 0,
            "activities": ActivityEntry.objects.filter(officer=o, year=year).aggregate(t=Sum("count"))["t"] or 0,
        })

    moa_map = {"NONE": "No MOA", "OLD": "Old MOA", "NEW": "New MOA"}
    moa_counts = Institution.objects.values("moa_status").annotate(c=Count("id"))
    moa_labels = [moa_map.get(r["moa_status"], r["moa_status"]) for r in moa_counts]
    moa_values = [r["c"] for r in moa_counts]

    return render(request, "ams/reports_overview.html", {
        "year": year,
        "years": range(2024, 2028),
        "months": [Month(m).label for m in range(1, 13)],
        "coverage_monthly": coverage_monthly,
        "coverage_total": sum(coverage_monthly),
        "coverage_target_total": coverage_target_total,
        "collection_monthly": collection_monthly,
        "collection_total": sum(collection_monthly),
        "collection_target_total": collection_target_total,
        "collection_type_labels": collection_type_labels,
        "collection_type_values": collection_type_values,
        "delinquency_monthly": delinquency_monthly,
        "delinquency_total": sum(delinquency_monthly),
        "charge_type_labels": charge_type_labels,
        "charge_type_values": charge_type_values,
        "activity_type_labels": activity_type_labels,
        "activity_type_values": activity_type_values,
        "activity_total": sum(activity_type_values),
        "officer_rows": officer_rows,
        "moa_labels": moa_labels,
        "moa_values": moa_values,
        "critical_count": Institution.objects.filter(is_critical_area=True).count(),
        "total_institutions": Institution.objects.count(),
    })


from .analysis import analyze_performance, gauge_percent


def reports_officer(request, officer_pk):
    officer = get_object_or_404(AccountsOfficer, pk=officer_pk)
    year = int(request.GET.get("year", 2026))

    coverage_qs = CoverageEntry.objects.filter(officer=officer, year=year)
    coverage_monthly = _monthly_series(coverage_qs, "actual", year)
    coverage_total = sum(coverage_monthly)
    coverage_target = Target.objects.filter(officer=officer, domain=Target.Domain.COVERAGE, year=year).first()
    coverage_target_val = float(coverage_target.annual_target) if coverage_target else None

    collection_qs = CollectionEntry.objects.filter(officer=officer, year=year)
    collection_monthly = _monthly_series(collection_qs, "amount", year)
    collection_total = sum(collection_monthly)
    collection_target = Target.objects.filter(officer=officer, domain=Target.Domain.COLLECTION, year=year).first()
    collection_target_val = float(collection_target.annual_target) if collection_target else None
    collection_type_labels, collection_type_values = _type_breakdown(collection_qs, "collection_type", "amount", year)

    delinquency_qs = DelinquencyEntry.objects.filter(officer=officer, year=year)
    delinquency_monthly = _monthly_series(delinquency_qs, "amount", year)
    delinquency_total = sum(delinquency_monthly)
    delinquency_target = Target.objects.filter(officer=officer, domain=Target.Domain.DELINQUENCY, year=year).first()
    delinquency_target_val = float(delinquency_target.annual_target) if delinquency_target else None
    charge_type_labels, charge_type_values = _type_breakdown(delinquency_qs, "charge_type", "amount", year)

    activity_qs = ActivityEntry.objects.filter(officer=officer, year=year)
    activity_type_labels, activity_type_values = _type_breakdown(activity_qs, "activity_type", "count", year)
    activity_total = sum(activity_type_values)

    # --- prior year, for trend direction ---
    prior_coverage = CoverageEntry.objects.filter(officer=officer, year=year - 1).aggregate(t=Sum("actual"))["t"] or 0
    prior_collection = CollectionEntry.objects.filter(officer=officer, year=year - 1).aggregate(t=Sum("amount"))["t"] or 0
    prior_delinquency = DelinquencyEntry.objects.filter(officer=officer, year=year - 1).aggregate(t=Sum("amount"))["t"] or 0

    # --- peer values, for ranking ---
    all_officers = AccountsOfficer.objects.filter(is_active=True)
    peer_collection = [
        float(CollectionEntry.objects.filter(officer=o, year=year).aggregate(t=Sum("amount"))["t"] or 0)
        for o in all_officers if o.pk != officer.pk
    ]
    peer_delinquency = [
        float(DelinquencyEntry.objects.filter(officer=o, year=year).aggregate(t=Sum("amount"))["t"] or 0)
        for o in all_officers if o.pk != officer.pk
    ]
    peer_coverage = [
        float(CoverageEntry.objects.filter(officer=o, year=year).aggregate(t=Sum("actual"))["t"] or 0)
        for o in all_officers if o.pk != officer.pk
    ]

    coverage_analysis = analyze_performance(
        actual=coverage_total, target=coverage_target_val,
        prior_actual=float(prior_coverage), peer_values=peer_coverage, higher_is_better=True,
    )
    collection_analysis = analyze_performance(
        actual=collection_total, target=collection_target_val,
        prior_actual=float(prior_collection), peer_values=peer_collection, higher_is_better=True,
    )
    delinquency_analysis = analyze_performance(
        actual=delinquency_total, target=delinquency_target_val,
        prior_actual=float(prior_delinquency), peer_values=peer_delinquency, higher_is_better=False,
    )
    activity_analysis = analyze_performance(
        actual=activity_total, target=None, higher_is_better=True,
    )

    return render(request, "ams/reports_officer.html", {
        "officer": officer,
        "year": year,
        "years": range(2024, 2028),
        "months": [Month(m).label for m in range(1, 13)],

        "coverage_monthly": coverage_monthly, "coverage_total": coverage_total,
        "coverage_target": coverage_target, "coverage_analysis": coverage_analysis,
        "coverage_gauge": gauge_percent(coverage_total, coverage_target_val),

        "collection_monthly": collection_monthly, "collection_total": collection_total,
        "collection_target": collection_target, "collection_analysis": collection_analysis,
        "collection_gauge": gauge_percent(collection_total, collection_target_val),
        "collection_type_labels": collection_type_labels, "collection_type_values": collection_type_values,

        "delinquency_monthly": delinquency_monthly, "delinquency_total": delinquency_total,
        "delinquency_target": delinquency_target, "delinquency_analysis": delinquency_analysis,
        "delinquency_gauge": gauge_percent(delinquency_total, delinquency_target_val),
        "charge_type_labels": charge_type_labels, "charge_type_values": charge_type_values,

        "activity_type_labels": activity_type_labels, "activity_type_values": activity_type_values,
        "activity_total": activity_total, "activity_analysis": activity_analysis,

        "institutions": Institution.objects.filter(officer=officer),
    })

from .models import Institution, InstitutionType, Province
from django.db.models import Count


def kasssanga_report(request):
    province_filter = request.GET.get("province", "")
    type_filter = request.GET.get("type", "")
    critical_filter = request.GET.get("critical", "")

    qs = Institution.objects.select_related("institution_type", "province")
    if province_filter:
        qs = qs.filter(province__label=province_filter)
    if type_filter:
        qs = qs.filter(institution_type__label=type_filter)
    if critical_filter == "critical":
        qs = qs.filter(is_critical_area=True)
    elif critical_filter == "noncritical":
        qs = qs.filter(is_critical_area=False)

    total = Institution.objects.count()
    critical_count = Institution.objects.filter(is_critical_area=True).count()
    moa_count = Institution.objects.exclude(moa_status="NONE").count()

    # --- Type x Province breakdown, for the stacked bar chart ---
    provinces = list(Province.objects.values_list("label", flat=True))
    types = list(InstitutionType.objects.values_list("label", flat=True))
    type_province_datasets = []
    colors = ["#2563eb", "#f59e0b", "#16a34a", "#a855f7", "#0ea5e9"]
    for idx, t in enumerate(types):
        type_province_datasets.append({
            "label": t,
            "data": [
                Institution.objects.filter(institution_type__label=t, province__label=p).count()
                for p in provinces
            ],
            "backgroundColor": colors[idx % len(colors)],
        })

    moa_labels = ["No MOA", "Old MOA", "New MOA"]
    moa_values = [
        Institution.objects.filter(moa_status="NONE").count(),
        Institution.objects.filter(moa_status="OLD").count(),
        Institution.objects.filter(moa_status="NEW").count(),
    ]

    # --- Simple narrative analysis, same spirit as the officer performance verdicts ---
    critical_pct = (critical_count / total * 100) if total else 0
    moa_pct = (moa_count / total * 100) if total else 0
    if critical_pct >= 50:
        coverage_note = f"Over half of tracked institutions ({critical_pct:.0f}%) are in critical areas — coverage in this branch is significantly constrained by safety concerns."
        coverage_tag = "negative"
    elif critical_pct >= 25:
        coverage_note = f"{critical_pct:.0f}% of institutions are in critical areas — a meaningful portion of coverage is currently restricted."
        coverage_tag = "neutral"
    else:
        coverage_note = f"Only {critical_pct:.0f}% of institutions are in critical areas — most of the branch's coverage area remains accessible."
        coverage_tag = "positive"

    moa_note = f"{moa_pct:.0f}% of institutions have an active MOA on file."
    moa_tag = "positive" if moa_pct >= 50 else "neutral" if moa_pct >= 25 else "negative"

    return render(request, "ams/kasssanga_report.html", {
        "institutions": qs.order_by("province__label", "institution_type__label", "name"),
        "provinces": provinces,
        "types": types,
        "province_filter": province_filter,
        "type_filter": type_filter,
        "critical_filter": critical_filter,
        "total": total,
        "critical_count": critical_count,
        "noncritical_count": total - critical_count,
        "moa_count": moa_count,
        "type_province_datasets": type_province_datasets,
        "moa_labels": moa_labels,
        "moa_values": moa_values,
        "coverage_note": coverage_note,
        "coverage_tag": coverage_tag,
        "moa_note": moa_note,
        "moa_tag": moa_tag,
    })

if REQUIRE_LOGIN:
    home = login_required(home)
    object_list = login_required(object_list)
    object_form = login_required(object_form)
    object_delete = login_required(object_delete)
