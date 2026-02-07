from ..models import Compare, Kala, KalaInstance


class CompareService:
    """Service for Compare operations using database"""

    MAX_ITEMS = 4  # Maximum items in compare list

    @classmethod
    def get_compare_data(cls, request):
        """Get user's compare list with product details"""
        if not request.user.is_authenticated:
            return []

        compare = (
            Compare.objects.filter(user=request.user)
            .select_related("product", "product__category", "product__brand")
            .prefetch_related(
                "product__color",
                "product__size",
                "product__material",
                "product__kala_instance",
            )
        )

        # Get product IDs
        product_ids = [c.product.pk for c in compare if c.product]

        # Get product details (KalaInstance) for price info
        product_details = KalaInstance.objects.filter(kala_id__in=product_ids)
        product_detail_map = {detail.pk: detail for detail in product_details}

        compare_data = []
        for entry in compare:
            if entry.product:
                compare_data.append(
                    {
                        "compare": entry,
                        "product": entry.product,
                        "details": product_detail_map.get(entry.product.pk),
                        "size": ", ".join(
                            str(size) for size in entry.product.size.all()
                        ),
                        "material": ", ".join(
                            m.name for m in entry.product.material.all()
                        ),
                        "color": ", ".join(c.name for c in entry.product.color.all()),
                    }
                )

        return compare_data

    @classmethod
    def add_to_compare(cls, request, product_id):
        """Add product to compare list"""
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

        # Check max items limit
        current_count = Compare.objects.filter(user=request.user).count()
        if current_count >= cls.MAX_ITEMS:
            return {
                "success": False,
                "error": f"حداکثر {cls.MAX_ITEMS} محصول قابل مقایسه است",
                "max_reached": True,
                "count": current_count,
            }

        compare_item, created = Compare.objects.get_or_create(
            user=request.user, product=product
        )

        if created:
            return {
                "success": True,
                "message": "محصول به لیست مقایسه اضافه شد",
                "action": "added",
                "count": cls.get_compare_count(request),
            }
        else:
            return {
                "success": False,
                "error": "محصول قبلاً در لیست مقایسه وجود دارد",
                "exists": True,
                "count": cls.get_compare_count(request),
            }

    @classmethod
    def remove_from_compare(cls, request, product_id=None, product_slug=None):
        """Remove product from compare list"""
        if not request.user.is_authenticated:
            return {"success": False, "error": "لطفاً ابتدا وارد شوید"}

        try:
            if product_slug:
                product = Kala.objects.get(slug=product_slug)
                product_id = product.pk

            deleted, _ = Compare.objects.filter(
                user=request.user, product_id=product_id
            ).delete()

            if deleted:
                return {
                    "success": True,
                    "message": "محصول از لیست مقایسه حذف شد",
                    "action": "removed",
                    "count": cls.get_compare_count(request),
                }
            else:
                return {"success": False, "error": "محصول در لیست مقایسه یافت نشد"}
        except Kala.DoesNotExist:
            return {"success": False, "error": "محصول یافت نشد"}

    @classmethod
    def toggle_compare(cls, request, product_id):
        """Toggle product in compare list"""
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

        compare_item = Compare.objects.filter(
            user=request.user, product=product
        ).first()

        if compare_item:
            compare_item.delete()
            return {
                "success": True,
                "message": "محصول از لیست مقایسه حذف شد",
                "action": "removed",
                "in_compare": False,
                "count": cls.get_compare_count(request),
            }
        else:
            # Check max items limit
            current_count = Compare.objects.filter(user=request.user).count()
            if current_count >= cls.MAX_ITEMS:
                return {
                    "success": False,
                    "error": f"حداکثر {cls.MAX_ITEMS} محصول قابل مقایسه است",
                    "max_reached": True,
                    "count": current_count,
                }

            Compare.objects.create(user=request.user, product=product)
            return {
                "success": True,
                "message": "محصول به لیست مقایسه اضافه شد",
                "action": "added",
                "in_compare": True,
                "count": cls.get_compare_count(request),
            }

    @classmethod
    def get_compare_count(cls, request):
        """Get compare count for user"""
        if not request.user.is_authenticated:
            return 0
        return Compare.objects.filter(user=request.user).count()

    @classmethod
    def is_in_compare(cls, request, product_id):
        """Check if product is in user's compare list"""
        if not request.user.is_authenticated:
            return False
        return Compare.objects.filter(user=request.user, product_id=product_id).exists()

    @classmethod
    def get_compare_product_ids(cls, request):
        """Get list of product IDs in user's compare list"""
        if not request.user.is_authenticated:
            return []
        return list(
            Compare.objects.filter(user=request.user).values_list(
                "product_id", flat=True
            )
        )

    @classmethod
    def clear_compare(cls, request):
        """Clear all compare items"""
        if not request.user.is_authenticated:
            return {"success": False, "error": "لطفاً ابتدا وارد شوید"}

        deleted, _ = Compare.objects.filter(user=request.user).delete()
        return {
            "success": True,
            "message": f"{deleted} محصول از لیست مقایسه حذف شد",
            "count": 0,
        }
