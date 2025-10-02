from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
from django.contrib.auth.models import User
from django.contrib import messages
from django.views.decorators.csrf import csrf_protect
from django.contrib.auth.decorators import login_required
import razorpay
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.http import HttpResponseBadRequest

def products_view(request):
    from .models import ProductCategory, Product
    q = request.GET.get('q', '').strip()
    if q:
        search_results = Product.objects.filter(name__icontains=q, available=True)
        return render(request, 'products.html', {'search_results': search_results, 'query': q})
    categories = ProductCategory.objects.prefetch_related('products').all()
    return render(request, 'products.html', {'categories': categories})

@login_required
def razorpay_payment_view(request):
    from .models import CartItem
    cart_items = CartItem.objects.filter(user=request.user).select_related('product')
    total_price = sum(item.product.price * item.quantity for item in cart_items)
    if total_price <= 0:
        return HttpResponseBadRequest('Cart is empty.')
    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    order_data = {
        'amount': int(total_price * 100),  # Amount in paise
        'currency': 'INR',
        'payment_capture': 1
    }
    razorpay_order = client.order.create(order_data)
    context = {
        'razorpay_order_id': razorpay_order['id'],
        'razorpay_key_id': settings.RAZORPAY_KEY_ID,
        'amount': total_price,
        'cart_items': cart_items,
    }
    return render(request, 'razorpay_checkout.html', context)

@csrf_exempt
def razorpay_callback_view(request):
    import hmac
    import hashlib
    from .models import Order, CartItem
    if request.method == 'POST':
        data = request.POST
        razorpay_order_id = data.get('razorpay_order_id')
        razorpay_payment_id = data.get('razorpay_payment_id')
        razorpay_signature = data.get('razorpay_signature')
        generated_signature = hmac.new(
            bytes(settings.RAZORPAY_KEY_SECRET, 'utf-8'),
            bytes(razorpay_order_id + '|' + razorpay_payment_id, 'utf-8'),
            hashlib.sha256
        ).hexdigest()
        if generated_signature == razorpay_signature:
            # Payment is successful and verified
            # Create order and clear cart
            user = request.user
            cart_items = CartItem.objects.filter(user=user)
            total_price = sum(item.product.price * item.quantity for item in cart_items)
            # Fetch latest address for user
            from .models import Address
            address_obj = Address.objects.filter(user=user).order_by('-id').first()
            order = Order.objects.create(
                user=user,
                name=address_obj.name if address_obj else '',
                location=address_obj.location if address_obj else '',
                mobile=address_obj.mobile if address_obj else '',
                address=address_obj.address if address_obj else '',
                notes='',
                payment_method='razorpay',
                total=total_price,
                order_code=razorpay_order_id,
            )
            # Save order items
            from .models import OrderItem
            for cart_item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    product=cart_item.product,
                    quantity=cart_item.quantity,
                    price=cart_item.product.price
                )
            cart_items.delete()
            return redirect('order_success', order_id=order.order_code)
        else:
            return HttpResponseBadRequest('Payment verification failed.')
    return HttpResponseBadRequest('Invalid request method.')

from django.views.decorators.csrf import csrf_exempt

@login_required
@csrf_exempt
def add_to_cart(request):
    from .models import Product, CartItem
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        quantity = int(request.POST.get('quantity', 1))
        weight = request.POST.get('weight', None)
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Product not found.'}, status=404)
        cart_item, created = CartItem.objects.get_or_create(user=request.user, product=product)
        if not created:
            cart_item.quantity += quantity
            # Optionally update weight here if CartItem supports it
            cart_item.save()
        else:
            cart_item.quantity = quantity
            # Optionally store weight here if CartItem supports it
            cart_item.save()
        return JsonResponse({'status': 'success', 'message': f'Added to cart (weight: {weight})'})
    return JsonResponse({'status': 'error', 'message': 'Invalid request.'}, status=400)

from django.http import JsonResponse
from django.http import HttpResponse
from reportlab.pdfgen import canvas
from io import BytesIO

from decimal import Decimal, ROUND_HALF_UP

import json
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse

