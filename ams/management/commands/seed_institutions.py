"""
Seed script for KASSSANGA institution data — mirrors EXACTLY the hardcoded
INSTITUTIONS array that was previously in kasssanga_report.html, so the
database ends up identical to what the static version displayed.

HOW TO RUN:
  1. Save this file as ams/management/commands/seed_institutions.py
     (create ams/management/ and ams/management/commands/, each with an
     empty __init__.py, if they don't exist yet)
  2. python manage.py seed_institutions

REVIEW FLAGS:
Entries marked review=True below are the same ones flagged in the original
hardcoded data — mostly NGA/SUC province and MOA assignments that were
reconstructed from a reflowed spreadsheet paste. The Institution model has
no review field, so this script prints a warning list at the end instead;
please check those specific rows via Edit on the KASSSANGA report page.
"""

from django.core.management.base import BaseCommand
from ams.models import Province, InstitutionType, Institution


# (name, type, province, critical, moa, review)
INSTITUTIONS = [
    # Lanao del Norte LGUs
    ("Iligan", "LGU", "Lanao del Norte", False, "NONE", False),
    ("Bacolod", "LGU", "Lanao del Norte", False, "NEW", False),
    ("Balo-i (Baloi)", "LGU", "Lanao del Norte", False, "NONE", False),
    ("Baroy", "LGU", "Lanao del Norte", False, "NONE", False),
    ("Kapatagan", "LGU", "Lanao del Norte", False, "OLD", False),
    ("Kauswagan", "LGU", "Lanao del Norte", False, "OLD", False),
    ("Kolambugan", "LGU", "Lanao del Norte", False, "OLD", False),
    ("Lala", "LGU", "Lanao del Norte", False, "NONE", False),
    ("Linamon", "LGU", "Lanao del Norte", False, "OLD", False),
    ("Magsaysay", "LGU", "Lanao del Norte", False, "NONE", False),
    ("Maigo", "LGU", "Lanao del Norte", False, "OLD", False),
    ("Matungao", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Munai", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Nunungan", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Pantao Ragat", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Pantar", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Poona Piagapo", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Salvador", "LGU", "Lanao del Norte", False, "OLD", False),
    ("Sapad", "LGU", "Lanao del Norte", False, "NONE", False),
    ("Sultan Naga Dimaporo", "LGU", "Lanao del Norte", False, "NONE", False),
    ("Tagoloan", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Tangcal", "LGU", "Lanao del Norte", True, "NONE", False),
    ("Tubod", "LGU", "Lanao del Norte", False, "OLD", False),
    ("Provincial Govt of Lanao del Norte", "LGU", "Lanao del Norte", False, "OLD", False),

    # Lanao del Sur LGUs — all flagged critical in source
    ("Marawi", "LGU", "Lanao del Sur", True, "NONE", True),  # REVIEW: source's Critical Areas cell was blank, unlike every other Lanao del Sur LGU
    ("Bacolod-Kalawi", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Balabagan", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Balindong (Watu)", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Bayang", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Binidayan", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Buadiposo-Buntong", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Bubong", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Butig", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Calanogas", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Ditsaan-Ramain", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Ganassi", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Kapai", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Kapatagan (Lanao del Sur)", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Lumba-Bayabao (Maguing)", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Lumbaca-Unayan", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Lumbatan", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Lumbayanague", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Madalum", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Madamba", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Maguing", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Malabang", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Marantao", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Marogong", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Masiu", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Mulondo", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Pagayawan (formerly Tatarikan)", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Piagapo", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Picong (formerly Sultan Gumander)", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Poona Bayabao (formerly Gata)", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Pualas", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Saguiran", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Sultan Dumalondong", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Tagoloan II", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Tamparan", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Taraka", "LGU", "Lanao del Sur", True, "NONE", False),
    ("Tubaran Tugayan Wao", "LGU", "Lanao del Sur", True, "NONE", False),

    # NGA — province/MOA best-effort, flagged for review
    ("DPWH 1st District - Iligan", "NGA", "Lanao del Norte", False, "OLD", True),
    ("DPWH 2nd District - Seminary Drive, Del Carmen", "NGA", "Lanao del Norte", False, "NONE", True),
    ("PSA", "NGA", "Lanao del Norte", False, "NEW", True),
    ("PIA", "NGA", "Lanao del Norte", False, "NONE", True),
    ("NIA", "NGA", "Lanao del Norte", False, "NONE", True),
    ("PDEA", "NGA", "Lanao del Sur", True, "NONE", True),
    ("DENR-PENRO (Marawi)", "NGA", "Lanao del Sur", True, "NONE", True),
    ("DOH", "NGA", "Lanao del Norte", False, "NONE", True),
    ("MILG", "NGA", "Lanao del Sur", True, "NONE", True),
    ("BTA", "NGA", "Lanao del Sur", True, "NONE", True),
    ("DBM", "NGA", "Lanao del Norte", False, "NONE", True),
    ("DTI", "NGA", "Lanao del Norte", False, "OLD", True),
    ("PPA", "NGA", "Lanao del Sur", False, "NONE", True),  # REVIEW: appeared alongside the Marawi row; province/critical not explicitly stated in source

    # SUC — province best-effort, flagged for review
    ("MSU-Maigo School of Arts and Trades", "SUC", "Lanao del Norte", False, "NONE", False),
    ("MSU-Lanao del Norte Agricultural College", "SUC", "Lanao del Norte", False, "NONE", False),
    ("MSU-Main Campus Marawi", "SUC", "Lanao del Sur", True, "NONE", False),
    ("Adiong Memorial State College (Ditsaan-Ramain)", "SUC", "Lanao del Sur", True, "NONE", False),
    ("MSU-LNCAT-Marawi", "SUC", "Lanao del Sur", True, "NONE", True),
    ("MSU-IIT", "SUC", "Lanao del Norte", False, "NONE", False),
]


class Command(BaseCommand):
    help = "Seed KASSSANGA institution data — mirrors the exact hardcoded data from the old report page."

    def handle(self, *args, **options):
        type_map = {
            "LGU": InstitutionType.objects.get_or_create(code="LGU", defaults={"label": "LGU", "sort_order": 1})[0],
            "NGA": InstitutionType.objects.get_or_create(code="NGA", defaults={"label": "NGA", "sort_order": 2})[0],
            "SUC": InstitutionType.objects.get_or_create(code="SUC", defaults={"label": "SUC", "sort_order": 3})[0],
        }
        province_map = {
            "Lanao del Norte": Province.objects.get_or_create(code="lanao-del-norte", defaults={"label": "Lanao del Norte", "sort_order": 1})[0],
            "Lanao del Sur": Province.objects.get_or_create(code="lanao-del-sur", defaults={"label": "Lanao del Sur", "sort_order": 2})[0],
        }

        created, skipped, review_items = 0, 0, []

        for name, type_code, province_name, is_critical, moa, review in INSTITUTIONS:
            obj, was_created = Institution.objects.get_or_create(
                name=name,
                institution_type=type_map[type_code],
                province=province_map[province_name],
                defaults={"is_critical_area": is_critical, "moa_status": moa},
            )
            if was_created:
                created += 1
            else:
                skipped += 1
            if review:
                review_items.append(name)

        self.stdout.write(self.style.SUCCESS(
            f"Done. Created {created} institutions, skipped {skipped} already existing "
            f"(total {len(INSTITUTIONS)} in the seed list)."
        ))
        if review_items:
            self.stdout.write(self.style.WARNING(
                "Please double check these via Edit on the KASSSANGA report page "
                "(province/critical/MOA reconstructed from a reflowed spreadsheet paste):"
            ))
            for name in review_items:
                self.stdout.write(f"  - {name}")