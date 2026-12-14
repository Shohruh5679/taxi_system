from django.contrib.gis.geos import Point
from django.db import migrations


STOP_ID = "4da5400c-7af8-4932-b81a-d840853120f1"
AREA_ID = "b07a5391-1d88-4fb0-a95f-6b084ef14e99"
OLD = ("Ichan qal’a", 60.3592, 41.3782)
NEW = ("Ichan qal’a · Ota darvoza", 60.356410, 41.378631)


def move_stop(apps, schema_editor, source, destination):
    PickupPoint = apps.get_model("booking", "PickupPoint")
    label, longitude, latitude = source
    new_label, new_longitude, new_latitude = destination
    PickupPoint.objects.using(schema_editor.connection.alias).filter(
        id=STOP_ID, area_id=AREA_ID, label=label, point=Point(longitude, latitude, srid=4326),
    ).update(label=new_label, point=Point(new_longitude, new_latitude, srid=4326))


def move_to_gate(apps, schema_editor):
    move_stop(apps, schema_editor, OLD, NEW)


def move_back(apps, schema_editor):
    move_stop(apps, schema_editor, NEW, OLD)


class Migration(migrations.Migration):
    dependencies = [("booking", "0006_alter_driverlocation_point")]
    operations = [migrations.RunPython(move_to_gate, move_back)]
