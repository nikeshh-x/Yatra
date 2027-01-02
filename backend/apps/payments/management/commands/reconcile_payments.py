from django.core.management.base import BaseCommand

from ...tasks import reconcile_payments_task


class Command(BaseCommand):
    help = "Reconcile PENDING/PROCESSING payments against Khalti."

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("Reconciling payments..."))
        result = reconcile_payments_task()
        self.stdout.write(f"  Checked   : {result['checked']}")
        self.stdout.write(f"  Success   : {result['success']}")
        self.stdout.write(f"  Failed    : {result['failed']}")
        self.stdout.write(f"  Cancelled : {result['cancelled']}")
        self.stdout.write(f"  Unchanged : {result['unchanged']}")
        self.stdout.write(f"  Errors    : {result['errors']}")
        self.stdout.write(self.style.SUCCESS("Reconcile complete."))