from apps.vendors.models import VendorProfile
from apps.locations.models import TourismZone
from apps.packages.models import Package


vendor = VendorProfile.objects.filter(verification_status="APPROVED").first()
zone_everest = TourismZone.objects.get(code="SOLUKHUMBU")
zone_annapurna = TourismZone.objects.get(code="ANNAPURNA")
zone_pokhara = TourismZone.objects.get(code="POKHARA")

if not vendor:
    print("No approved vendor. Create one first or approve Yeti Adventures.")
else:
    pkgs = [
        {
            "title": "Everest Base Camp Trek",
            "category": "TREK",
            "zone": zone_everest,
            "price": "150000.00",
            "duration_days": 14,
            "max_people": 12,
            "description": "Classic 14-day trek to Everest Base Camp via Lukla and Namche.",
        },
        {
            "title": "Annapurna Circuit",
            "category": "TREK",
            "zone": zone_annapurna,
            "price": "120000.00",
            "duration_days": 12,
            "max_people": 10,
            "description": "Full circuit through Thorong La pass.",
        },
        {
            "title": "Pokhara City Tour",
            "category": "TOUR",
            "zone": zone_pokhara,
            "price": "15000.00",
            "duration_days": 2,
            "max_people": 20,
            "description": "Phewa Lake, World Peace Pagoda, Davis Falls.",
        },
    ]

    for data in pkgs:
        p, created = Package.objects.get_or_create(
            title=data["title"],
            defaults={"vendor": vendor, **data},
        )
        print(("Created" if created else "Exists"), p.title, "->", p.slug)