def checkout_view(request):
    from .models import CartItem, Address
    from django.utils.crypto import get_random_string
    cart_items = CartItem.objects.filter(user=request.user).select_related('product')
    total_price = sum(item.product.price * item.quantity for item in cart_items)
    discount = (total_price * Decimal('0.15')).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    delivery_fee = Decimal('40') if cart_items else Decimal('0')
    gst = Decimal('35') if cart_items else Decimal('0')
    final_total = total_price - discount + delivery_fee + gst
    addresses = Address.objects.filter(user=request.user)
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except Exception:
            return JsonResponse({'status': 'error', 'message': 'Invalid data.'})
        address_obj = None
        if data.get('address_id'):
            try:
                address_obj = Address.objects.get(id=data['address_id'], user=request.user)
            except Address.DoesNotExist:
                return JsonResponse({'status': 'error', 'message': 'Address not found.'})
        else:
            # Check if address already exists for user
            addr_fields = ['name', 'location', 'mobile', 'address']
            addr_data = {f: data.get(f, '').strip() for f in addr_fields}
            if not all(addr_data.values()):
                return JsonResponse({'status': 'error', 'message': 'All address fields required.'})
            address_obj, created = Address.objects.get_or_create(user=request.user, **addr_data)
        # Now use address_obj for order
        required = ['payment']
        if not all(data.get(f) for f in required):
            return JsonResponse({'status': 'error', 'message': 'Payment method required.'})
        from .models import Order
        order_id = get_random_string(10).upper()
        order = Order.objects.create(
            user=request.user,
            name=address_obj.name,
            location=address_obj.location,
            mobile=address_obj.mobile,
            address=address_obj.address,
            notes=data.get('notes',''),
            payment_method=data['payment'],
            total=final_total,
            order_code=order_id,
        )
        # Save order items
        from .models import OrderItem
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                quantity=cart_item.quantity,
                price=cart_item.product.price
            )
        # Clear the cart after order is created
        CartItem.objects.filter(user=request.user).delete()
        return JsonResponse({'status': 'success', 'order_id': order_id})
    # Razorpay order creation for direct widget integration
    razorpay_order_id = None
    razorpay_key_id = None
    if cart_items:
        import razorpay
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        order_data = {
            'amount': int(final_total * 100),  # Amount in paise
            'currency': 'INR',
            'payment_capture': 1
        }
        razorpay_order = client.order.create(order_data)
        razorpay_order_id = razorpay_order['id']
        razorpay_key_id = settings.RAZORPAY_KEY_ID
    return render(request, 'checkout.html', {
        'cart_items': cart_items,
        'total_price': total_price,
        'discount': discount,
        'delivery_fee': delivery_fee,
        'gst': gst,
        'final_total': final_total,
        'addresses': addresses,
        'razorpay_order_id': razorpay_order_id,
        'razorpay_key_id': razorpay_key_id,
    })

def order_success_view(request, order_id):
    from .models import Order
    from django.shortcuts import get_object_or_404
    order = get_object_or_404(Order, order_code=order_id, user=request.user)
    # Dummy values for now
    billing_time = order.created_at.strftime('%d-%m-%Y %I:%M %p')
    loading_time = order.created_at.strftime('%d-%m-%Y %I:%M %p')
    expected_date = (order.created_at).strftime('%d-%m-%Y 12:00 A.M')
    if not hasattr(order, 'tracking_id'):
        tracking_id = order.order_code[:2] + 'vfd' + order.order_code[-3:]
    else:
        tracking_id = getattr(order, 'tracking_id', order.order_id)
    # You can add product_img_url to order context if needed
    return render(request, 'order_success.html', {
        'order': order,
        'billing_time': billing_time,
        'loading_time': loading_time,
        'expected_date': expected_date,
        'tracking_id': tracking_id,
        'show_invoice': True,
    })

