from django.urls import path
from . import views

urlpatterns = [
    path('auth/session/', views.session), path('auth/signup/', views.signup),
    path('auth/login/', views.signin), path('auth/logout/', views.signout),
    path('products/', views.products), path('cart/', views.cart),
    path('cart/items/<int:product_id>/', views.cart_item),
]
