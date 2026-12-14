import logging
import time

from django.core.management.base import BaseCommand
from django.db import OperationalError, close_old_connections

from booking.dispatch import dispatch_cycle


class Command(BaseCommand):
    help = "Process demo offers, deadline expiry and sequential dispatch."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        if options["once"]:
            dispatch_cycle()
            return
        while True:
            close_old_connections()
            try:
                dispatch_cycle()
            except OperationalError:
                logging.getLogger(__name__).exception("Demo dispatch database unavailable")
            time.sleep(2)
