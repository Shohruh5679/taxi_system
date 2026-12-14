from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point, Polygon
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from rest_framework.authtoken.models import Token

from booking.demo_routes import AREA_ID, CATEGORY_ID, POINTS, RULE_ID
from booking.models import DemoDriver, PickupPoint, PricingRule, RideCategory, ServiceArea


DRIVERS = (
    ("demo-driver-1", "Aziz", "Chevrolet Cobalt", "DEMO 01", 60.3600, 41.3783),
    ("demo-driver-2", "Dilshod", "Chevrolet Nexia", "DEMO 02", 60.3720, 41.3776),
)


def demo_user(username):
    user, created = get_user_model().objects.get_or_create(username=username)
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    if user.is_staff or user.is_superuser or user.has_usable_password():
        raise CommandError("Refusing to grant a demo token to an existing real account.")
    return user


class Command(BaseCommand):
    help = "Seed synthetic booking fixtures and print the local passenger token."

    def add_arguments(self, parser):
        parser.add_argument("--passenger", default="demo-passenger")
        parser.add_argument("--driver", choices=[row[0] for row in DRIVERS])

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.ALLOW_DEMO_FIXTURES:
            raise CommandError("Demo fixtures are restricted to the development stack.")
        username = options["passenger"]
        if not username.startswith("demo-") or username.startswith("demo-driver-"):
            raise CommandError("Choose a synthetic passenger outside the demo-driver namespace.")
        user = demo_user(username)
        area, _ = ServiceArea.objects.get_or_create(
            id=AREA_ID,
            defaults={
                "name": "Xiva",
                "boundary": Polygon.from_bbox((60.34, 41.36, 60.39, 41.40)),
            },
        )
        category, _ = RideCategory.objects.get_or_create(
            id=CATEGORY_ID, defaults={"label": "Standart"}
        )
        for point_id, label, lat, lng in POINTS:
            PickupPoint.objects.get_or_create(
                id=point_id,
                defaults={"area": area, "point": Point(lng, lat, srid=4326), "label": label},
            )
        PricingRule.objects.get_or_create(
            id=RULE_ID,
            defaults={
                "area": area,
                "category": category,
                "version": 1,
                "base_minor": 300_000,
                "minimum_minor": 500_000,
                "per_km_minor": 150_000,
            },
        )
        driver_users = {}
        for driver_name, name, vehicle, plate, lng, lat in DRIVERS:
            driver_user = demo_user(driver_name)
            DemoDriver.objects.get_or_create(
                user=driver_user,
                defaults={
                    "area": area, "category": category, "display_name": name,
                    "vehicle": vehicle, "plate": plate, "location": Point(lng, lat, srid=4326),
                },
            )
            driver_users[driver_name] = driver_user
        selected = driver_users[options["driver"]] if options["driver"] else user
        token, _ = Token.objects.get_or_create(user=selected)
        self.stdout.write(token.key)
