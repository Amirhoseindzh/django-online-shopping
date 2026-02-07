# context_processors.py

from ..services.wishlist_service import WishlistService
from ..services.compare_service import CompareService
from ..repositories.cart_repository import RedisCartRepository
from ..services.cart_services import CartService


def header_counts(request):
    """Context processor to provide wishlist, compare, and cart data"""
    context = {
        'wishlist_count': 0,
        'compare_count': 0,
        'wishlist_product_ids': [],
        'compare_product_ids': [],
        'cart_count': 0,
        'cart_items': [],
        'cart_total': 0,
        'cart_total_savings': 0,
    }
    
    # Wishlist & Compare (for authenticated users)
    if request.user.is_authenticated:
        try:
            context['wishlist_count'] = WishlistService.get_wishlist_count(request)
            context['compare_count'] = CompareService.get_compare_count(request)
            context['wishlist_product_ids'] = WishlistService.get_wishlist_product_ids(request)
            context['compare_product_ids'] = CompareService.get_compare_product_ids(request)
        except Exception as e:
            print(f"Wishlist/Compare Context Error: {e}")
    
    # Cart (for all users)
    try:
        cart_data = get_cart_context(request)
        context.update(cart_data)
    except Exception as e:
        print(f"Cart Context Error: {e}")
    
    return context


def get_cart_context(request):
    """Get cart data from Redis"""
    cart_context = {
        'cart_count': 0,
        'cart_items': [],
        'cart_total': 0,
        'cart_total_savings': 0,
    }
    
    try:
        repo = RedisCartRepository()
        service = CartService(repo)
        
        # Determine cart ID
        if request.user.is_authenticated:
            cart_id = f"cart:user_{request.user.id}"
        else:
            cart_cookie = request.COOKIES.get("cart_id")
            if cart_cookie:
                cart_id = f"cart:{cart_cookie}"
            else:
                return cart_context
        
        # Get cart items from Redis
        cart_items = service.get_cart_data(cart_id)
        
        if cart_items:
            cart_total = 0
            cart_total_savings = 0
            
            for item in cart_items:
                # Calculate item total if not present
                count = int(item.get('count', 1))
                new_price = float(item.get('seller_new_price', 0))
                old_price = float(item.get('seller_price', 0))
                
                item_total = new_price * count
                item_savings = (old_price - new_price) * count if old_price > new_price else 0
                
                # Add calculated fields if not present
                if 'total' not in item:
                    item['total'] = item_total
                if 'savings' not in item:
                    item['savings'] = item_savings
                if 'finally_price' not in item:
                    item['finally_price'] = item_total
                
                cart_total += item_total
                cart_total_savings += item_savings
            
            cart_context['cart_items'] = cart_items
            cart_context['cart_count'] = len(cart_items)
            cart_context['cart_total'] = cart_total
            cart_context['cart_total_savings'] = cart_total_savings
        
    except Exception as e:
        print(f"Get Cart Context Error: {e}")
    
    return cart_context