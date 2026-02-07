from shop.models import Sold, Cart


def get_sold_data(sold_queryset):
    """Extracts sold order details, including human-readable status."""
    return [
        {
            "id": order.id,
            "grand_total": order.grand_total,
            "send_status": order.get_send_status_display(),
            "created_at": order.created_at,
            "zip_code": order.zip_code,
            "state": order.state.name,
            "city": order.city,
            "follow_up_code": order.follow_up_code,
        }
        for order in sold_queryset
    ]


def get_cart_items(cart_queryset):
    """Extracts cart item details."""
    return [
        {
            "product": item.product.name,
            "seller": item.seller if item.product else "Unknown Seller",
            "count": item.count,
        }
        for item in cart_queryset
    ]


class OrderService:
    @classmethod
    def get_order_data(cls, request):
        sold_orders = (
            Sold.objects.filter(user=request.user)
            .prefetch_related("products")
            .order_by("-created_at")
        )
        cart_items = Cart.objects.select_related("product").filter(
            user=request.user, paid="T"
        )

        sold_data = get_sold_data(sold_orders)
        cart_data = get_cart_items(cart_items)

        return sold_data, cart_data
