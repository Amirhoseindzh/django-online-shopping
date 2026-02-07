import json
from abc import ABC, abstractmethod

from django.forms import ValidationError
from django_redis import get_redis_connection


class ICartRepository(ABC):
    @abstractmethod
    def get_cart(self, cart_id: str) -> dict:
        pass

    @abstractmethod
    def set_item(self, cart_id: str, item_field: str, item_data: dict):
        pass

    @abstractmethod
    def update_quantity(self, cart_key, item_field, quantity):
        pass

    @abstractmethod
    def delete_item(self, cart_id: str, item_field: str):
        pass

    @abstractmethod
    def merge_carts(self, source_cart_id: str, target_cart_id: str):
        pass
    
    @abstractmethod
    def clear_cart(self, cart_key: str):
        """Delete entire cart"""
        pass
    

class RedisCartRepository(ICartRepository):
    TTL = 60 * 60 * 24 * 30

    def __init__(self):
        self.redis = get_redis_connection("cart")

    def get_cart(self, cart_id: str) -> dict:
        raw = self.redis.hgetall(cart_id)
        return {k.decode(): json.loads(v) for k, v in raw.items()}

    def set_item(self, cart_id: str, item_field: str, item_data: dict):
        self.redis.hset(cart_id, item_field, json.dumps(item_data))
        self.redis.expire(cart_id, self.TTL)

    def delete_item(self, cart_id: str, item_field: str):
        self.redis.hdel(cart_id, item_field)

    def update_quantity(self, cart_key: str, item_field: str, quantity: int):
        cart = self.redis.hget(cart_key, item_field)
        if not cart:
            raise ValidationError("آیتم در سبد خرید یافت نشد.")

        data = json.loads(cart)

        # Validate quantity
        if quantity < 1:
            raise ValidationError("تعداد باید حداقل ۱ باشد.")

        data["count"] = quantity

        self.redis.hset(cart_key, item_field, json.dumps(data))
        self.redis.expire(cart_key, self.TTL)

        return data

    def merge_carts(self, source_cart_id: str, target_cart_id: str):
        source_cart = self.get_cart(source_cart_id)
        target_cart = self.get_cart(target_cart_id)

        for field, data in source_cart.items():
            if field in target_cart:
                target_cart[field]["count"] += data["count"]
            else:
                target_cart[field] = data

            self.set_item(target_cart_id, field, target_cart[field])

        self.redis.delete(source_cart_id)

    def clear_cart(self, cart_key: str):
        """Delete entire cart"""
        self.redis.delete(cart_key)
