"""User-scoped cart operations. Future agent tools can call these same functions."""
from django.db import transaction
from .models import CartItem, Product


class CartError(ValueError):
    pass


@transaction.atomic
def set_cart_item(*, user, product_id, quantity, increment=False):
    if type(product_id) is not int or product_id < 1:
        raise CartError('A valid product ID is required.')
    if type(quantity) is not int or not 1 <= quantity <= 99:
        raise CartError('Quantity must be a whole number from 1 to 99.')
    try:
        product = Product.objects.select_for_update().get(pk=product_id)
    except Product.DoesNotExist:
        raise CartError('This product no longer exists.')
    item = CartItem.objects.filter(user=user, product=product).first()
    desired = quantity + (item.quantity if item and increment else 0)
    if desired > min(product.stock, 99):
        raise CartError(f'Only {min(product.stock, 99)} units can be added to your cart.')
    CartItem.objects.update_or_create(user=user, product=product, defaults={'quantity': desired})


def remove_cart_item(*, user, product_id):
    CartItem.objects.filter(user=user, product_id=product_id).delete()
