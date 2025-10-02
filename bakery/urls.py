from django.urls import path
from . import views


urlpatterns = [
    path('order/success/<str:order_id>/', views.order_success_view, name='order_success'),
    path('order/invoice/<str:order_id>/', views.download_invoice, name='download_invoice'),
    path('cart/add/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.cart_view, name='cart'),
    path('cart/count/', views.cart_count_view, name='cart_count'),
    path('checkout/', views.checkout_view, name='checkout'),
    path('product/<int:product_id>/', views.product_detail_view, name='product_detail'),
    path('', views.index, name='index'),
    path('about/', views.about_view, name='about'),
    path('blog/', views.blog_view, name='blog'),
    path('products/', views.products_view, name='products'),
    path('products/<slug:slug>/', views.category_detail_view, name='category_detail'),
    path('wishlist/', views.my_wishlist_view, name='my_wishlist'),
    path('wishlist/remove_all/', views.remove_all_wishlist, name='remove_all_wishlist'),
    path('wishlist/toggle/', views.toggle_wishlist, name='toggle_wishlist'),
    path('contact/', views.contact_view, name='contact'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('razorpay/payment/', views.razorpay_payment_view, name='razorpay_payment'),
    path('razorpay/callback/', views.razorpay_callback_view, name='razorpay_callback'),
    path('order/status/<str:order_id>/', views.order_status_api, name='order_status_api'),
]
