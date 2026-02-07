from ..models import WishList, Kala, KalaInstance


class WishlistService:
    """Service for Wishlist operations using database"""

    @classmethod
    def get_user_wishlist(cls, request):
        """Get user's wishlist with product details"""
        if not request.user.is_authenticated:
            return [], []

        wishlist = (
            WishList.objects.filter(user=request.user)
            .select_related("product", "product__category", "product__brand")
            .prefetch_related(
                "product__color",
                "product__size",
                "product__material",
                "product__kala_instance",
            )
        )

        # Get product IDs
        product_ids = [w.product.pk for w in wishlist if w.product]

        # Get product details (KalaInstance) for price info
        product_details = KalaInstance.objects.filter(kala_id__in=product_ids)
        product_detail_map = {detail.pk: detail for detail in product_details}

        # Build wishlist data
        wishlist_data = []
        products = []

        for entry in wishlist:
            if entry.product:
                products.append(entry.product)
                wishlist_data.append(
                    {
                        "wishlist": entry,
                        "product": entry.product,
                        "details": product_detail_map.get(entry.product.pk),
                    }
                )

        return products, wishlist_data

    @classmethod
    def add_to_wishlist(cls, request, product_id):
        """Add product to wishlist"""
        if not request.user.is_authenticated:
            return {
                "success": False,
                "error": "لطفاً ابتدا وارد شوید",
                "login_required": True,
            }

        try:
            product = Kala.objects.get(pk=product_id)
        except Kala.DoesNotExist:
            return {"success": False, "error": "محصول یافت نشد"}

        wishlist_item, created = WishList.objects.get_or_create(
            user=request.user, product=product
        )

        if created:
            return {
                "success": True,
                "message": "محصول به علاقه‌مندی‌ها اضافه شد",
                "action": "added",
                "count": cls.get_wishlist_count(request),
            }
        else:
            return {
                "success": False,
                "error": "محصول قبلاً در علاقه‌مندی‌ها وجود دارد",
                "exists": True,
                "count": cls.get_wishlist_count(request),
            }

    @classmethod
    def remove_from_wishlist(cls, request, product_id=None, product_slug=None):
        """Remove product from wishlist"""
        if not request.user.is_authenticated:
            return {"success": False, "error": "لطفاً ابتدا وارد شوید"}

        try:
            if product_slug:
                product = Kala.objects.get(slug=product_slug)
                product_id = product.pk

            deleted, _ = WishList.objects.filter(
                user=request.user, product_id=product_id
            ).delete()

            if deleted:
                return {
                    "success": True,
                    "message": "محصول از علاقه‌مندی‌ها حذف شد",
                    "action": "removed",
                    "count": cls.get_wishlist_count(request),
                }
            else:
                return {"success": False, "error": "محصول در علاقه‌مندی‌ها یافت نشد"}
        except Kala.DoesNotExist:
            return {"success": False, "error": "محصول یافت نشد"}

    @classmethod
    def toggle_wishlist(cls, request, product_id):
        """Toggle product in wishlist (add if not exists, remove if exists)"""
        if not request.user.is_authenticated:
            return {
                "success": False,
                "error": "لطفاً ابتدا وارد شوید",
                "login_required": True,
            }

        try:
            product = Kala.objects.get(pk=product_id)
        except Kala.DoesNotExist:
            return {"success": False, "error": "محصول یافت نشد"}

        wishlist_item = WishList.objects.filter(
            user=request.user, product=product
        ).first()

        if wishlist_item:
            wishlist_item.delete()
            return {
                "success": True,
                "message": "محصول از علاقه‌مندی‌ها حذف شد",
                "action": "removed",
                "in_wishlist": False,
                "count": cls.get_wishlist_count(request),
            }
        else:
            WishList.objects.create(user=request.user, product=product)
            return {
                "success": True,
                "message": "محصول به علاقه‌مندی‌ها اضافه شد",
                "action": "added",
                "in_wishlist": True,
                "count": cls.get_wishlist_count(request),
            }

    @classmethod
    def get_wishlist_count(cls, request):
        """Get wishlist count for user"""
        if not request.user.is_authenticated:
            return 0
        return WishList.objects.filter(user=request.user).count()

    @classmethod
    def is_in_wishlist(cls, request, product_id):
        """Check if product is in user's wishlist"""
        if not request.user.is_authenticated:
            return False
        return WishList.objects.filter(
            user=request.user, product_id=product_id
        ).exists()

    @classmethod
    def get_wishlist_product_ids(cls, request):
        """Get list of product IDs in user's wishlist"""
        if not request.user.is_authenticated:
            return []
        return list(
            WishList.objects.filter(user=request.user).values_list(
                "product_id", flat=True
            )
        )

    # Legacy method
    @classmethod
    def remove_kala_from_wishlist(cls, request):
        """Legacy method - Remove product from wishlist via POST"""
        product_slug = request.POST.get("product_slug")
        product_id = request.POST.get("product_id")

        if product_slug:
            return cls.remove_from_wishlist(request, product_slug=product_slug)
        elif product_id:
            return cls.remove_from_wishlist(request, product_id=int(product_id))

        return {"success": False, "error": "شناسه محصول یافت نشد"}
