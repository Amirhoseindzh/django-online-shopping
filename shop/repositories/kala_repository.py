from django.core.cache import cache
from django.db.models import Count

from shop.models import Brand, Cart, KalaInstance, Post


class KalaRepository:
    @staticmethod
    def get_most_sold():
        most_sold_cache_key = "most_sold_kalas"
        most_sold = cache.get(most_sold_cache_key)
        if not most_sold:
            most_sold = Cart.objects.annotate(num_kalas=Count("seller")).order_by(
                "-num_kalas"
            )
            cache.set(most_sold_cache_key, most_sold, 60 * 10)  # Cache for 10 minutes
        return most_sold

    @staticmethod
    def in_stock():
        product_in_stock_cache_key = "in_stock_products"
        instock = cache.get(product_in_stock_cache_key)
        if not instock:
            instock = KalaInstance.objects.exclude(instock=0)
            cache.set(
                product_in_stock_cache_key, instock, 60 * 10
            )  # Cache for 10 minutes
        return instock

    @staticmethod
    def brands():
        brand_cache_key = "all_brands"
        brands = cache.get(brand_cache_key)
        if not brands:
            brands = Brand.objects.all()
            cache.set(brand_cache_key, brands, 60 * 10)  # Cache for 10 minutes
        return brands

    @staticmethod
    def posts():
        post_cache_key = "all_posts"
        posts = cache.get(post_cache_key)
        if not posts:
            posts = Post.objects.all()
            cache.set(post_cache_key, posts, 60 * 10)  # Cache for 10 minutes
        return posts
