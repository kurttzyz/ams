"""
AMS (Accounts Management System) — models
Django app: ams / DB: SQLite

DESIGN GOAL: SCALABILITY
Instead of hardcoding every activity/collection/charge type as its own model
field (which means a code change + migration every time ops adds a new type),
"what kind of thing this is" lives in small lookup tables that can be extended
from the Django admin with zero code changes:

  ActivityType     e.g. BL, SOA, WL, IPLAN, PO, WC, RACE, SOW, MOAS, CAD, Others
  CollectionType   e.g. ER_CC, SEVM_CC
  ChargeType       e.g. PRINCIPAL, PENALTY, INTEREST
  InstitutionType  e.g. LGU, NGA, SUC
  Province         e.g. Lanao del Norte, Lanao del Sur

Actual data entry ("needs input") happens in generic Entry models that point
at officer + type + year + month + value. Add a new activity type next year?
Just add a row to ActivityType in admin — no migration, no new column, and it
immediately shows up as an option everywhere activities are logged.

Targets (monthly_target / annual_target) used to be duplicated on every single
monthly row. They're now ONE Target row per officer/year/domain, since the
target doesn't actually change month to month.
"""

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


# ---------------------------------------------------------------------------
# Shared building blocks
# ---------------------------------------------------------------------------

class Month(models.IntegerChoices):
    JANUARY = 1, "January"
    FEBRUARY = 2, "February"
    MARCH = 3, "March"
    APRIL = 4, "April"
    MAY = 5, "May"
    JUNE = 6, "June"
    JULY = 7, "July"
    AUGUST = 8, "August"
    SEPTEMBER = 9, "September"
    OCTOBER = 10, "October"
    NOVEMBER = 11, "November"
    DECEMBER = 12, "December"


class AccountsOfficer(models.Model):
    """AO tab"""
    employee_id = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Accounts Officer"

    def __str__(self):
        return f"{self.name} ({self.employee_id})"


class LookupType(models.Model):
    """
    Abstract base for any "kind of thing" that ops may need to add later
    without a code change: a short code, a display label, an optional order
    for how it appears in forms/reports, and an active flag so old types can
    be retired without deleting historical data that references them.
    """
    code = models.SlugField(max_length=30, unique=True, help_text="Short stable key, e.g. BL, ER_CC")
    label = models.CharField(max_length=100, help_text="Human-readable name shown in forms/reports")
    description = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True
        ordering = ["sort_order", "label"]

    def __str__(self):
        return self.label


class MonthlyEntryBase(models.Model):
    """Shared fields for any 'one row per officer per month' input record."""
    officer = models.ForeignKey(
        AccountsOfficer, on_delete=models.CASCADE, related_name="%(class)s_set"
    )
    year = models.PositiveIntegerField(default=2026)
    month = models.PositiveSmallIntegerField(
        choices=Month.choices, validators=[MinValueValidator(1), MaxValueValidator(12)]
    )

    class Meta:
        abstract = True
        ordering = ["-year", "month", "officer"]


# ---------------------------------------------------------------------------
# Targets — one row per officer/year/domain instead of duplicated every month
# ---------------------------------------------------------------------------

class Target(models.Model):
    """
    Replaces the monthly_target/annual_target columns that used to be repeated
    on every single monthly row across Coverage, Collection and Delinquency.
    One row per officer, per year, per domain.
    """

    class Domain(models.TextChoices):
        COVERAGE = "COVERAGE", "Coverage"
        COLLECTION = "COLLECTION", "Current Collection"
        DELINQUENCY = "DELINQUENCY", "Delinquent Collection"

    officer = models.ForeignKey(AccountsOfficer, on_delete=models.CASCADE, related_name="targets")
    domain = models.CharField(max_length=20, choices=Domain.choices)
    year = models.PositiveIntegerField(default=2026)
    monthly_target = models.DecimalField(max_digits=14, decimal_places=2)
    annual_target = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        unique_together = ("officer", "domain", "year")
        ordering = ["-year", "domain", "officer"]

    def __str__(self):
        return f"{self.officer} {self.domain} target {self.year}"


# ---------------------------------------------------------------------------
# AO Activities — dynamic activity types
# ---------------------------------------------------------------------------

class ActivityType(LookupType):
    """
    Kinds of collection actions an officer can log, e.g.:
    BL (Billing Letters), SOA (Statement of Account), WL (Referred to Legal),
    IPLAN (Installment Plan), PO (Prosecutor's Office), WC (With Court),
    RACE (Run After Contribution Evaders), SOW (Service On Wheels),
    MOAS (Membership & Operations Accounting Section), CAD (Contributions
    Accounting Department), Others.

    Add a new activity type later (e.g. a new legal remedy) by adding a row
    here — no migration needed.
    """
    class Meta(LookupType.Meta):
        verbose_name = "Activity Type"


class ActivityEntry(MonthlyEntryBase):
    """AO Activities tab — count of a given activity type by an officer in a month."""
    activity_type = models.ForeignKey(ActivityType, on_delete=models.PROTECT, related_name="entries")
    count = models.PositiveIntegerField(default=0)

    class Meta(MonthlyEntryBase.Meta):
        unique_together = ("officer", "activity_type", "year", "month")
        verbose_name = "Activity Entry"
        verbose_name_plural = "Activity Entries"

    def __str__(self):
        return f"{self.officer} {self.activity_type} {self.year}-{self.month:02d}: {self.count}"


