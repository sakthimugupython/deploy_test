// cart.js - AJAX Add to Cart (no yellow color)
document.addEventListener('DOMContentLoaded', function () {
    // Live price update logic
    const priceElem = document.getElementById('live-product-price');
    const basePrice = parseFloat(priceElem ? priceElem.textContent : 0);
    const weightInput = document.getElementById('selected-weight');
    const qtyInput = document.getElementById('quantity-input');
    const weightBtns = document.querySelectorAll('#weight-btn-group button');
    function updatePrice() {
        let weight = weightInput ? parseFloat(weightInput.value) : 0.5;
        let qty = qtyInput ? parseInt(qtyInput.value) : 1;
        let price = basePrice * weight * qty;
        if (priceElem) {
            priceElem.textContent = price.toFixed(2);
            priceElem.classList.add('price-highlight');
            setTimeout(() => priceElem.classList.remove('price-highlight'), 250);
        }
    }
    if (weightBtns.length) {
        weightBtns.forEach(btn => {
            btn.addEventListener('click', updatePrice);
        });
    }
    if (qtyInput) {
        qtyInput.addEventListener('input', updatePrice);
    }
    updatePrice(); // initialize

    // KG (weight) selector logic
    weightBtns.forEach(btn => {
        btn.addEventListener('click', function () {
            weightBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            if (weightInput) weightInput.value = btn.dataset.weight;
        });
    });

    const addToCartBtn = document.getElementById('add-to-cart-btn');
    if (addToCartBtn) {
        addToCartBtn.addEventListener('click', function (e) {
            e.preventDefault();
            const productId = document.querySelector('[data-product-id]')?.dataset.productId || document.querySelector('[name="product_id"]')?.value || window.PRODUCT_ID;
            const qtyInput = document.getElementById('quantity-input');
            const quantity = qtyInput ? qtyInput.value : 1;
            const weight = weightInput ? weightInput.value : 0.5;
            fetch('/cart/add/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': getCSRFToken(),
                },
                body: `product_id=${productId}&quantity=${quantity}&weight=${weight}`
            })
                .then(res => res.json())
                .then(data => {
                    showCartToast(data.message || 'Added to cart!');
                    // Update cart count badge if present and count returned
                    if (data.status === 'success') {
                        fetch('/cart/count/', {headers: {'X-Requested-With': 'XMLHttpRequest'}})
                        .then(res => res.json())
                        .then(countData => {
                            if (countData.cart_count !== undefined) {
                                let badge = document.getElementById('cart-count');
                                if (badge) badge.textContent = countData.cart_count;
                            }
                        });
                        showCartAlert('Item added to cart!');
                    }
                })
                .catch(() => {
                    showCartToast('Could not add to cart.');
                });
        });
    }
});

function getCSRFToken() {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, 10) === 'csrftoken=') {
                cookieValue = decodeURIComponent(cookie.substring(10));
                break;
            }
        }
    }
    return cookieValue;
}

function showCartAlert(message) {
    let alert = document.getElementById('cart-alert');
    if (!alert) {
        alert = document.createElement('div');
        alert.id = 'cart-alert';
        alert.className = 'alert alert-success position-fixed top-0 end-0 m-4';
        alert.style.zIndex = 2000;
        alert.style.minWidth = '200px';
        alert.innerHTML = '<span></span><button type="button" class="btn-close ms-2" data-bs-dismiss="alert" aria-label="Close"></button>';
        document.body.appendChild(alert);
    }
    alert.querySelector('span').textContent = message;
    alert.style.display = 'block';
    setTimeout(() => { alert.style.display = 'none'; }, 2000);
}

function showCartToast(message) {
    let toast = document.getElementById('cart-toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'cart-toast';
        toast.className = 'toast align-items-center text-bg-dark border-0 position-fixed bottom-0 end-0 m-4';
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        toast.innerHTML = '<div class="d-flex"><div class="toast-body fw-bold"></div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button></div>';
        document.body.appendChild(toast);
    }
    toast.querySelector('.toast-body').textContent = message;
    let bsToast = bootstrap.Toast.getOrCreateInstance(toast, { delay: 2000 });
    bsToast.show();
}
