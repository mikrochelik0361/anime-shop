import csv
from django.http import HttpResponse
from django.contrib import admin
from .models import Category, Product, Cart, Order, OrderItem, Review, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 3
    fields = ['image', 'alt_text']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ['product', 'alt_text']
    list_filter = ['product']


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'price', 'stock', 'rating', 'has_sizes', 'created']
    list_filter = ['category', 'has_sizes', 'created']
    search_fields = ['name', 'description', 'material', 'manufacturer']
    prepopulated_fields = {'slug': ('name',)}
    inlines = [ProductImageInline]
    fieldsets = (
        ('Основное', {
            'fields': ('category', 'name', 'slug', 'description', 'price', 'stock', 'rating')
        }),
        ('Характеристики', {
            'fields': ('material', 'sizes', 'height', 'weight', 'manufacturer'),
            'classes': ('collapse',),
        }),
        ('Медиа', {
            'fields': ('image',),
        }),
    )


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'quantity']


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['product', 'quantity', 'price']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'user', 'status', 'total', 'created', 'email_sent']
    list_filter = ['status', 'created']
    search_fields = ['user__username', 'id']
    inlines = [OrderItemInline]
    actions = ['export_to_csv', 'export_to_excel']
    
    def export_to_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        response['Content-Disposition'] = 'attachment; filename="orders.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['ID заказа', 'Пользователь', 'Email', 'Статус', 'Сумма', 'Дата', 'Товары'])
        
        for order in queryset:
            items = ', '.join([f'{item.product.name} x{item.quantity}' for item in order.orderitem_set.all()])
            writer.writerow([
                order.id,
                order.user.username,
                order.user.email,
                order.get_status_display(),
                order.total,
                order.created.strftime('%d.%m.%Y %H:%M'),
                items
            ])
        
        return response
    export_to_csv.short_description = 'Выгрузить в CSV'
    
    def export_to_excel(self, request, queryset):
        try:
            import openpyxl
            from openpyxl.styles import Font, Alignment
            
            response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            response['Content-Disposition'] = 'attachment; filename="orders.xlsx"'
            
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = 'Продажи'
            
            headers = ['ID заказа', 'Пользователь', 'Email', 'Статус', 'Сумма', 'Дата', 'Товары']
            ws.append(headers)
            
            for order in queryset:
                items = ', '.join([f'{item.product.name} x{item.quantity}' for item in order.orderitem_set.all()])
                ws.append([
                    order.id,
                    order.user.username,
                    order.user.email,
                    order.get_status_display(),
                    float(order.total),
                    order.created.strftime('%d.%m.%Y %H:%M'),
                    items
                ])
            
            for cell in ws[1]:
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal='center')
            
            wb.save(response)
            return response
            
        except ImportError:
            self.message_user(request, 'Установите openpyxl: pip install openpyxl', level='ERROR')
            return HttpResponse('Ошибка: установите openpyxl')
    export_to_excel.short_description = 'Выгрузить в Excel'


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ['order', 'product', 'quantity', 'price']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['user', 'product', 'rating', 'created']