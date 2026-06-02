from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from .models import Category, Product, Cart, Order, OrderItem, Review
from .forms import RegisterForm, LoginForm
from .forms import ProductForm
from .forms import ReviewForm
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from django.db.models import Q
from django.contrib import messages
from django.shortcuts import redirect

from django.utils import timezone
from datetime import timedelta

def home(request):
    category_slug = request.GET.get('category')
    sort = request.GET.get('sort', 'newest')
    
    # Только товары в наличии
    all_products = Product.objects.filter(stock__gt=0)
    
    if category_slug:
        all_products = all_products.filter(category__slug=category_slug)
    
    sort_map = {
        'price_asc': 'price',
        'price_desc': '-price',
        'rating': '-rating',
        'newest': '-created',
        'name': 'name',
    }
    all_products = all_products.order_by(sort_map.get(sort, '-created'))
    
    categories = Category.objects.all()
    
    return render(request, 'shop/home.html', {
        'products': all_products,
        'categories': categories,
        'current_category': category_slug,
        'current_sort': sort,
    })


def new_products(request):
    week_ago = timezone.now() - timedelta(days=7)
    # Только в наличии
    products = Product.objects.filter(
        created__gte=week_ago, 
        stock__gt=0
    ).order_by('-created')
    
    return render(request, 'shop/product_list.html', {
        'products': products,
        'title': '✨ Новинки недели',
        'empty_message': 'Новинок за неделю нет.',
    })


def popular_products(request):
    # Только в наличии
    products = Product.objects.filter(
        rating__gt=0, 
        stock__gt=0
    ).order_by('-rating')
    
    return render(request, 'shop/product_list.html', {
        'products': products,
        'title': '🔥 Популярные товары',
        'empty_message': 'Популярных товаров пока нет.',
    })

@login_required
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    
    # Проверяем наличие на складе
    if product.stock <= 0:
        messages.error(request, f'Товар "{product.name}" закончился')
        return redirect('shop:home')
    
    cart_item, created = Cart.objects.get_or_create(
        user=request.user,
        product=product,
        defaults={'quantity': 1}
    )
    
    if not created:
        if cart_item.quantity >= product.stock + cart_item.quantity:
            pass

        original_stock = product.stock + cart_item.quantity
        if cart_item.quantity + 1 > original_stock:
            messages.warning(request, f'Больше товара "{product.name}" нет на складе')
            return redirect('shop:cart')
        
        cart_item.quantity += 1
        cart_item.save()
    
    # СПИСЫВАЕМ СО СКЛАДА
    product.stock -= 1
    product.save()
    
    messages.success(request, f'Товар "{product.name}" добавлен в корзину')
    return redirect('shop:cart')

@login_required
def cart(request):
    cart_items = Cart.objects.filter(user=request.user)
    total = sum(item.total_price() for item in cart_items)
    return render(request, 'shop/cart.html', {
        'cart_items': cart_items,
        'total': total
    })

def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug)
    
    # Если товара нет в наличии — 404 или редирект
    if product.stock <= 0:
        messages.error(request, 'Товар закончился')
        return redirect('shop:home')
    reviews = Review.objects.filter(product=product).order_by('-created')
    
    # Проверяем, оставлял ли текущий пользователь отзыв
    user_has_reviewed = False
    if request.user.is_authenticated:
        user_has_reviewed = Review.objects.filter(user=request.user, product=product).exists()
    
    # Похожие товары
    similar_products = Product.objects.filter(
        category=product.category
    ).exclude(id=product.id)[:6]
    
    return render(request, 'shop/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'similar_products': similar_products,
        'user_has_reviewed': user_has_reviewed,
    })

