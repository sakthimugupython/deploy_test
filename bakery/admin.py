from django.contrib import admin
from .models import Order

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_code', 'name', 'mobile', 'total', 'delivery_status', 'created_at')
    list_filter = ('delivery_status',)
    search_fields = ('order_code', 'name', 'mobile')
    list_editable = ('delivery_status',)

# Register your models here.
from .models import ContactMessage, ProductCategory, Product, Wishlist

@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'product_count')
    search_fields = ('name',)
    # product_count is now an editable field, no method needed

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'available')
    list_filter = ('category', 'available')
    search_fields = ('name',)

@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'created_at')
    search_fields = ('user__username', 'product__name')

@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    readonly_fields = ("name", "email", "phone", "subject", "message", "created_at")
    list_display = ("name", "email", "phone", "subject", "created_at", "delivered")
    search_fields = ("name", "email", "subject")
    list_filter = ("delivered", "created_at")
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        # Allow changing only the 'delivered' status
        if obj is not None and request.method in ["POST", "PUT"]:
            # Only allow changing 'delivered' field
            changed_data = request.POST.keys()
            allowed = set(["delivered", "csrfmiddlewaretoken"])
            if set(changed_data) - allowed:
                return False
        return True
