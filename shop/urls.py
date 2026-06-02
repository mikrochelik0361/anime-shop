from django.urls import path
from . import views

app_name = 'shop'

urlpatterns = [
    path('', views.home, name='home'),
    path('new/', views.new_products, name='new_products'),
    path('popular/', views.popular_products, name='popular_products'),
    path('product/<slug:slug>/', views.product_detail, name='product_detail'),
    path('cart/', views.cart, name='cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('checkout/', views.checkout, name='checkout'), 

    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('cart/remove/<int:cart_item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('add-product/', views.add_product, name='add_product'),
    path('product/<slug:product_slug>/review/', views.add_review, name='add_review'),
    path('order/pay/<int:order_id>/', views.order_pay, name='order_pay'),
    path('order/cancel/<int:order_id>/', views.order_cancel, name='order_cancel'),
    path('search/', views.search, name='search'),
    path('cart/update/<int:cart_item_id>/<str:action>/', views.update_cart, name='update_cart'),
]