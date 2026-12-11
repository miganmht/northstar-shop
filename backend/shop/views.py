import json
from decimal import Decimal
from functools import wraps
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .models import CartItem, Product
from .services import CartError, remove_cart_item, set_cart_item


def api(methods, authenticated=False):
    def decorate(view):
        @never_cache
        @require_http_methods(methods)
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if authenticated and not request.user.is_authenticated:
                return JsonResponse({'error': 'Please sign in to use your cart.'}, status=401)
            try:
                data = json.loads(request.body or b'{}')
                if not isinstance(data, dict):
                    raise ValueError
            except (ValueError, UnicodeDecodeError):
                return JsonResponse({'error': 'A valid JSON object is required.'}, status=400)
            return view(request, data, *args, **kwargs)
        return wrapped
    return decorate


def serialize_product(product):
    return {key: getattr(product, key) for key in
            ('id', 'title', 'description', 'category', 'brand', 'price', 'rating', 'stock', 'image_url')}


@api(['GET'])
def session(request, data):
    return JsonResponse({'user': {'username': request.user.username} if request.user.is_authenticated else None,
                         'csrfToken': get_token(request)})


@api(['POST'])
def signup(request, data):
    if any(not isinstance(data.get(key), str) for key in ('username', 'password')):
        return JsonResponse({'error': 'Username and password are required.'}, status=400)
    form = UserCreationForm({'username': data['username'], 'password1': data['password'], 'password2': data['password']})
    if not form.is_valid():
        return JsonResponse({'error': ' '.join(str(error) for errors in form.errors.values() for error in errors)}, status=400)
    user = form.save()
    login(request, user)
    return JsonResponse({'user': {'username': user.username}, 'csrfToken': get_token(request)}, status=201)


@api(['POST'])
def signin(request, data):
    if any(not isinstance(data.get(key), str) for key in ('username', 'password')):
        return JsonResponse({'error': 'Username and password are required.'}, status=400)
    user = authenticate(request, username=data['username'], password=data['password'])
    if user is None:
        return JsonResponse({'error': 'The username or password is incorrect.'}, status=400)
    login(request, user)
    return JsonResponse({'user': {'username': user.username}, 'csrfToken': get_token(request)})


@api(['POST'])
def signout(request, data):
    logout(request)
    return JsonResponse({'user': None, 'csrfToken': get_token(request)})


@api(['GET'])
def products(request, data):
    queryset = Product.objects.all()
    query = request.GET.get('q', '').strip()[:200]
    category = request.GET.get('category', '')
    if query:
        queryset = queryset.filter(Q(title__icontains=query) | Q(description__icontains=query) | Q(brand__icontains=query))
    if category:
        queryset = queryset.filter(category=category)
    ordering = {'featured': '-rating', 'price-asc': 'price', 'price-desc': '-price', 'name': 'title'}
    queryset = queryset.order_by(ordering.get(request.GET.get('sort'), '-rating'), 'id')
    try:
        page = max(1, int(request.GET.get('page', '1')))
    except ValueError:
        return JsonResponse({'error': 'Page must be a whole number.'}, status=400)
    total = queryset.count()
    return JsonResponse({'products': [serialize_product(p) for p in queryset[(page-1)*24:page*24]],
                         'total': total, 'page': page, 'pages': (total + 23)//24,
                         'categories': list(Product.objects.order_by('category').values_list('category', flat=True).distinct())})


def cart_payload(user):
    items = list(CartItem.objects.filter(user=user).select_related('product'))
    subtotal = sum((item.product.price * item.quantity for item in items), Decimal('0.00'))
    return {'items': [{'product': serialize_product(item.product), 'quantity': item.quantity,
                       'line_total': str(item.product.price * item.quantity)} for item in items],
            'count': sum(item.quantity for item in items), 'subtotal': str(subtotal)}


@api(['GET', 'POST'], authenticated=True)
def cart(request, data):
    if request.method == 'POST':
        try:
            set_cart_item(user=request.user, product_id=data.get('product_id'), quantity=data.get('quantity', 1), increment=True)
        except CartError as error:
            return JsonResponse({'error': str(error)}, status=400)
    return JsonResponse(cart_payload(request.user))


@api(['PATCH', 'DELETE'], authenticated=True)
def cart_item(request, data, product_id):
    try:
        if request.method == 'DELETE':
            remove_cart_item(user=request.user, product_id=product_id)
        else:
            set_cart_item(user=request.user, product_id=product_id, quantity=data.get('quantity'))
    except CartError as error:
        return JsonResponse({'error': str(error)}, status=400)
    return JsonResponse(cart_payload(request.user))
