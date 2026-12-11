from django.contrib import admin
from .models import Product, CartItem

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'price', 'stock']
    search_fields = ['title', 'brand']
    list_filter = ['category']

admin.site.register(CartItem)
