from django.forms import ValidationError
from ..repositories.cart_repository import ICartRepository
from decimal import Decimal
from ..models import KalaInstance


class CartCalculator:
    def __init__(self, items: list[dict]):
        self.items = items

    def _d(self, value):
        """Safe Decimal conversion"""
        try:
            return Decimal(str(value))
        except:
            return Decimal(0)

    def calculate_item_totals(self, item: dict) -> dict:
        """Calculate totals for a single item"""
        price = self._d(item.get("seller_price", 0))
        discount = self._d(item.get("seller_discount", 0))
        coupon = self._d(item.get("coupon_discount", 0))
        count = self._d(item.get("count", 1))

        # Total without any discount
        total = price * count

        # Price after seller discount (per unit)
        new_price = price - discount

        # Total after seller discount
        total_after_discount = new_price * count

        # Final price after coupon
        final_price = max(total_after_discount - coupon, Decimal(0))

        return {
            "total": float(total),
            "total_after_discount": float(total_after_discount),
            "final_price": float(final_price),
            "savings": float(total - final_price),
        }

    def calculate_totals(self) -> dict:
        """Calculate totals for all items"""
        cart_total = Decimal(0)
        final_total = Decimal(0)
        total_savings = Decimal(0)
        total_coupon = Decimal(0)
        total_seller_discount = Decimal(0)

        for item in self.items:
            calc = self.calculate_item_totals(item)
            price = self._d(item.get("seller_price", 0))
            discount = self._d(item.get("seller_discount", 0))
            count = self._d(item.get("count", 1))

            cart_total += price * count
            final_total += self._d(calc["final_price"])
            total_savings += self._d(calc["savings"])
            total_coupon += self._d(item.get("coupon_discount", 0))
            total_seller_discount += discount * count

        # Calculate tax (e.g., 9%)
        tax_rate = Decimal("0.09")
        tax = final_total * tax_rate

        # Shipping cost logic
        shipping_cost = Decimal(0) if final_total > Decimal(500000) else Decimal(50000)

        # Total to pay
        to_pay = final_total + tax + shipping_cost

        return {
            # For template compatibility
            "total_before_discount": float(cart_total),
            "final_payable": float(final_total),
            "total_savings": float(total_savings),
            "coupon_discount": float(total_coupon),
            "seller_discount": float(total_seller_discount),
            "tax": float(tax),
            "shipping_cost": float(shipping_cost),
            "to_pay": float(to_pay),
            "items_count": len(self.items),
            # Legacy keys for backward compatibility
            "tPrice": float(cart_total),
            "final": float(final_total),
            "coupon": float(total_coupon),
            "sendCost": float(shipping_cost),
            "toPay": float(to_pay),
            "CFinal": float(final_total),  # For Sold model
        }


class CartService:
    def __init__(self, repository: ICartRepository):
        self.repo = repository

    def get_cart_data(self, cart_key: str):
        raw_cart = self.repo.get_cart(cart_key)  # dict of item_field -> item_data
        # Add calculated fields to each item
        cart_items = []
        for item_field, item_data in raw_cart.items():
            item_data["id"] = item_field  # Ensure ID is set

            # Calculate item-level totals
            calculator = CartCalculator([item_data])
            item_totals = calculator.calculate_item_totals(item_data)

            item_data["total"] = item_totals["total"]
            item_data["finally_price"] = item_totals["final_price"]
            item_data["savings"] = item_totals["savings"]

            cart_items.append(item_data)

        # Calculate cart totals
        totals = CartCalculator(cart_items).calculate_totals()

        return cart_items, totals

    def add_item(self, cart_id: str, item_field: str, item_data: dict):
        existing = self.repo.get_cart(cart_id).get(item_field)
        if existing:
            item_data["count"] += existing.get("count", 0)
        item_data["id"] = item_field  # Ensure ID is set
        self.repo.set_item(cart_id, item_field, item_data)

    def remove_item(self, cart_id: str, item_field: str):
        self.repo.delete_item(cart_id, item_field)

    def merge_guest_cart(self, guest_cart_id: str, user_cart_id: str):
        self.repo.merge_carts(guest_cart_id, user_cart_id)

    def update_quantity(self, cart_key: str, item_field: str, quantity: int):
        return self.repo.update_quantity(cart_key, item_field, quantity)

    def clear_cart(self, cart_key: str):
        """Clear all items from cart"""
        self.repo.clear_cart(cart_key)

    def apply_coupon(self, cart_key: str, code: str):
        """Apply coupon to all items in cart"""
        from ..models import Coupon  # Adjust import path

        coupon = Coupon.objects.filter(code__iexact=code, is_active=True).first()
        if not coupon:
            raise ValidationError("کد تخفیف نامعتبر است.")

        if hasattr(coupon, "is_expired") and coupon.is_expired():
            raise ValidationError("کد تخفیف منقضی شده است.")

        cart_items = self.repo.get_cart(cart_key)

        if not cart_items:
            raise ValidationError("سبد خرید خالی است.")

        # Calculate discount per item
        total_items = len(cart_items)

        for item_field, item_data in cart_items.items():

            discount = coupon.count / total_items

            item_data["coupon_discount"] = float(discount)
            item_data["coupon_code"] = code
            self.repo.set_item(cart_key, item_field, item_data)

        return coupon

    def remove_coupon(self, cart_key: str):
        """Remove coupon from all items"""
        cart_items = self.repo.get_cart(cart_key)

        for item_field, item_data in cart_items.items():
            item_data["coupon_discount"] = 0
            item_data.pop("coupon_code", None)
            self.repo.set_item(cart_key, item_field, item_data)

    def validate_stock(self, cart_key: str) -> list:
        """Check if all items in cart are still available"""
        errors = []
        cart_items = self.repo.get_cart(cart_key)

        for item_field, item_data in cart_items.items():
            seller = KalaInstance.objects.filter(id=item_data["seller_id"]).first()

            if not seller:
                errors.append(f"{item_data['product_name']} دیگر موجود نیست.")
                self.repo.delete_item(cart_key, item_field)
            elif seller.instock < item_data["count"]:
                errors.append(
                    f"موجودی {item_data['product_name']} به {seller.instock} عدد کاهش یافته."
                )
                item_data["count"] = seller.instock
                self.repo.set_item(cart_key, item_field, item_data)

        return errors

    def sync_prices(self, cart_key: str) -> bool:
        """Update prices if they changed since adding to cart"""
        updated = False
        cart_items = self.repo.get_cart(cart_key)

        for item_field, item_data in cart_items.items():
            seller = KalaInstance.objects.filter(id=item_data["seller_id"]).first()

            if seller and seller.price != item_data["seller_price"]:
                item_data["seller_price"] = seller.price
                item_data["seller_discount"] = seller.off
                item_data["seller_new_price"] = seller.new_price()
                self.repo.set_item(cart_key, item_field, item_data)
                updated = True

        return updated
