from django.conf import settings
from django.db import models


class Product(models.Model):
    source_id = models.PositiveIntegerField(unique=True)
    title = models.CharField(max_length=250)
    description = models.TextField()
    category = models.SlugField(max_length=100, db_index=True)
    brand = models.CharField(max_length=120, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    stock = models.PositiveIntegerField(default=0)
    image_url = models.URLField(max_length=1000, blank=True)

    class Meta:
        ordering = ['id']
        constraints = [models.CheckConstraint(condition=models.Q(price__gte=0), name='nonnegative_price')]

    def __str__(self):
        return self.title


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(fields=['user', 'product'], name='one_product_per_user'),
            models.CheckConstraint(condition=models.Q(quantity__gte=1, quantity__lte=99), name='valid_cart_quantity'),
        ]
