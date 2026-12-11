import json
from io import StringIO
from decimal import Decimal
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from .models import CartItem, Product


class ShopTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user('alice', password='Uncommon-Pass73!')
        cls.bob = User.objects.create_user('bob', password='Uncommon-Pass74!')
        cls.phone = Product.objects.create(source_id=1, title='Example Phone', description='A useful device',
                                          category='smartphones', brand='Northstar', price='19.99', stock=4, rating='4.50')
        cls.lamp = Product.objects.create(source_id=2, title='Table Lamp', description='Warm light',
                                         category='home-decoration', price='10.10', stock=0)

    def send(self, method, path, data=None):
        return getattr(self.client, method)(f'/api/{path}', data=json.dumps(data or {}), content_type='application/json')

    def test_signup_logs_in_and_hashes_password(self):
        response = self.send('post', 'auth/signup/', {'username': 'new-shopper', 'password': 'An-Unusual-Pass73!'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get('/api/auth/session/').json()['user']['username'], 'new-shopper')
        self.assertTrue(User.objects.get(username='new-shopper').check_password('An-Unusual-Pass73!'))

    def test_signup_rejects_duplicate_weak_and_invalid_credentials(self):
        for data in [{'username': 'alice', 'password': 'Uncommon-Pass73!'},
                     {'username': 'new', 'password': '123'}, {'username': [], 'password': {}}]:
            with self.subTest(data=data):
                self.assertEqual(self.send('post', 'auth/signup/', data).status_code, 400)

    def test_login_failure_and_logout(self):
        self.assertEqual(self.send('post', 'auth/login/', {'username': 'alice', 'password': 'wrong'}).status_code, 400)
        self.assertEqual(self.send('post', 'auth/login/', {'username': 'alice', 'password': 'Uncommon-Pass73!'}).status_code, 200)
        self.send('post', 'auth/logout/')
        self.assertIsNone(self.client.get('/api/auth/session/').json()['user'])
        self.assertEqual(self.client.get('/api/cart/').status_code, 401)

    def test_cart_requires_authentication(self):
        self.assertEqual(self.client.get('/api/cart/').status_code, 401)
        self.assertEqual(self.send('post', 'cart/', {'product_id': self.phone.id}).status_code, 401)

    def test_add_increment_update_and_remove(self):
        self.client.force_login(self.alice)
        data = self.send('post', 'cart/', {'product_id': self.phone.id, 'quantity': 1}).json()
        self.assertEqual(data['subtotal'], '19.99')
        data = self.send('post', 'cart/', {'product_id': self.phone.id, 'quantity': 2}).json()
        self.assertEqual(data['count'], 3)
        self.assertEqual(data['subtotal'], '59.97')
        self.assertEqual(CartItem.objects.count(), 1)
        data = self.send('patch', f'cart/items/{self.phone.id}/', {'quantity': 2}).json()
        self.assertEqual(data['subtotal'], '39.98')
        data = self.send('delete', f'cart/items/{self.phone.id}/').json()
        self.assertEqual(data['count'], 0)
        self.assertEqual(data['subtotal'], '0.00')

    def test_cart_is_private_and_persists_after_login(self):
        self.client.force_login(self.alice)
        self.send('post', 'cart/', {'product_id': self.phone.id})
        self.client.force_login(self.bob)
        self.assertEqual(self.client.get('/api/cart/').json()['count'], 0)
        self.send('delete', f'cart/items/{self.phone.id}/')
        self.assertTrue(CartItem.objects.filter(user=self.alice).exists())
        self.client.logout()
        self.client.login(username='alice', password='Uncommon-Pass73!')
        self.assertEqual(self.client.get('/api/cart/').json()['count'], 1)

    def test_invalid_quantity_and_stock_are_rejected(self):
        self.client.force_login(self.alice)
        for value in [0, -1, 5, 100, True, 1.5, '2', None, []]:
            with self.subTest(value=value):
                self.assertEqual(self.send('post', 'cart/', {'product_id': self.phone.id, 'quantity': value}).status_code, 400)
        self.assertEqual(self.send('post', 'cart/', {'product_id': self.lamp.id}).status_code, 400)
        self.assertEqual(self.send('post', 'cart/', {'product_id': 99999}).status_code, 400)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_increment_checks_combined_quantity(self):
        self.client.force_login(self.alice)
        self.send('post', 'cart/', {'product_id': self.phone.id, 'quantity': 3})
        self.assertEqual(self.send('post', 'cart/', {'product_id': self.phone.id, 'quantity': 2}).status_code, 400)
        self.assertEqual(CartItem.objects.get().quantity, 3)

    def test_product_search_category_sort_and_pagination(self):
        self.assertEqual(self.client.get('/api/products/?q=PHONE').json()['total'], 1)
        self.assertEqual(self.client.get('/api/products/?q=northstar').json()['total'], 1)
        self.assertEqual(self.client.get('/api/products/?q=does-not-exist').json()['total'], 0)
        self.assertEqual(self.client.get('/api/products/?category=home-decoration').json()['products'][0]['id'], self.lamp.id)
        self.assertEqual(self.client.get('/api/products/?sort=price-asc').json()['products'][0]['id'], self.lamp.id)
        for source_id in range(3, 28):
            Product.objects.create(source_id=source_id, title=f'Product {source_id}', price=Decimal('2.00'), category='test')
        self.assertEqual(len(self.client.get('/api/products/').json()['products']), 24)
        self.assertEqual(len(self.client.get('/api/products/?page=2').json()['products']), 3)
        self.assertEqual(self.client.get('/api/products/?page=invalid').status_code, 400)

    def test_malformed_json_is_rejected(self):
        for body in ['{', '[]', 'null']:
            self.assertEqual(self.client.post('/api/auth/signup/', data=body, content_type='application/json').status_code, 400)

    def test_csrf_required_for_signup_and_cart(self):
        secure = Client(enforce_csrf_checks=True)
        data = {'username': 'csrf-shopper', 'password': 'Secure-Unique-Pass73!'}
        self.assertEqual(secure.post('/api/auth/signup/', data=json.dumps(data), content_type='application/json').status_code, 403)
        token = secure.get('/api/auth/session/').json()['csrfToken']
        response = secure.post('/api/auth/signup/', data=json.dumps(data), content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(secure.post('/api/cart/', data=json.dumps({'product_id': self.phone.id}), content_type='application/json').status_code, 403)
        response = secure.post('/api/cart/', data=json.dumps({'product_id': self.phone.id}), content_type='application/json', HTTP_X_CSRFTOKEN=response.json()['csrfToken'])
        self.assertEqual(response.status_code, 200)

    def test_catalog_seed_is_idempotent(self):
        call_command('seed_products', stdout=StringIO())
        count = Product.objects.count()
        self.assertGreater(count, 20)
        call_command('seed_products', stdout=StringIO())
        self.assertEqual(Product.objects.count(), count)

    def test_online_seed_falls_back_when_network_unavailable(self):
        with patch('shop.management.commands.seed_products.urlopen', side_effect=OSError('offline')):
            call_command('seed_products', online=True, stdout=StringIO(), stderr=StringIO())
        self.assertGreater(Product.objects.count(), 20)
