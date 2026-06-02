from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User
from .models import Product, Category, ProductImage, Review
from django.contrib.auth import authenticate


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={
        'class': 'form-control',
        'placeholder': 'Введите email'
    }))
    
    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Введите имя пользователя'
        })
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Введите пароль'
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Подтвердите пароль'
        })

class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Имя пользователя'
        })
        self.fields['password'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Пароль'
        })

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['category', 'name', 'slug', 'description', 'price', 'image', 'stock', 'rating']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Название товара'}),
            'slug': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'URL-имя (например: naruto-figure)'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Описание товара'}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Цена в рублях'}),
            'stock': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Количество на складе'}),
            'rating': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Рейтинг от 1 до 5', 'min': 1, 'max': 5}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
        }
    
    def clean_slug(self):
        slug = self.cleaned_data.get('slug')
        if Product.objects.filter(slug=slug).exists():
            raise forms.ValidationError('Товар с таким URL уже существует!')
        return slug
    
        
class ProductForm(forms.ModelForm):
    
    # Используем простое поле без специального виджета
    extra_images = forms.FileField(
        required=False,
        label='Дополнительные фото',
        help_text='Зажмите Ctrl, чтобы выбрать несколько файлов'
    )
    
    class Meta:
        model = Product
        fields = [
            'category', 'name', 'slug', 'description', 
            'price', 'image', 'stock', 'rating',
            'material', 'sizes', 'height', 'weight', 'manufacturer'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Описание товара'}),
            'sizes': forms.TextInput(attrs={'placeholder': 'S, M, L, XL или оставьте пустым'}),
            'material': forms.TextInput(attrs={'placeholder': 'Например: ПВХ, Текстиль, Пластик'}),
            'height': forms.TextInput(attrs={'placeholder': 'Например: 25 см'}),
            'weight': forms.TextInput(attrs={'placeholder': 'Например: 300 г'}),
            'manufacturer': forms.TextInput(attrs={'placeholder': 'Например: Good Smile Company'}),
        }
        labels = {
            'category': 'Категория',
            'name': 'Название товара',
            'slug': 'URL-имя (slug)',
            'description': 'Описание',
            'price': 'Цена (₽)',
            'image': 'Фото товара',
            'stock': 'Количество на складе',
            'rating': 'Рейтинг (1-5)',
            'material': 'Материал',
            'sizes': 'Размеры (через запятую)',
            'height': 'Высота',
            'weight': 'Вес',
            'manufacturer': 'Производитель',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Добавляем multiple к input через attrs
        self.fields['extra_images'].widget.attrs.update({
            'multiple': True,
            'class': 'form-control'
        })
    
    def clean_slug(self):
        slug = self.cleaned_data.get('slug')
        if Product.objects.filter(slug=slug).exists():
            raise forms.ValidationError('Товар с таким URL уже существует!')
        return slug
    
    def save(self, commit=True):
        product = super().save(commit=commit)
        
        # Сохраняем дополнительные фото
        if self.files.getlist('extra_images'):
            for img in self.files.getlist('extra_images'):
                ProductImage.objects.create(product=product, image=img)
        
        return product
    
class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'text']
        widgets = {
            'rating': forms.RadioSelect(choices=[(i, f'⭐{i}') for i in range(1, 6)]),
            'text': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Напишите ваш отзыв...'})
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['rating'].widget = forms.Select(attrs={'class': 'form-control'})
        self.fields['rating'].choices = [(i, f'{"⭐" * i}') for i in range(1, 6)]