# PDF invoice generation view
from django.contrib.auth.decorators import login_required
@login_required
def download_invoice(request, order_id):
    from .models import Order, CartItem
    order = Order.objects.get(order_code=order_id, user=request.user)
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=(595, 842))  # A4 size
    # Decorative curves at bottom using path
    from reportlab.lib.units import mm
    path1 = p.beginPath()
    p.setFillColorRGB(0.85, 0.85, 0.85)
    path1.moveTo(0, 0)
    path1.curveTo(100, 60, 300, 40, 595, 80)
    path1.lineTo(595, 0)
    path1.close()
    p.drawPath(path1, fill=1, stroke=0)

    path2 = p.beginPath()
    p.setFillColorRGB(0.22, 0.22, 0.22)
    path2.moveTo(0, 0)
    path2.curveTo(200, 100, 400, 60, 595, 120)
    path2.lineTo(595, 0)
    path2.close()
    p.drawPath(path2, fill=1, stroke=0)
    table_top = 630
    row_height = 25
    # Header
    p.setFont("NotoSans", 36)
    p.setFillColorRGB(0.22, 0.22, 0.22)
    p.drawString(40, 760, "INVOICE")
    # Invoice number
    p.setFont("NotoSans", 12)
    p.drawRightString(555, 800, f"NO. {order.order_code}")
    # Date
    p.setFont("NotoSans", 13)
    p.drawString(40, 740, "Date:")
    p.setFont("NotoSans", 13)
    p.drawString(90, 740, order.created_at.strftime('%d %B, %Y'))
    # Info columns
    p.setFont("NotoSans", 13)
    p.drawString(40, 715, "Billed to:")
    p.drawString(220, 715, "From:")
    p.setFont("NotoSans", 12)
    p.drawString(40, 700, order.name)
    p.drawString(40, 685, order.address)
    p.drawString(40, 670, getattr(order, 'email', ''))
    p.drawString(220, 700, "Cheri Bakery")
    p.drawString(220, 685, "123 Bakery St., Your City")
    p.drawString(220, 670, "info@cheribakery.com")
    # Table header
    p.setFont("NotoSans", 12)
    p.setFillColorRGB(0.85, 0.85, 5)
    p.rect(40, table_top, 515, row_height, fill=1, stroke=0)
    p.setFillColorRGB(0.22, 0.22, 0.22)
    p.drawString(50, table_top + 8, "Item")
    p.drawString(250, table_top + 8, "Quantity")
    p.drawString(350, table_top + 8, "Price")
    p.drawString(470, table_top + 8, "Amount")
    # Table rows
    order_items = order.items.all()
    y = table_top - row_height
    p.setFont("NotoSans", 12)
    for item in order_items:
        p.setFillColorRGB(1, 1, 1)
        p.rect(40, y, 515, row_height, fill=1, stroke=0)
        p.setFillColorRGB(0.22, 0.22, 0.22)
        p.drawString(50, y + 8, item.product.name)
        p.drawString(250, y + 8, str(item.quantity))
        p.drawString(350, y + 8, f"\u20B9{item.price}")
        p.drawString(470, y + 8, f"\u20B9{item.price * item.quantity}")
        y -= row_height
    # Total row
    p.setStrokeColorRGB(0.85, 0.85, 0.85)
    p.setLineWidth(1)
    p.line(40, y, 555, y)
    p.setFont("NotoSans", 13)
    p.drawRightString(470, y - 20, "Total")
    p.setFont("NotoSans", 14)
    p.drawString(470, y - 20, f"\u20B9{order.total}")
    # Payment method and note
    p.setFont("NotoSans", 12)
    p.drawString(40, y - 60, "Payment method:")
    p.setFont("NotoSans", 12)
    p.drawString(160, y - 60, order.payment_method.capitalize())
    p.setFont("NotoSans", 12)
    p.drawString(40, y - 80, "Note:")
    p.setFont("NotoSans", 12)
    p.drawString(90, y - 80, "Thank you for choosing us!")
    p.showPage()
    p.save()
    buffer.seek(0)
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename=invoice_{order.order_code}.pdf'
    return response

def cart_count_view(request):
    from .models import CartItem
    if request.user.is_authenticated:
        count = CartItem.objects.filter(user=request.user).count()
    else:
        count = 0
    return JsonResponse({'cart_count': count})

def cart_view(request):
    from .models import CartItem
    cart_items = CartItem.objects.filter(user=request.user).select_related('product')
    total = sum(item.product.price * item.quantity for item in cart_items)
    return render(request, 'cart.html', {'cart_items': cart_items, 'total': total})

def product_detail_view(request, product_id):
    from .models import Product
    from django.shortcuts import get_object_or_404
    product = get_object_or_404(Product, id=product_id)
    related_products = Product.objects.filter(category=product.category).exclude(id=product.id)[:3]
    return render(request, 'product_detail.html', {'product': product, 'related_products': related_products})

