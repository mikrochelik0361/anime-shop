from django.db import models
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.conf import settings


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    
    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, verbose_name='Категория')
    name = models.CharField(max_length=200, verbose_name='Название')
    slug = models.SlugField(unique=True, verbose_name='URL')
    description = models.TextField(verbose_name='Описание')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Цена')
    image = models.ImageField(upload_to='products/', blank=True, verbose_name='Фото')
    stock = models.PositiveIntegerField(default=0, verbose_name='На складе')
    rating = models.FloatField(default=0, verbose_name='Рейтинг')
    created = models.DateTimeField(auto_now_add=True)
    
    # НОВЫЕ ПОЛЯ
    material = models.CharField(max_length=200, blank=True, verbose_name='Материал')
    # Размеры через запятую, например: "S,M,L,XL"
    sizes = models.CharField(max_length=100, blank=True, verbose_name='Размеры')
    # Автоматически определяет есть ли размеры
    has_sizes = models.BooleanField(default=False, verbose_name='Есть размеры')
    
    # Дополнительные характеристики
    height = models.CharField(max_length=50, blank=True, verbose_name='Высота')
    weight = models.CharField(max_length=50, blank=True, verbose_name='Вес')
    manufacturer = models.CharField(max_length=200, blank=True, verbose_name='Производитель')

    def update_rating(self):
        reviews = Review.objects.filter(product=self)
        if reviews.exists():
            avg = reviews.aggregate(models.Avg('rating'))['rating__avg']
            self.rating = round(avg, 1)
            self.save(update_fields=['rating'])
    
    def get_sizes_list(self):
        """Возвращает список размеров"""
        if self.sizes:
            return [s.strip() for s in self.sizes.split(',')]
        return []
    
    def save(self, *args, **kwargs):
        # Автоматически ставим has_sizes если размеры указаны
        self.has_sizes = bool(self.sizes)
        super().save(*args, **kwargs)
    
    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'
        ordering = ['-created']
    
    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/gallery/')
    alt_text = models.CharField(max_length=200, blank=True, verbose_name='Описание фото')
    
    class Meta:
        verbose_name = 'Дополнительное фото'
        verbose_name_plural = 'Дополнительные фото'
    
    def __str__(self):
        return f'Фото {self.id} для {self.product.name}'


class Cart(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    
    def total_price(self):
        return self.product.price * self.quantity


class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    rating = models.PositiveIntegerField(choices=[(i, i) for i in range(1, 6)])
    text = models.TextField()
    created = models.DateTimeField(auto_now_add=True)


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'В обработке'),
        ('paid', 'Оплачен'),
        ('shipped', 'Отправлен'),
        ('delivered', 'Доставлен'),
        ('cancelled', 'Отменён'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    products = models.ManyToManyField(Product, through='OrderItem')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total = models.DecimalField(max_digits=10, decimal_places=2)
    created = models.DateTimeField(auto_now_add=True)
    email_sent = models.BooleanField(default=False)
    
    def can_pay(self):
        return self.status == 'pending'
    
    def can_ship(self):
        return self.status == 'paid'
    
    def can_deliver(self):
        return self.status == 'shipped'
    
    def can_cancel(self):
        return self.status in ['pending', 'paid']
    
    def pay(self):
        print(f"=== pay() вызван для заказа #{self.id} ===")
        if self.can_pay():
            self.status = 'paid'
            self.save()
            
            # УМЕНЬШАЕМ КОЛИЧЕСТВО ТОВАРОВ НА СКЛАДЕ
            for item in self.orderitem_set.all():
                item.product.stock -= item.quantity
                item.product.save()
                print(f"Товар '{item.product.name}': stock уменьшен на {item.quantity}, осталось {item.product.stock}")
            
            print(f"Статус изменён на 'paid', вызываю send_status_email...")
            self.send_status_email()
            return True
        print("can_pay() вернул False!")
        return False
    
    def ship(self):
        if self.can_ship():
            self.status = 'shipped'
            self.save()
            return True
        return False
    
    def deliver(self):
        if self.can_deliver():
            self.status = 'delivered'
            self.save()
            return True
        return False
    
    def cancel(self):
        if self.can_cancel():
            if self.status == 'paid':
                for item in self.orderitem_set.all():
                    item.product.stock += item.quantity
                    item.product.save()
            
            self.status = 'cancelled'
            self.save()
            self.send_status_email()
            return True
        return False

    def send_status_email(self):
        if not self.user.email:
            print("ОШИБКА: нет email!")
            return

        status_names = {
            'pending': 'В обработке',
            'paid': 'Оплачен',
            'shipped': 'Отправлен',
            'delivered': 'Доставлен',
            'cancelled': 'Отменён',
        }

        subject = f'KiraKira — Заказ #{self.id}: {status_names[self.status]}'

        message = (
            f'Здравствуйте, {self.user.username}!\n\n'
            f'Статус вашего заказа #{self.id}: {status_names[self.status]}\n\n'
            f'Сумма заказа: {self.total} ₽\n'
            f'Дата: {self.created.strftime("%d.%m.%Y %H:%M")}\n\n'
            f'--\n'
            f'Магазин KiraKira'
        )

        try:
            result = send_mail(
                subject=subject,
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[self.user.email],
                fail_silently=False,
            )
            print(f"ПИСЬМО ОТПРАВЛЕНО: {result}")
        except Exception as e:
            print(f"ОШИБКА ОТПРАВКИ: {type(e).__name__}: {e}")
    
    def __str__(self):
        return f'Заказ #{self.id} - {self.get_status_display()}'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

class ProductSize(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='size_set', verbose_name='Товар')
    size_name = models.CharField(max_length=20, verbose_name='Размер')  # S, M, L, XL или 42, 44, 46
    stock = models.PositiveIntegerField(default=0, verbose_name='Количество')
    
    class Meta:
        verbose_name = 'Размер'
        verbose_name_plural = 'Размеры'
        unique_together = ['product', 'size_name']  # один размер на товар только один раз
    
    def __str__(self):
        return f'{self.product.name} — {self.size_name} ({self.stock} шт.)'