# ---------------------------------------------------------------------------
# 2026 Coverage
# ---------------------------------------------------------------------------

class CoverageEntry(MonthlyEntryBase):
    """
    2026 Coverage tab — count of accounts/establishments covered in a month.
    Target lives in Target (domain=COVERAGE) rather than duplicated here.
    """
    actual = models.PositiveIntegerField(default=0)

    class Meta(MonthlyEntryBase.Meta):
        unique_together = ("officer", "year", "month")
        verbose_name = "Coverage Entry"
        verbose_name_plural = "Coverage Entries"

    def __str__(self):
        return f"{self.officer} coverage {self.year}-{self.month:02d}"


# ---------------------------------------------------------------------------
# 2026 Current Collection — dynamic collection types
# ---------------------------------------------------------------------------

class CollectionType(LookupType):
    """
    Kinds of collection recorded, e.g. ER_CC (Employer records), SEVM_CC
    (Self-Employed/Voluntary/Household Help/OFW members). Add a new
    contribution channel later by adding a row here.
    """
    class Meta(LookupType.Meta):
        verbose_name = "Collection Type"


class CollectionEntry(MonthlyEntryBase):
    """
    2026 Current Collection tab — one row per officer/month/collection type.
    `record_count` covers metrics like "#ER CC" (only meaningful for some
    types, e.g. ER_CC); leave null where the type has no count, like SEVM_CC.
    Total Collection for a month = sum of `amount` across all types for that
    officer/year/month (compute via aggregate, no need to store separately).
    """
    collection_type = models.ForeignKey(CollectionType, on_delete=models.PROTECT, related_name="entries")
    record_count = models.PositiveIntegerField(null=True, blank=True, help_text="e.g. # ER records, if applicable")
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta(MonthlyEntryBase.Meta):
        unique_together = ("officer", "collection_type", "year", "month")
        verbose_name = "Collection Entry"
        verbose_name_plural = "Collection Entries"

    def __str__(self):
        return f"{self.officer} {self.collection_type} {self.year}-{self.month:02d}: {self.amount}"


# ---------------------------------------------------------------------------
# Delinquency — dynamic charge types
# ---------------------------------------------------------------------------

class ChargeType(LookupType):
    """
    Components of a delinquent collection, e.g. PRINCIPAL, PENALTY, INTEREST.
    Add a new charge component later (e.g. a surcharge) without a migration.
    """
    class Meta(LookupType.Meta):
        verbose_name = "Charge Type"


class DelinquencyEntry(MonthlyEntryBase):
    """
    Delinquency tab — one row per officer/month/charge type.
    Total for a month = sum of `amount` across all charge types for that
    officer/year/month (compute via aggregate).
    """
    charge_type = models.ForeignKey(ChargeType, on_delete=models.PROTECT, related_name="entries")
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta(MonthlyEntryBase.Meta):
        unique_together = ("officer", "charge_type", "year", "month")
        verbose_name = "Delinquency Entry"
        verbose_name_plural = "Delinquency Entries"

    def __str__(self):
        return f"{self.officer} {self.charge_type} {self.year}-{self.month:02d}: {self.amount}"


# ---------------------------------------------------------------------------
# KASSSANGA — institutions, with dynamic type/province lookups
# ---------------------------------------------------------------------------

class Province(LookupType):
    """e.g. Lanao del Norte, Lanao del Sur. Add a new coverage province later without a migration."""
    class Meta(LookupType.Meta):
        verbose_name = "Province"
        verbose_name_plural = "Provinces"


class InstitutionType(LookupType):
    """e.g. LGU, NGA, SUC. Add a new institution category later without a migration."""
    class Meta(LookupType.Meta):
        verbose_name = "Institution Type"


class Institution(models.Model):
    """
    KASSSANGA tab — registry of institutions covered per province, flagged as
    critical/non-critical area and by MOA (Memorandum of Agreement) status.
    """

    class MOAStatus(models.TextChoices):
        NONE = "NONE", "No MOA"
        OLD = "OLD", "Old MOA"
        NEW = "NEW", "New MOA"

    name = models.CharField(max_length=150)
    institution_type = models.ForeignKey(InstitutionType, on_delete=models.PROTECT, related_name="institutions")
    province = models.ForeignKey(Province, on_delete=models.PROTECT, related_name="institutions")
    is_critical_area = models.BooleanField(
        default=False, help_text="Critical areas are no longer covered due to safety concerns."
    )
    moa_status = models.CharField(max_length=4, choices=MOAStatus.choices, default=MOAStatus.NONE)
    officer = models.ForeignKey(
        AccountsOfficer, on_delete=models.SET_NULL, null=True, blank=True, related_name="institutions"
    )

    class Meta:
        ordering = ["province", "institution_type", "name"]
        verbose_name = "Institution"
        verbose_name_plural = "Institutions"

    def __str__(self):
        return f"{self.name} ({self.institution_type}, {self.province})"
