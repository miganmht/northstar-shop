import json
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from shop.models import Product

SNAPSHOT = Path(__file__).resolve().parents[2] / 'data' / 'products.json'


class Command(BaseCommand):
    help = 'Import DummyJSON sample products. Uses the bundled snapshot unless --online is supplied.'

    def add_arguments(self, parser):
        parser.add_argument('--online', action='store_true', help='Fetch fresh sample products from DummyJSON.')

    def handle(self, *args, **options):
        if options['online']:
            try:
                req = Request('https://dummyjson.com/products?limit=0', headers={'User-Agent': 'Mozilla/5.0 (Northstar demo catalog importer)'})
                with urlopen(req, timeout=30) as response:
                    data = json.load(response)
            except (OSError, ValueError) as error:
                self.stderr.write(f'Online catalog unavailable ({error}); using bundled snapshot.')
                data = self.load_snapshot()
        else:
            data = self.load_snapshot()
        with transaction.atomic():
            for product in data['products']:
                Product.objects.update_or_create(source_id=product['id'], defaults={
                    'title': product['title'], 'description': product['description'],
                    'category': product['category'], 'brand': product.get('brand', ''),
                    'price': Decimal(str(product['price'])).quantize(Decimal('.01')),
                    'rating': Decimal(str(product['rating'])).quantize(Decimal('.01')),
                    'stock': product['stock'], 'image_url': product['thumbnail'],
                })
        self.stdout.write(self.style.SUCCESS(f"Imported {len(data['products'])} sample products (USD)."))

    def load_snapshot(self):
        try:
            return json.loads(SNAPSHOT.read_text(encoding='utf-8'))
        except (OSError, ValueError) as error:
            raise CommandError(f'Cannot read catalog snapshot: {error}')
