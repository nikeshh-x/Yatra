"""
Seed Nepal geographic data: provinces, districts, tourism zones.

Run:
    uv run python manage.py seed_locations

Idempotent — uses update_or_create keyed on `code`.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.locations.models import District, Province, TourismZone


PROVINCES = [
    {"code": "KOS", "name": "Koshi",          "name_nepali": "कोशी"},
    {"code": "MAD", "name": "Madhesh",        "name_nepali": "मधेश"},
    {"code": "BAG", "name": "Bagmati",        "name_nepali": "बागमती"},
    {"code": "GAN", "name": "Gandaki",        "name_nepali": "गण्डकी"},
    {"code": "LUM", "name": "Lumbini",        "name_nepali": "लुम्बिनी"},
    {"code": "KAR", "name": "Karnali",        "name_nepali": "कर्णाली"},
    {"code": "SUD", "name": "Sudurpashchim",  "name_nepali": "सुदूरपश्चिम"},
]

# All 77 districts of Nepal, grouped by province code.
DISTRICTS = {
    "KOS": [
        ("BHO", "Bhojpur"), ("DHA", "Dhankuta"), ("MOR", "Morang"),
        ("SUN", "Sunsari"), ("JHA", "Jhapa"), ("KHO", "Khotang"),
        ("OKH", "Okhaldhunga"), ("PAN", "Panchthar"), ("SOL", "Solukhumbu"),
        ("TAP", "Taplejung"), ("TER", "Terhathum"), ("SAN", "Sankhuwasabha"),
        ("UDA", "Udayapur"), ("ILA", "Ilam"),
    ],
    "MAD": [
        ("SAP", "Saptari"), ("SIR", "Siraha"), ("DHA_M", "Dhanusha"),
        ("MAH", "Mahottari"), ("SAR", "Sarlahi"), ("RAU", "Rautahat"),
        ("BAR", "Bara"), ("PAR", "Parsa"),
    ],
    "BAG": [
        ("SIN", "Sindhuli"), ("RAM", "Ramechhap"), ("DOL", "Dolakha"),
        ("SIN_B", "Sindhupalchok"), ("KAV", "Kavrepalanchok"), ("LAL", "Lalitpur"),
        ("BHA", "Bhaktapur"), ("KAT", "Kathmandu"), ("NUW", "Nuwakot"),
        ("RAS", "Rasuwa"), ("DHU", "Dhading"), ("MAK", "Makwanpur"),
        ("CHI", "Chitwan"),
    ],
    "GAN": [
        ("GOR", "Gorkha"), ("MAN", "Manang"), ("MUS", "Mustang"),
        ("MYA", "Myagdi"), ("KAS", "Kaski"), ("LAM", "Lamjung"),
        ("TAN", "Tanahun"), ("SYA", "Syangja"), ("PAR_G", "Parbat"),
        ("BAG_G", "Baglung"), ("NAW", "Nawalpur"),
    ],
    "LUM": [
        ("GUL", "Gulmi"), ("PAL", "Palpa"), ("RUP", "Rupandehi"),
        ("KAP", "Kapilvastu"), ("ARB", "Arghakhanchi"), ("PYU", "Pyuthan"),
        ("ROL", "Rolpa"), ("RUK", "Rukum East"), ("BAN", "Banke"),
        ("BAR_L", "Bardiya"), ("DAN", "Dang"),
    ],
    "KAR": [
        ("RUK_W", "Rukum West"), ("SAL", "Salyan"), ("SUR", "Surkhet"),
        ("DAI", "Dailekh"), ("JUM", "Jumla"), ("KAL", "Kalikot"),
        ("MUG", "Mugu"), ("HUM", "Humla"), ("JAJ", "Jajarkot"),
        ("DOL_K", "Dolpa"),
    ],
    "SUD": [
        ("BAJ", "Bajura"), ("BAJH", "Bajhang"), ("BHI", "Bhindya"),
        ("ACH", "Achham"), ("DOT", "Doti"), ("KAI", "Kailali"),
        ("KAN", "Kanchanpur"), ("DAD", "Dadeldhura"), ("BAI", "Baitadi"),
        ("DAR", "Darchula"),
    ],
}

# Curated tourism zones. `district_code` links to the primary district.
TOURISM_ZONES = [
    {
        "code": "SOLUKHUMBU",
        "name": "Solukhumbu",
        "district_code": "SOL",
        "description": "Everest region, gateway to EBC and Namche Bazaar.",
    },
    {
        "code": "KHUMBU",
        "name": "Khumbu",
        "district_code": "SOL",
        "description": "High Himalayan valley around Everest Base Camp.",
    },
    {
        "code": "ANNAPURNA",
        "name": "Annapurna Region",
        "district_code": "KAS",
        "description": "Annapurna Circuit, Base Camp, and surrounding treks.",
    },
    {
        "code": "POKHARA",
        "name": "Pokhara Valley",
        "district_code": "KAS",
        "description": "Lakeside city, gateway to Annapurna treks.",
    },
    {
        "code": "MUSTANG",
        "name": "Mustang",
        "district_code": "MUS",
        "description": "Trans-Himalayan desert, Upper and Lower Mustang.",
    },
    {
        "code": "MANASLU",
        "name": "Manaslu Region",
        "district_code": "GOR",
        "description": "Manaslu Circuit trek.",
    },
    {
        "code": "KATHMANDU_VALLEY",
        "name": "Kathmandu Valley",
        "district_code": "KAT",
        "description": "Kathmandu, Patan, Bhaktapur heritage triangle.",
    },
    {
        "code": "LANGTANG",
        "name": "Langtang Valley",
        "district_code": "RAS",
        "description": "Langtang trek, north of Kathmandu.",
    },
    {
        "code": "CHITWAN",
        "name": "Chitwan",
        "district_code": "CHI",
        "description": "Chitwan National Park, jungle safari.",
    },
    {
        "code": "LUMBINI",
        "name": "Lumbini",
        "district_code": "RUP",
        "description": "Birthplace of Buddha, pilgrimage site.",
    },
    {
        "code": "BARDIA",
        "name": "Bardiya",
        "district_code": "BAR_L",
        "description": "Bardiya National Park, western jungle.",
    },
    {
        "code": "ILAM",
        "name": "Ilam",
        "district_code": "ILA",
        "description": "Tea gardens and eastern hills.",
    },
    {
        "code": "RARA",
        "name": "Rara Lake",
        "district_code": "MUG",
        "description": "Rara Lake in Karnali, remote alpine beauty.",
    },
    {
        "code": "DOLPO",
        "name": "Dolpo",
        "district_code": "DOL_K",
        "description": "Upper Dolpo, remote trans-Himalayan region.",
    },
    {
        "code": "JUMLA",
        "name": "Jumla",
        "district_code": "JUM",
        "description": "Apple orchards and Karnali trails.",
    },
]


class Command(BaseCommand):
    help = "Seed Nepal provinces, districts, and tourism zones."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("Seeding locations..."))

        # 1. Provinces
        province_map = {}
        for data in PROVINCES:
            province, created = Province.objects.update_or_create(
                code=data["code"],
                defaults={
                    "name": data["name"],
                    "name_nepali": data["name_nepali"],
                    "is_active": True,
                },
            )
            province_map[data["code"]] = province
            verb = "Created" if created else "Updated"
            self.stdout.write(f"  {verb} province: {province.code} — {province.name}")

        # 2. Districts
        district_map = {}
        total_d = 0
        for prov_code, rows in DISTRICTS.items():
            province = province_map[prov_code]
            for d_code, d_name in rows:
                district, created = District.objects.update_or_create(
                    code=d_code,
                    defaults={
                        "province": province,
                        "name": d_name,
                        "is_active": True,
                    },
                )
                district_map[d_code] = district
                total_d += 1
        self.stdout.write(f"  Seeded {total_d} districts across {len(province_map)} provinces.")

        # 3. Tourism Zones
        total_z = 0
        for z in TOURISM_ZONES:
            district = district_map.get(z["district_code"])
            if district is None:
                self.stdout.write(
                    self.style.WARNING(
                        f"  Skipping zone '{z['name']}': district code "
                        f"'{z['district_code']}' not found."
                    )
                )
                continue
            _, created = TourismZone.objects.update_or_create(
                code=z["code"],
                defaults={
                    "name": z["name"],
                    "district": district,
                    "description": z["description"],
                    "is_active": True,
                },
            )
            total_z += 1
        self.stdout.write(f"  Seeded {total_z} tourism zones.")

        self.stdout.write(self.style.SUCCESS("Locations seeded successfully."))