def category_detail_view(request, slug):
    from .models import ProductCategory, Wishlist
    from django.shortcuts import get_object_or_404
    category = get_object_or_404(ProductCategory, name__iexact=slug.replace('-', ' '))
    products = list(category.products.all())
    user = request.user
    if user.is_authenticated:
        wished_ids = set(Wishlist.objects.filter(user=user, product__in=products).values_list('product_id', flat=True))
        for p in products:
            p.is_wishlisted = p.id in wished_ids
    else:
        for p in products:
            p.is_wishlisted = False
    return render(request, 'category_detail.html', {'category': category, 'products': products})

from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
@login_required
def toggle_wishlist(request):
    from .models import Product, Wishlist
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Product not found.'}, status=404)
        wishlist, created = Wishlist.objects.get_or_create(user=request.user, product=product)
        if not created:
            wishlist.delete()
            return JsonResponse({'status': 'success', 'action': 'removed'})
        return JsonResponse({'status': 'success', 'action': 'added'})
    return JsonResponse({'status': 'error', 'message': 'Invalid request.'}, status=400)

@login_required
def my_wishlist_view(request):
    from .models import Wishlist
    wishlist_items = Wishlist.objects.filter(user=request.user).select_related('product').order_by('-created_at')
    products = [item.product for item in wishlist_items]
    return render(request, 'wishlist.html', {'products': products})

@login_required
def remove_all_wishlist(request):
    from .models import Wishlist
    if request.method == 'POST':
        Wishlist.objects.filter(user=request.user).delete()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'status': 'error', 'message': 'Invalid request.'}, status=400)

def about_view(request):
    return render(request, 'about.html')

def blog_view(request):
    return render(request, 'blog.html')

from .models import ContactMessage
from django.views.decorators.csrf import csrf_protect

@csrf_protect
def contact_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()
        if not name or not email or not phone or not subject or not message:
            return render(request, 'contact.html', {'error': 'All fields are required.'})
        if not phone.isdigit() or not (10 <= len(phone) <= 15):
            return render(request, 'contact.html', {'error': 'Enter a valid phone number.'})
        contact = ContactMessage.objects.create(
            name=name, email=email, phone=phone, subject=subject, message=message, delivered=True
        )
        contact.save()
        return render(request, 'contact.html', {'success': 'Your message has been sent successfully!'})
    return render(request, 'contact.html')

@csrf_protect
def login_view(request):
    from django.utils.http import urlencode
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        if not email or not password:
            return render(request, 'login.html', {'error': 'Both fields are required.'})
        user = authenticate(request, username=email, password=password)
        if user is not None:
            login(request, user)
            # Pass success message to home page
            params = urlencode({'success': 'Login successful!'})
            return redirect('/?' + params)
        else:
            return render(request, 'login.html', {'error': 'Invalid credentials.'})
    # If coming from logout redirect, show success message
    success = request.GET.get('success')
    return render(request, 'login.html', {'success': success} if success else None)

@csrf_protect
def register_view(request):
    from django.utils.http import urlencode
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        if not email or not password or not confirm_password:
            return render(request, 'register.html', {'error': 'All fields are required.'})
        if password != confirm_password:
            return render(request, 'register.html', {'error': 'Passwords do not match.'})
        if User.objects.filter(username=email).exists():
            return render(request, 'register.html', {'error': 'User already exists.'})
        user = User.objects.create_user(username=email, email=email, password=password)
        user.save()
        params = urlencode({'success': 'Registration successful! Please login.'})
        return redirect('/login/?' + params)
    return render(request, 'register.html')

from django.contrib.auth import logout

def logout_view(request):
    if request.method == 'POST':
        logout(request)
        from django.utils.http import urlencode
        params = urlencode({'success': 'Logout successful!'})
        return redirect('/login/?' + params)
    return redirect('/')

def index(request):
    return render(request, 'index.html')

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import os
font_path = os.path.join(settings.BASE_DIR, 'NotoSans-Regular.ttf')
pdfmetrics.registerFont(TTFont('NotoSans', font_path))

from django.http import JsonResponse
from .models import Order

def order_status_api(request, order_id):
    if not request.user.is_authenticated:
        return JsonResponse({'status': 'error', 'message': 'Login required.'})
    try:
        order = Order.objects.get(order_code=order_id, user=request.user)
        return JsonResponse({'status': 'success', 'delivery_status': order.delivery_status})
    except Order.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': 'Order not found.'})
