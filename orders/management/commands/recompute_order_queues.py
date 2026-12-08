"""
Daily recompute of per-expert FIFO production ETAs.

Schedule (examples):
  Windows Task Scheduler: daily
    python manage.py recompute_order_queues
  cron:
    15 0 * * * cd /path/to/Backend && .venv/bin/python manage.py recompute_order_queues
"""

from django.core.management.base import BaseCommand

from orders.queue import recompute_all_queues


class Command(BaseCommand):
	help = "Recompute estimated_ready_at / queue_position for all expert production queues."

	def handle(self, *args, **options):
		updated = recompute_all_queues()
		self.stdout.write(self.style.SUCCESS(f"Recomputed queues for {updated} open job(s)."))