def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно!')
            return redirect('shop:home')
    else:
        form = RegisterForm()
    return render(request, 'shop/register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, f'Добро пожаловать, {username}!')
                return redirect('shop:home')  
    else:
        form = LoginForm()
    
    return render(request, 'shop/login.html', {'form': form})

@login_required
def logout_view(request):
    logout(request)
    messages.info(request, 'Вы успешно вышли из системы.')
    return redirect('shop:home')  

@login_required
def profile_view(request):
    orders = Order.objects.filter(user=request.user).order_by('-created')
    return render(request, 'shop/profile.html', {
        'user': request.user,
        'orders': orders
    })

@login_required
def remove_from_cart(request, cart_item_id):
    cart_item = get_object_or_404(Cart, id=cart_item_id, user=request.user)
    cart_item.delete()
    messages.success(request, f'Товар "{cart_item.product.name}" удалён из корзины')
    return redirect('shop:cart')

@login_required
def checkout(request):
    cart_items = Cart.objects.filter(user=request.user)
    
    if not cart_items:
        messages.warning(request, 'Ваша корзина пуста!')
        return redirect('shop:cart')
    
    # Проверяем достаточно ли товара на складе
    for item in cart_items:
        if item.quantity > item.product.stock:
            messages.error(request, f'Товара "{item.product.name}" недостаточно на складе. Доступно: {item.product.stock}')
            return redirect('shop:cart')
    
    total = sum(item.total_price() for item in cart_items)
    
    if request.method == 'POST':
        order = Order.objects.create(
            user=request.user,
            total=total,
            status='pending'
        )
        
        for item in cart_items:
            # Создаём OrderItem
            OrderItem.objects.create(
                order=order,
                product=item.product,
                quantity=item.quantity,
                price=item.product.price
            )
            
            # УМЕНЬШАЕМ КОЛИЧЕСТВО НА СКЛАДЕ
            item.product.stock -= item.quantity
            item.product.save()
        
        # Очищаем корзину
        cart_items.delete()
        
        messages.success(request, f'Заказ #{order.id} успешно оформлен!')
        return redirect('shop:profile')
    
    return render(request, 'shop/checkout.html', {
        'cart_items': cart_items,
        'total': total
    })

@login_required
def add_product(request):
    if not request.user.is_staff:
        messages.error(request, 'У вас нет прав!')
        return redirect('shop:home')
    
    if request.method == 'POST':
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            product = form.save()
            messages.success(request, f'Товар "{product.name}" добавлен!')
            return redirect('shop:product_detail', slug=product.slug)
    else:
        form = ProductForm()
    
    return render(request, 'shop/add_product.html', {'form': form})

@login_required
def add_review(request, product_slug):
    product = get_object_or_404(Product, slug=product_slug)
    
    # Проверяем, что пользователь уже не оставлял отзыв
    if Review.objects.filter(user=request.user, product=product).exists():
        messages.warning(request, 'Вы уже оставили отзыв на этот товар!')
        return redirect('shop:product_detail', slug=product_slug)
    
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            review.product = product
            review.save()
            
            # Обновляем рейтинг товара
            product.update_rating()
            
            messages.success(request, 'Отзыв успешно добавлен!')
            return redirect('shop:product_detail', slug=product_slug)
    else:
        form = ReviewForm()
    
    return render(request, 'shop/add_review.html', {
        'form': form,
        'product': product
    })

@login_required
def order_pay(request, order_id):
    """Оплата заказа"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if order.pay():
        messages.success(request, f'Заказ #{order.id} оплачен!')
    else:
        messages.error(request, 'Нельзя оплатить этот заказ')
    return redirect('shop:profile')

@login_required
def order_cancel(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    result = order.cancel()
    
    if result:
        messages.success(request, f'Заказ #{order.id} отменён')
    else:
        messages.error(request, 'Нельзя отменить этот заказ')
    return redirect('shop:profile')
    
def send_order_status_email(order, old_status=None):
    """
    Отправляет email при изменении статуса заказа
    """
    # Тема письма
    status_names = {
        'pending': 'В обработке',
        'paid': 'Оплачен',
        'shipped': 'Отправлен',
        'delivered': 'Доставлен',
        'cancelled': 'Отменён',
    }
    
    new_status_name = status_names.get(order.status, order.status)
    
    subject = f'FigurineFox — Заказ #{order.id}: {new_status_name}'
    
    # Текст письма
    message = f'''
Здравствуйте, {order.user.username}!

Статус вашего заказа #{order.id} изменён: {new_status_name}

Состав заказа:
'''
    
    # Добавляем товары из заказа
    for item in order.orderitem_set.all():
        message += f'- {item.product.name} x{item.quantity} = {item.price * item.quantity} ₽\n'
    
    message += f'\nИтого: {order.total} ₽\n'
    message += f'\nДата заказа: {order.created.strftime("%d.%m.%Y %H:%M")}\n'
    
    if order.status == 'shipped':
        message += '\nВаш заказ отправлен! Ожидайте доставку.\n'
    elif order.status == 'delivered':
        message += '\nЗаказ доставлен! Спасибо за покупку!\n'
    elif order.status == 'cancelled':
        message += '\nЗаказ отменён. Если у вас есть вопросы, напишите нам.\n'
    
    message += '\n--\nС уважением, магазин FigurineFox\nhttp://127.0.0.1:8000/'
    
    # Отправка
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[order.user.email],
        fail_silently=False,  # True — не показывать ошибки, False — показывать
    )

@login_required
def checkout(request):
    cart_items = Cart.objects.filter(user=request.user)
    
    if not cart_items:
        messages.warning(request, 'Ваша корзина пуста!')
        return redirect('shop:cart')
    
    total = sum(item.total_price() for item in cart_items)
    
    if request.method == 'POST':
        order = Order.objects.create(
            user=request.user,
            total=total,
            status='pending'
        )
        
        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                quantity=item.quantity,
                price=item.product.price
            )
            # stock уже уменьшен при добавлении в корзину!
        
        cart_items.delete()
        
        messages.success(request, f'Заказ #{order.id} успешно оформлен!')
        return redirect('shop:profile')
    
    return render(request, 'shop/checkout.html', {
        'cart_items': cart_items,
        'total': total
    })

def search(request):
    query = request.GET.get('q', '').strip()
    
    if query:
        # Только в наличии
        products = Product.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(category__name__icontains=query),
            stock__gt=0  # <-- добавь сюда
        ).distinct()
    else:
        products = Product.objects.none()
    
    return render(request, 'shop/search_results.html', {
        'products': products,
        'query': query,
    })

@login_required
def update_cart(request, cart_item_id, action):
    cart_item = get_object_or_404(Cart, id=cart_item_id, user=request.user)
    
    if action == 'increase':
        if cart_item.product.stock > 0:
            cart_item.quantity += 1
            cart_item.save()
            # СПИСЫВАЕМ СО СКЛАДА
            cart_item.product.stock -= 1
            cart_item.product.save()
        else:
            messages.warning(request, 'Достигнут лимит на складе')
    elif action == 'decrease':
        if cart_item.quantity > 1:
            # ВОЗВРАЩАЕМ НА СКЛАД
            cart_item.product.stock += 1
            cart_item.product.save()
            
            cart_item.quantity -= 1
            cart_item.save()
        else:
            # ВОЗВРАЩАЕМ ВСЁ НА СКЛАД И УДАЛЯЕМ
            cart_item.product.stock += cart_item.quantity
            cart_item.product.save()
            cart_item.delete()
    
    return redirect('shop:cart')

@login_required
def remove_from_cart(request, cart_item_id):
    cart_item = get_object_or_404(Cart, id=cart_item_id, user=request.user)
    
    # ВОЗВРАЩАЕМ НА СКЛАД
    cart_item.product.stock += cart_item.quantity
    cart_item.product.save()
    
    product_name = cart_item.product.name
    cart_item.delete()
    messages.success(request, f'Товар "{product_name}" удалён из корзины')
    return redirect('shop:cart')