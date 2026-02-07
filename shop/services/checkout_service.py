from accounts.models import Address
from .cart_services import CartService
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from ..models import (
    Cart,
    Color,
    Kala,
    KalaInstance,
    Materials,
    ProductSize,
    Sold,
    States,
)
from ..repositories.cart_repository import RedisCartRepository


class CheckoutService:
    def __init__(self):
        self.cart_service = CartService(RedisCartRepository())

    def _get_cart_key(self, request):
        """Get Redis cart key for the current user."""
        if request.user.is_authenticated:
            return f"cart:user_{request.user.id}"
        return None

    def _load_checkout_objects(self, request):
        """Load carts, totals, and default address for checkout."""
        cart_key = self._get_cart_key(request)
        
        if not cart_key:
            return None, None, None

        carts, totals = self.cart_service.get_cart_data(cart_key)

        if not carts:
            return None, None, None

        # Get default address
        default_address = Address.objects.filter(
            user=request.user, is_default=True
        ).first()

        return carts, totals, default_address

    def initialize_default_address(self, address):
        """Convert address object to form initial data."""
        if not address:
            return {}

        # Handle single Address object (not queryset)
        return {
            "postal_address": getattr(address, 'postal_address', ''),
            "postal_code": getattr(address, 'postal_code', ''),
            "city": getattr(address, 'city', ''),
            "state": address.state_id if hasattr(address, 'state_id') else getattr(address, 'state', ''),
        }

    def validate_stock(self, carts):
        """Validate all items are in stock before checkout."""
        errors = []
        
        for item in carts:
            seller_id = item.get('seller_id')
            count = item.get('count', 1)
            product_name = item.get('product_name', 'محصول')
            
            if not seller_id:
                errors.append(f"اطلاعات فروشنده برای {product_name} یافت نشد.")
                continue
            
            seller = KalaInstance.objects.filter(id=seller_id).first()
            
            if not seller:
                errors.append(f"{product_name} دیگر موجود نیست.")
            elif seller.instock < count:
                errors.append(
                    f"موجودی {product_name} کافی نیست. (موجود: {seller.instock})"
                )
        
        return errors

    def clear_cart(self, request):
        """Clear the user's cart after successful checkout."""
        cart_key = self._get_cart_key(request)
        if cart_key:
            self.cart_service.repo.clear_cart(cart_key)


class CheckoutProcessor:
    """Handles the checkout process, including order creation and stock updates."""

    def __init__(self, user, form_data, carts, totals, request=None):
        self.user = user
        self.form_data = form_data
        self.carts = carts  # List of dicts from Redis
        self.totals = totals
        self.request = request
        self.checkout_service = CheckoutService()

    def process(self):
        """Process checkout and create necessary records."""
        # Validate stock first
        stock_errors = self.checkout_service.validate_stock(self.carts)
        if stock_errors:
            raise ValidationError(" | ".join(stock_errors))

        with transaction.atomic():
            # Get state object
            state = get_object_or_404(States, id=self.form_data["state"])
            
            # Create the order (Sold record)
            sell = Sold.objects.create(
                user=self.user,
                address=self.form_data["postal_address"],
                zip_code=self.form_data["postal_code"],
                state=state,
                city=self.form_data["city"],
                total_price=int(self.totals.get("final_payable", 0)),
                shipping_fee=int(self.totals.get("shipping_cost", 0)),
                tax=int(self.totals.get("tax", 0)),
                grand_total=int(self.totals.get("to_pay", 0)),
                description=self.form_data.get("desc", ""),
            )

            # Convert Redis cart items to DB Cart and link to Sold
            db_carts = self._convert_redis_to_db_carts()
            
            # Add carts to sold and update stock
            for db_cart in db_carts:
                sell.products.add(db_cart)

            sell.save()

            # Clear Redis cart
            if self.request:
                self.checkout_service.clear_cart(self.request)

        return sell

    def _convert_redis_to_db_carts(self) -> list:
        """Convert Redis cart items to database Cart model instances."""
        db_carts = []
        
        for item in self.carts:
            # Get related objects
            product = Kala.objects.get(id=item.get('product_id'))
            seller = KalaInstance.objects.select_for_update().get(id=item.get('seller_id'))
            color = Color.objects.filter(id=item.get('color_id')).first()
            size = ProductSize.objects.filter(id=item.get('size_id')).first()
            material = Materials.objects.filter(id=item.get('material_id')).first()
            
            count = item.get('count', 1)
            
            # Validate and update stock
            if seller.instock < count:
                raise ValidationError(
                    f"محصول {item.get('product_name')} موجودی کافی ندارد."
                )
            
            seller.instock -= count
            seller.save()
            
            # Create DB Cart record (for order history)
            db_cart = Cart.objects.create(
                user=self.user,
                product=product,
                seller=seller,
                color=color,
                size=size,
                material=material,
                count=count,
                paid="T",  # Mark as paid immediately
            )
            
            db_carts.append(db_cart)
        
        return db_carts


class CartContextBuilder:
    @staticmethod
    def build(form, totals, carts, error=None):
        """Build context for checkout template."""
        if totals is None:
            totals = {}
        
        return {
            "form": form,
            "state": States.objects.all(),
            "carts": carts or [],
            # Use both new and legacy keys for compatibility
            "totalPrice": totals.get("total_before_discount", totals.get("tPrice", 0)),
            "finalPrice": totals.get("final_payable", totals.get("final", 0)),
            "tax": totals.get("tax", 0),
            "coupon": totals.get("coupon_discount", totals.get("coupon", 0)),
            "sendCost": totals.get("shipping_cost", totals.get("sendCost", 0)),
            "toPay": totals.get("to_pay", totals.get("toPay", 0)),
            "items_count": totals.get("items_count", 0),
            "is_authenticated": True,
            "usr": getattr(form, 'user', None) if form else None,
            "error": error,
        }