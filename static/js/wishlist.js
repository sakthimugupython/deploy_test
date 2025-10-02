document.addEventListener('DOMContentLoaded', function() {
    console.log('wishlist.js loaded');
    document.querySelectorAll('.fav-btn').forEach(function(btn) {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            const productId = this.dataset.productId;
            const icon = this.querySelector('i');
            console.log('Heart clicked for product:', productId);
            fetch('/wishlist/toggle/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': getCookie('csrftoken')
                },
                body: `product_id=${productId}`
            })
            .then(response => response.json())
            .then(data => {
                console.log('Wishlist toggle response:', data);
                if (data.status === 'success') {
                    if (data.action === 'added') {
                        icon.classList.remove('fa-regular');
                        icon.classList.add('fa-solid');
                        icon.style.color = '#dbb415';
                        showWishlistToast('Added to wishlist!');
                        console.log('Added to wishlist, icon updated');
                    } else {
                        icon.classList.remove('fa-solid');
                        icon.classList.add('fa-regular');
                        icon.style.color = '#222';
                        showWishlistToast('Removed from wishlist!');
                        console.log('Removed from wishlist, icon updated');
                        // If on /wishlist/ page, remove the card instantly
                        if (window.location.pathname.startsWith('/wishlist')) {
                            // Remove the .col-md-4.col-lg-3 parent
                            let col = btn.closest('.col-md-4.col-lg-3');
                            if (col) {
                                col.remove();
                                console.log('Product card removed from DOM');
                                // If no more cards, show empty message
                                let row = document.querySelector('.row.g-4');
                                if (row && row.querySelectorAll('.col-md-4.col-lg-3').length === 0) {
                                    row.innerHTML = '<div class="col-12 text-center text-muted">You have no products in your wishlist yet.</div>';
                                    console.log('No products left, empty message shown');
                                }
                            }
                        }
                    }
                } else if (data.status === 'error' && data.message === 'Authentication credentials were not provided.') {
                    window.location.href = '/login/?next=' + window.location.pathname;
                }
            });
        });
    });

    var removeAllBtn = document.getElementById('remove-all-btn');
    if (removeAllBtn) {
        removeAllBtn.addEventListener('click', function() {
            console.log('Remove All clicked');
            fetch('/wishlist/remove_all/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCookie('csrftoken')
                }
            })
            .then(response => response.json())
            .then(data => {
                console.log('Remove All response:', data);
                if (data.status === 'success') {
                    // Remove all product cards from the DOM
                    document.querySelectorAll('.col-md-4.col-lg-3').forEach(col => col.remove());
                    showWishlistToast('All items removed from wishlist!');
                    console.log('All wishlist cards removed from DOM');
                    // Optionally show the empty message
                    let row = document.querySelector('.row.g-4');
                    if (row) {
                        row.innerHTML = '<div class="col-12 text-center text-muted">You have no products in your wishlist yet.</div>';
                        console.log('No products left after remove all, empty message shown');
                    }
                }
            });
        });
    }
});

function showWishlistToast(message) {
    console.log('showWishlistToast called with:', message);
    let toast = document.getElementById('wishlist-toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'wishlist-toast';
        toast.className = 'toast align-items-center text-bg-warning border-0 position-fixed bottom-0 end-0 m-4';
        toast.setAttribute('role', 'alert');
        toast.setAttribute('aria-live', 'assertive');
        toast.setAttribute('aria-atomic', 'true');
        toast.innerHTML = '<div class="d-flex"><div class="toast-body fw-bold"></div><button type="button" class="btn-close me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button></div>';
        document.body.appendChild(toast);
    }
    toast.querySelector('.toast-body').textContent = message;
    let bsToast = bootstrap.Toast.getOrCreateInstance(toast, {delay: 2000});
    bsToast.show();
}

function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}
