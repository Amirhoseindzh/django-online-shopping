import json
import operator
import uuid
from functools import reduce

from django.contrib import messages
from django.contrib.auth import get_user_model, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, Case, Count, F, IntegerField, Q, When
from django.db.models.functions import Cast, Round
from django.forms import ValidationError
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import DetailView, ListView, View

from .decorators import check_wishlist_compare_cart
from .forms import CheckoutForm, CommentForm, PriceFilter
from .mixins import LatestPostsMixin
from .models import (
    Brand,
    Cart,
    Color,
    Compare,
    ContactUs,
    Kala,
    KalaCategory,
    KalaInstance,
    Materials,
    Post,
    PostComments,
    ProductComments,
    ProductSize,
    Rating,
    WishList,
    ProductSize,
)
from .repositories.cart_repository import RedisCartRepository
from .repositories.kala_repository import KalaRepository
from .services.cart_services import CartService
from .services.checkout_service import (
    CartContextBuilder,
    CheckoutProcessor,
    CheckoutService,
)
from .services.compare_service import CompareService
from .services.kala_service import KalaService
from .services.order_service import OrderService
from .services.wishlist_service import WishlistService

User = get_user_model()


class KalaListView(ListView):
    model = Kala
    context_object_name = "kala"
    template_name = "index.html"
    paginate_by = 12
    service = KalaService()

    def get_queryset(self):
        """Annotate queryset with average rating and review count."""
        qs = super().get_queryset()
        return self._annotate_ratings(qs)

    def _annotate_ratings(self, qs):
        """Helper to add avg_rating, active_stars, review_count to each product."""

        qs = qs.annotate(
            avg_rating=Avg("ratings__score"),
            review_count=Count("ratings", distinct=True),
        )
        # Compute active_stars (rounded int from avg)
        qs = qs.annotate(
            active_stars=Case(
                When(
                    avg_rating__isnull=False, then=Cast(F("avg_rating"), IntegerField())
                ),
                default=0,
                output_field=IntegerField(),
            )
        )
        return qs

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("account_login")  # Redirect to login if not authenticated

        return redirect(request.META.get("HTTP_REFERER", "/"))

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(self.service.get_common_context())
        return context


@login_required
def add_or_remove(request, model, kala_id, message: str) -> HttpResponse:
    """add if product is not exists else remove from model"""
    try:
        product = model.objects.filter(user=request.user, product_id=kala_id)
        if product:
            product.delete()
        else:
            model.objects.create(user=request.user, product_id=kala_id)
        return redirect(request.META.get("HTTP_REFERER"))
    except Kala.DoesNotExist:
        return HttpResponse(message)


@check_wishlist_compare_cart
def kala_detail_view(request, kalaslug: str) -> HttpResponse:
    """show product detail in product page"""
    k = get_object_or_404(Kala, slug=kalaslug)
    all_kala = Kala.objects.filter(category=k.category)
    comments = ProductComments.objects.filter(kala=k)

    # Filter in-stock instances and set default instance for pre-selected values
    instance = KalaInstance.objects.filter(kala=k, instock__gt=0)
    first_inst = instance.first() if instance else None

    if request.method == "POST":
        if "addComment" in request.POST:
            text = request.POST.get("text", "")
            ProductComments.objects.create(writer=request.user, body=text, Kala=k)

        elif "addWishlist" in request.POST:
            kala_id = request.POST.get("kala")
            return add_or_remove(request, WishList, kala_id, "کالا مورد نظر موجود نیست")

        elif "addCompare" in request.POST:
            kala_id = request.POST.get("kala")
            return add_or_remove(request, Compare, kala_id, "کالا مورد نظر موجود نیست")

    context = {
        "kala": k,
        "Allkala": all_kala,
        "comments": comments,
        "inst": instance,
        "is_authenticated": request.user.is_authenticated,
        "finst": first_inst,
        "in_wishlist": request.in_wishlist,
        "in_compare": request.in_compare,
        "in_cart": request.in_cart,
    }
    return render(request, "product.html", context)


@csrf_exempt
def update_cart_status(request) -> JsonResponse:
    """API to add/remove items from cart"""
    if request.method != "POST":
        return JsonResponse({"success": False, "error": "روش درخواست نامعتبر است."})

    repo = RedisCartRepository()
    service = CartService(repo)

    try:
        data = json.loads(request.body)
        slug = data.get("slug")
        add_to_cart = data.get("addToCart")
        quantity = int(data.get("quantity", 1))

        color_id = data.get("color")
        size_id = data.get("size")
        material_id = data.get("material")
        seller_id = data.get("seller")

        product = Kala.objects.filter(slug=slug).first()
        if not product:
            return JsonResponse({"success": False, "error": "محصول یافت نشد."})

        color = Color.objects.filter(id=color_id).first() or product.color.first()
        size = ProductSize.objects.filter(id=size_id).first() or product.size.first()
        material = (
            Materials.objects.filter(id=material_id).first() or product.material.first()
        )
        seller = (
            KalaInstance.objects.filter(id=seller_id).first()
            or product.kala_instance.first()
        )

        if not all([color, size, material, seller]):
            return JsonResponse(
                {"success": False, "error": "تنوع معتبر برای این محصول یافت نشد."}
            )

        # Cart ID
        if request.user.is_authenticated:
            cart_id = f"cart:user_{request.user.id}"
        else:
            cart_cookie = request.COOKIES.get("cart_id")
            if cart_cookie:
                cart_id = f"cart:{cart_cookie}"
            else:
                guest_id = f"guest_{uuid.uuid4().hex}"
                cart_id = f"cart:{guest_id}"

        item_field = f"{product.pk}:{color.pk}:{size.pk}:{material.pk}:{seller.pk}"
        item_data = {
            "id": item_field,
            "product_id": product.pk,
            "product_slug": product.slug,
            "product_name": product.name,
            "color_id": color.pk,
            "color_name": color.name,
            "product_image": product.pic0.url,
            "size_id": size.pk,
            "size": size.size_no,
            "material_id": material.pk,
            "material_name": material.name,
            "seller_id": seller.pk,
            "seller_name": (
                seller.seller.username if hasattr(seller, "seller") else "فروشگاه"
            ),
            "count": quantity,
            "seller_price": float(seller.price),
            "seller_discount": float(seller.off),
            "seller_new_price": float(seller.new_price()),
            "coupon_discount": 0,
        }

        if add_to_cart:
            service.add_item(cart_id, item_field, item_data)
        else:
            service.remove_item(cart_id, item_field)

        response = JsonResponse(
            {"success": True, "message": "عملیات با موفقیت انجام شد."}
        )

        if not request.user.is_authenticated:
            response.set_cookie(
                "cart_id",
                cart_id.split(":")[1],
                max_age=60 * 60 * 24 * 30,
                httponly=True,
                samesite="Lax",
            )

        return response

    except Exception as e:
        print("Cart Update Error:", e)
        return JsonResponse({"success": False, "error": "خطای داخلی سرور."})


def category_or_instock_slugger(category_slug: str) -> tuple:
    """Return kalas queryset and category based on slug"""
    category = get_object_or_404(KalaCategory, slug=category_slug)
    kalas = category.Category.all()
    return kalas, category


def just_in_stock(kalas: list) -> list:
    """Return a QuerySet of `Kala` that have at least one in-stock instance.

    Accepts a QuerySet or iterable of Kala objects. Prefer QuerySet input
    so filtering happens in the DB (recommended)."""
    try:
        # If kalas is a QuerySet (or supports .filter), do efficient DB filter
        return kalas.filter(kala_instance__instock__gt=0).distinct()
    except Exception:
        # Fallback: iterate and build list of objects
        kalas_list = []
        for i in kalas:
            if i.kala_instance.filter(instock__gt=0).exists():
                kalas_list.append(i)
        return kalas_list


class BaseProductListView(ListView):
    """Base view for product listing with common functionality"""

    model = Kala
    context_object_name = "kalas"
    template_name = "shop-grid.html"
    paginate_by = 12

    def _annotate_ratings(self, qs):
        """Helper to add avg_rating, active_stars, review_count to each product."""
        qs = qs.annotate(
            avg_rating=Avg("ratings__score"),
            review_count=Count("ratings", distinct=True),
        )
        qs = qs.annotate(
            active_stars=Case(
                When(avg_rating__isnull=False, then=Round(F("avg_rating"))),
                default=0,
                output_field=IntegerField(),
            )
        )
        return qs

    def apply_price_filter(self, qs):
        """Filter by price range."""
        min_price = self.request.GET.get("minPrice")
        max_price = self.request.GET.get("maxPrice")

        if min_price:
            try:
                qs = qs.filter(kala_instance__price__gte=int(min_price))
            except ValueError:
                pass

        if max_price:
            try:
                qs = qs.filter(kala_instance__price__lte=int(max_price))
            except ValueError:
                pass

        return qs.distinct()

    def apply_brand_filter(self, qs):
        """Filter by brand(s)"""
        brands = self.request.GET.getlist("brand")
        if brands:
            qs = qs.filter(brand__slug__in=brands)
        return qs

    def apply_color_filter(self, qs):
        """Filter by color(s)"""
        colors = self.request.GET.getlist("color")
        if colors:
            qs = qs.filter(color__id__in=colors)
        return qs

    def apply_size_filter(self, qs):
        """Filter by size(s)"""
        sizes = self.request.GET.getlist("size")
        if sizes:
            qs = qs.filter(size__id__in=sizes)
        return qs

    def apply_stock_filter(self, qs):
        """Filter by stock availability"""
        if self.request.GET.get("in_stock"):
            qs = qs.filter(kala_instance__instock__gt=0)
        return qs

    def apply_discount_filter(self, qs):
        """Filter by discount"""
        if self.request.GET.get("has_discount"):
            qs = qs.filter(kala_instance__off__gt=0)
        return qs

    def apply_sort(self, qs):
        """Apply sorting"""
        sort = self.request.GET.get("sort", "")
        
        sort_options = {
            "newest": "-created_at",
            "oldest": "created_at",
            "price_low": "kala_instance__price",
            "price_high": "-kala_instance__price",
            "name_asc": "name",
            "name_desc": "-name",
            "popular": "-sold_count",
            "rating": "-avg_rating",
        }
        
        if sort in sort_options:
            qs = qs.order_by(sort_options[sort])
        
        return qs

    def apply_all_filters(self, qs):
        """Apply all filters to queryset"""
        qs = self.apply_price_filter(qs)
        qs = self.apply_brand_filter(qs)
        qs = self.apply_color_filter(qs)
        qs = self.apply_size_filter(qs)
        qs = self.apply_stock_filter(qs)
        qs = self.apply_discount_filter(qs)
        qs = self._annotate_ratings(qs)
        qs = self.apply_sort(qs)
        return qs.distinct()

    def get_paginate_by(self, queryset):
        """Allow per_page to be set via GET parameter"""
        per_page = self.request.GET.get("per_page")
        if per_page:
            try:
                per_page = int(per_page)
                if per_page in [12, 24, 48, 96]:
                    return per_page
            except ValueError:
                pass
        return self.paginate_by

    def get_selected_filters(self):
        """Get currently selected filter values for template"""
        return {
            "selected_brands": self.request.GET.getlist("brand"),
            "selected_colors": self.request.GET.getlist("color"),
            "selected_sizes": self.request.GET.getlist("size"),
            "min_price": self.request.GET.get("minPrice", ""),
            "max_price": self.request.GET.get("maxPrice", ""),
            "in_stock": self.request.GET.get("in_stock", ""),
            "has_discount": self.request.GET.get("has_discount", ""),
            "sort": self.request.GET.get("sort", ""),
            "per_page": self.request.GET.get("per_page", "12"),
        }

    def get_active_filters_count(self):
        """Count active filters for badge display"""
        count = 0
        if self.request.GET.get("minPrice"):
            count += 1
        if self.request.GET.get("maxPrice"):
            count += 1
        if self.request.GET.getlist("brand"):
            count += len(self.request.GET.getlist("brand"))
        if self.request.GET.getlist("color"):
            count += len(self.request.GET.getlist("color"))
        if self.request.GET.get("in_stock"):
            count += 1
        if self.request.GET.get("has_discount"):
            count += 1
        return count

    def get_common_context(self):
        """Common context for all product list views"""
        return {
            "brands": Brand.objects.annotate(
                product_count=Count("brand")
            ).order_by("-product_count"),
            "categories": KalaCategory.objects.annotate(
                product_count=Count("Category")
            ).order_by("name"),
            "colors": Color.objects.all(),
            "sizes": ProductSize.objects.all() if hasattr(self, 'model') else [],
            "most_sold": KalaRepository.get_most_sold()[:5],
            "is_authenticated": self.request.user.is_authenticated,
            "form": PriceFilter(),
            **self.get_selected_filters(),
            "active_filters_count": self.get_active_filters_count(),
        }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(self.get_common_context())
        return context


class CategoryListView(BaseProductListView):
    """Display products in a specific category"""

    def get_queryset(self):
        # URL pattern provides `catslug` (see shop/urls.py)
        self.category = get_object_or_404(KalaCategory, slug=self.kwargs.get("catslug"))
        qs = super().get_queryset().filter(category=self.category)
        return self.apply_all_filters(qs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cate"] = self.category
        context["page_title"] = self.category.name
        return context



class CategoryListViewInstock(BaseProductListView):

    def get_queryset(self) -> list:
        slug = self.kwargs.get("catslug")
        qs, category = category_or_instock_slugger(slug)
        qs = just_in_stock(qs)
        qs = self.apply_price_filter(qs)
        qs = self._annotate_ratings(qs)
        self.category = category
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.get_common_context())
        ctx["cate"] = self.category
        return ctx


class BrandListView(BaseProductListView):  # pylint: disable=R0901
    """Display products from a specific brand"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.brand = None

    def get_queryset(self):
        # URL pattern provides `brandslug` (see shop/urls.py)
        self.brand = get_object_or_404(Brand, slug=self.kwargs.get("brandslug"))
        qs = super().get_queryset().filter(brand=self.brand)
        return self.apply_all_filters(qs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["brand"] = self.brand
        context["page_title"] = self.brand.name
        return context


class BrandListViewInstock(BaseProductListView):

    def get_queryset(self):
        self.brand = get_object_or_404(Brand, slug=self.kwargs["brandslug"])
        # Get Kala queryset for this brand and filter in-stock instances
        qs = Kala.objects.filter(brand=self.brand)
        qs = just_in_stock(qs)
        qs = self.apply_price_filter(qs)
        return self._annotate_ratings(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.get_common_context())
        ctx["brand"] = self.brand
        return ctx


class BrandCategory(BaseProductListView):

    def get_queryset(self):
        brand = get_object_or_404(Brand, slug=self.kwargs["brandslug"])
        cate = get_object_or_404(KalaCategory, slug=self.kwargs["catslug"])
        self.brand = brand
        self.category = cate
        qs = Kala.objects.filter(brand=brand, category=cate)
        qs = self.apply_price_filter(qs)
        return self._annotate_ratings(qs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(self.get_common_context())
        ctx["brand"] = self.brand
        ctx["cate"] = self.category
        return ctx


class CartView(View):
    template_name = "cart.html"
    empty_template = "cart-empty.html"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = CartService(RedisCartRepository())

    def get_cart_key(self, request):
        if request.user.is_authenticated:
            return f"cart:user_{request.user.id}"
        cart_cookie = request.COOKIES.get("cart_id")
        return f"cart:{cart_cookie}" if cart_cookie else None

    def get(self, request, *args, **kwargs):
        cart_key = self.get_cart_key(request)

        if not cart_key:
            return render(request, self.empty_template)

        # Sync prices and validate stock
        self.service.sync_prices(cart_key)
        stock_errors = self.service.validate_stock(cart_key)

        carts, totals = self.service.get_cart_data(cart_key)

        if not carts:
            return render(request, self.empty_template)

        coupon_code = None
        if carts:
            coupon_code = carts[0].get("coupon_code")

        context = {
            "carts": carts,
            "finalPrice": totals.get("total_before_discount", 0),
            "sendCost": totals.get("shipping_cost", 0),
            "coupon": totals.get("coupon_discount", 0),
            "tax": totals.get("tax", 0),
            "toPay": totals.get("to_pay", 0),
            "savings": totals.get("total_savings", 0),
            "items_count": totals.get("items_count", 0),
            "coupon_code": coupon_code,
        }

        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        cart_key = self.get_cart_key(request)

        if not cart_key:
            messages.error(request, "سبد خرید یافت نشد.")
            return redirect(reverse("cart"))

        try:
            if "update" in request.POST:
                item_field = request.POST.get("cart_id")
                quantity = request.POST.get("quantity")

                if not quantity:
                    raise ValidationError("تعداد را وارد کنید.")

                quantity = int(quantity)
                if quantity < 1:
                    raise ValidationError("تعداد باید حداقل ۱ باشد.")

                self.service.update_quantity(cart_key, item_field, quantity)
                messages.success(request, "تعداد با موفقیت بروزرسانی شد.")

            elif "delete" in request.POST:
                item_field = request.POST.get("cart_id")
                self.service.remove_item(cart_key, item_field)
                messages.success(request, "محصول از سبد خرید حذف شد.")

            elif "applyCoupon" in request.POST:
                code = request.POST.get("couponCode", "").strip()
                if not code:
                    raise ValidationError("کد تخفیف را وارد کنید.")
                self.service.apply_coupon(cart_key, code)
                messages.success(request, "کد تخفیف با موفقیت اعمال شد.")

            elif "removeCoupon" in request.POST:
                self.service.remove_coupon(cart_key)
                messages.success(request, "کد تخفیف حذف شد.")

        except ValidationError as e:
            messages.error(request, str(e))
        except ValueError:
            messages.error(request, "مقدار وارد شده نامعتبر است.")
        except Exception as e:
            messages.error(request, "خطایی رخ داد. لطفاً دوباره تلاش کنید.")
            print(f"Cart Error: {e}")

        return redirect(reverse("cart"))


class CheckOutView(LoginRequiredMixin, View):
    template_name = "checkout.html"
    login_url = "/login/"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.service = CheckoutService()

    def get(self, request, *args, **kwargs):
        carts, totals, default_address = self.service._load_checkout_objects(request)

        if not carts:
            messages.warning(request, "سبد خرید شما خالی است.")
            return redirect("cart")

        # Validate stock before showing checkout
        stock_errors = self.service.validate_stock(carts)
        if stock_errors:
            for error in stock_errors:
                messages.warning(request, error)

        initial_data = self.service.initialize_default_address(default_address)
        form = CheckoutForm(initial=initial_data, user=request.user)

        context = CartContextBuilder.build(form, totals, carts)
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        carts, totals, default_address = self.service._load_checkout_objects(request)

        if not carts:
            messages.error(request, "سبد خرید شما خالی است.")
            return redirect("cart")

        form = CheckoutForm(
            data=request.POST,
            user=request.user,
        )

        if not form.is_valid():
            context = CartContextBuilder.build(form, totals, carts)
            return render(request, self.template_name, context)

        processor = CheckoutProcessor(
            user=request.user,
            form_data=form.cleaned_data,
            carts=carts,
            totals=totals,
            request=request,
        )

        try:
            order = processor.process()
            messages.success(
                request, f"سفارش شما با کد پیگیری {order.follow_up_code} ثبت شد."
            )
            return HttpResponseRedirect(reverse("orders"))

        except ValidationError as e:
            form.add_error(None, str(e))
            context = CartContextBuilder.build(form, totals, carts)
            return render(request, self.template_name, context)

        except Exception as e:
            print(f"Checkout Error: {e}")
            messages.error(request, "خطایی در ثبت سفارش رخ داد. لطفاً دوباره تلاش کنید.")
            context = CartContextBuilder.build(form, totals, carts)
            return render(request, self.template_name, context)


class PostListView(ListView):
    model = Post
    template_name = "blog-classic.html"
    paginate_by = 5

    def get_context_data(self, **kwargs):
        context = super(PostListView, self).get_context_data(**kwargs)
        post = Post.objects.all()
        context.update({"posts": post})
        return context


class PostDetailView(LatestPostsMixin, DetailView):
    model = Post
    template_name = "post.html"
    slug_field = "slug"
    slug_url_kwarg = "slug"  # The URL parameter for the slug

    def get_context_data(self, **kwargs):
        # Get the original context data from the parent class
        context = super().get_context_data(**kwargs)
        # Filter comments to show only those with status 'APPROVED'
        post = context.get("object") or context.get("post")
        if post:
            context["comments"] = post.comments.filter(
                status=PostComments.StatusChoice.APPROVED
            )
        # Add the comment form to the context
        context["form"] = CommentForm()
        return context


@login_required
def create_comment(request, post_id):
    post = get_object_or_404(Post, id=post_id)

    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            # Extract cleaned data from the form
            content = form.cleaned_data["content"]
            # Create the comment
            PostComments.objects.create(
                post=post,
                author=request.user,
                text=content,
                status=PostComments.StatusChoice.PENDING,
            )
            # Add a success message
            messages.success(request, "نظر شما ارسال شد و در صف تایید میباشد.")
            return redirect("PostDetailView", slug=post.slug)
        else:
            # Add an error message if the form is invalid
            messages.error(request, "Please correct the errors below.")

    else:
        form = CommentForm()  # An empty form for GET requests

    # Pass the form and post to the context for rendering in the template
    return render(request, "post.html", {"post": post, "form": form})


class SearchKala(BaseProductListView):
    """Display products filtered by search query"""

    def get_queryset(self):
        qs = super().get_queryset()
        
        # Search filter
        query = self.request.GET.get("search", "").strip()
        if query:
            query_list = query.split()
            qs = qs.filter(
                reduce(operator.and_, (Q(name__icontains=q) for q in query_list))
            )
        
        return self.apply_all_filters(qs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        search_query = self.request.GET.get("search", "")
        context["search_query"] = search_query
        context["page_title"] = f'نتایج جستجو: "{search_query}"' if search_query else "جستجو"
        return context


class CompareView(LoginRequiredMixin, View):
    template_name = "compare.html"

    def get(self, request, *args, **kwargs):
        compare_data = CompareService.get_compare_data(request)
        context = {
            "compare": compare_data,
            "compare_count": len(compare_data),
            "max_items": CompareService.MAX_ITEMS,
        }
        return render(request, self.template_name, context)

    def post(self, request, *args, **kwargs):
        if "delete" in request.POST:
            slug = request.POST.get("product_slug")
            product_id = request.POST.get("product_id")

            if slug:
                CompareService.remove_from_compare(request, product_slug=slug)
            elif product_id:
                CompareService.remove_from_compare(request, product_id=int(product_id))

        elif "clear" in request.POST:
            CompareService.clear_compare(request)

        return redirect(request.META.get("HTTP_REFERER", "/compare/"))


class AccountOrder(LoginRequiredMixin, ListView):
    template_name = "account-orders.html"
    context_object_name = "orders_data"
    paginate_by = 5

    def get_queryset(self) -> list:
        combined_data = []
        sold_data, cart_data = OrderService.get_order_data(self.request)

        for sold, cart in zip(sold_data, cart_data):
            combined_data.append({**sold, **cart})

        return combined_data

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context["page_title"] = "سابقه خرید"
        return context


class WishlistView(LoginRequiredMixin, View):
    template_name = "wishlist.html"

    def get(self, request):
        products, wishlist_data = WishlistService.get_user_wishlist(request)
        context = {
            "wishlist": wishlist_data,
            "detail": products,
            "wishlist_count": len(wishlist_data),
        }
        return render(request, self.template_name, context)

    def post(self, request):
        if "delete" in request.POST:
            WishlistService.remove_kala_from_wishlist(request)
        elif "clear" in request.POST:
            WishList.objects.filter(user=request.user).delete()

        return redirect(request.META.get("HTTP_REFERER", "/wishlist/"))


class RatingStarsView(View):
    model = Rating
    template_name = "main/partials/_rating_stars.html"

    def _parse_numeric(self, value, as_type=float, default=0):
        try:
            return as_type(value) if value is not None else default
        except (ValueError, TypeError):
            return default

    def _build_context_for_product(self, product_id=None, product_slug=None):
        qs = Rating.objects.all()
        if product_id:
            qs = qs.filter(product__pk=product_id)
        elif product_slug:
            qs = qs.filter(product__slug=product_slug)
        agg = qs.aggregate(avg=Avg("score"), cnt=Count("pk"))
        avg = agg.get("avg") or 0.0
        cnt = agg.get("cnt") or 0
        active_stars = int(round(avg)) if avg else 0
        return {"rating": float(avg), "reviews": int(cnt), "active_stars": active_stars}

    def get(self, request) -> HttpResponse:
        product_id = request.GET.get("product_id")
        product_slug = request.GET.get("product_slug")

        if product_id or product_slug:
            context = self._build_context_for_product(product_id, product_slug)
        else:
            rating = self._parse_numeric(request.GET.get("rating"), float, 0.0)
            reviews = self._parse_numeric(request.GET.get("reviews"), int, 0)
            active_stars = int(round(rating)) if rating else 0
            context = {
                "rating": float(rating),
                "reviews": int(reviews),
                "active_stars": active_stars,
            }

        return render(request, self.template_name, context)

    def post(self, request) -> HttpResponse:
        product_id = request.POST.get("product_id")
        product_slug = request.POST.get("product_slug")

        if product_id or product_slug:
            context = self._build_context_for_product(product_id, product_slug)
        else:
            rating = self._parse_numeric(request.POST.get("rating"), float, 0.0)
            reviews = self._parse_numeric(request.POST.get("reviews"), int, 0)
            active_stars = int(round(rating)) if rating else 0
            context = {
                "rating": float(rating),
                "reviews": int(reviews),
                "active_stars": active_stars,
            }

        return render(request, self.template_name, context)


@login_required
def wishlist_toggle(request, product_id):
    """Toggle wishlist via GET request (for simple links)"""
    result = WishlistService.toggle_wishlist(request, product_id)
    return redirect(request.META.get("HTTP_REFERER", "/"))


@login_required
def compare_toggle(request, product_id):
    """Toggle compare via GET request (for simple links)"""
    result = CompareService.toggle_compare(request, product_id)

    # Check if max reached and show message
    if not result.get("success") and result.get("max_reached"):
        # You could add a message here using Django messages framework
        from django.contrib import messages

        messages.warning(request, result.get("error"))

    return redirect(request.META.get("HTTP_REFERER", "/"))


@csrf_exempt
def wishlist_api(request):
    """API endpoint for wishlist operations"""
    if request.method == "GET":
        if not request.user.is_authenticated:
            return JsonResponse(
                {
                    "success": False,
                    "error": "لطفاً ابتدا وارد شوید",
                    "login_required": True,
                }
            )

        _, wishlist_data = WishlistService.get_user_wishlist(request)

        items = []
        for item in wishlist_data:
            product = item.get("product")
            if product:
                instance = item.get("details")
                items.append(
                    {
                        "id": product.pk,
                        "name": product.name,
                        "slug": product.slug,
                        "image": product.pic0.url if product.pic0 else "",
                        "price": float(instance.price) if instance else 0,
                        "new_price": float(instance.new_price()) if instance else 0,
                        "discount": float(instance.off) if instance else 0,
                        "instock": instance.instock if instance else 0,
                    }
                )

        return JsonResponse({"success": True, "items": items, "count": len(items)})

    elif request.method == "POST":
        if not request.user.is_authenticated:
            return JsonResponse(
                {
                    "success": False,
                    "error": "لطفاً ابتدا وارد شوید",
                    "login_required": True,
                }
            )

        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            data = request.POST

        action = data.get("action", "toggle")
        product_id = data.get("product_id")

        if not product_id:
            return JsonResponse({"success": False, "error": "شناسه محصول الزامی است"})

        product_id = int(product_id)

        if action == "add":
            result = WishlistService.add_to_wishlist(request, product_id)
        elif action == "remove":
            result = WishlistService.remove_from_wishlist(
                request, product_id=product_id
            )
        elif action == "toggle":
            result = WishlistService.toggle_wishlist(request, product_id)
        else:
            result = {"success": False, "error": "عملیات نامعتبر"}

        # Ensure in_wishlist is in response
        if "in_wishlist" not in result and result.get("success"):
            result["in_wishlist"] = WishlistService.is_in_wishlist(request, product_id)

        # Ensure count is in response
        if "count" not in result:
            result["count"] = WishlistService.get_wishlist_count(request)

        return JsonResponse(result)

    return JsonResponse({"success": False, "error": "روش نامعتبر"})


@csrf_exempt
def compare_api(request):
    """API endpoint for compare operations"""
    if request.method == "GET":
        if not request.user.is_authenticated:
            return JsonResponse(
                {
                    "success": False,
                    "error": "لطفاً ابتدا وارد شوید",
                    "login_required": True,
                }
            )

        compare_data = CompareService.get_compare_data(request)

        items = []
        for item in compare_data:
            product = item.get("product")
            if product:
                items.append(
                    {
                        "id": product.pk,
                        "name": product.name,
                        "slug": product.slug,
                        "image": product.pic0.url if product.pic0 else "",
                        "price": (
                            float(item.get("details").price)
                            if item.get("details")
                            else 0
                        ),
                    }
                )

        return JsonResponse(
            {
                "success": True,
                "items": items,
                "count": len(items),
                "max_items": CompareService.MAX_ITEMS,
            }
        )

    elif request.method == "POST":
        if not request.user.is_authenticated:
            return JsonResponse(
                {
                    "success": False,
                    "error": "لطفاً ابتدا وارد شوید",
                    "login_required": True,
                }
            )

        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            data = request.POST

        action = data.get("action", "toggle")
        product_id = data.get("product_id")

        if not product_id and action != "clear":
            return JsonResponse({"success": False, "error": "شناسه محصول الزامی است"})

        if product_id:
            product_id = int(product_id)

        if action == "add":
            result = CompareService.add_to_compare(request, product_id)
        elif action == "remove":
            result = CompareService.remove_from_compare(request, product_id=product_id)
        elif action == "toggle":
            result = CompareService.toggle_compare(request, product_id)
        elif action == "clear":
            result = CompareService.clear_compare(request)
        else:
            result = {"success": False, "error": "عملیات نامعتبر"}

        # Ensure in_compare is in response
        if "in_compare" not in result and result.get("success"):
            result["in_compare"] = CompareService.is_in_compare(request, product_id)

        # Ensure count is in response
        if "count" not in result:
            result["count"] = CompareService.get_compare_count(request)

        return JsonResponse(result)

    return JsonResponse({"success": False, "error": "روش نامعتبر"})


def check_wishlist_status(request, product_id):
    """Check if product is in wishlist"""
    in_wishlist = WishlistService.is_in_wishlist(request, product_id)
    return JsonResponse(
        {
            "in_wishlist": in_wishlist,
            "count": WishlistService.get_wishlist_count(request),
        }
    )


def check_compare_status(request, product_id):
    """Check if product is in compare"""
    in_compare = CompareService.is_in_compare(request, product_id)
    return JsonResponse(
        {"in_compare": in_compare, "count": CompareService.get_compare_count(request)}
    )


def get_cart_items(request):
    """API to get cart items"""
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
                return JsonResponse(
                    {
                        "success": True,
                        "items": [],
                        "count": 0,
                        "total": 0,
                        "total_savings": 0,
                    }
                )

        # Get items using CartService
        items, totals = service.get_cart_data(cart_id)

        return JsonResponse(
            {
                "success": True,
                "items": items,
                "count": totals.get("items_count", 0),
                "total": int(totals.get("final_payable", 0)),
                "total_savings": int(totals.get("total_savings", 0)),
            }
        )

    except Exception as e:
        print(f"Get Cart Items Error: {e}")
        return JsonResponse(
            {
                "success": False,
                "error": str(e),
                "items": [],
                "count": 0,
                "total": 0,
                "total_savings": 0,
            }
        )


@login_required
def account_dashboard(request):
    cart = Cart.objects.filter(user=request.user, paid="T")
    sold = []
    for product in cart:
        sold.append(product)

    reverse_list = sold[::-1]
    len_sold = len(reverse_list) // 2
    context = {
        "sold": reverse_list,
        "lenSold": len_sold,
    }
    return render(request, "account-dashboard.html", context)


@login_required(login_url="account_login")
def logout_user(request):
    logout(request)
    messages.success(request, (_("شما از حساب خود خارج شدید!")))
    return redirect("account_login")


def brands(request):
    context = {
        "brands": Brand.objects.all(),
    }
    return render(request, "brands.html", context)


def faq(request):
    return render(request, "faq.html")


def terms_and_conditions(request):
    return render(request, "terms-and-conditions.html")


@login_required
def track_order(request):
    return render(request, "track-order.html")


def about_us(request):
    return render(request, "about-us.html")


def contact_us(request):
    context = {}
    if request.method == "POST":
        name = request.POST["name"]
        email = request.POST["email"]
        description = request.POST["description"]
        call = ContactUs.objects.create(name=name, email=email, desc=description)
        call.save()
        context = {
            "sent": True,
        }
    return render(request, "contact-us.html", context)


def error_404(request, *args, **kwargs):
    return render(request, "404.html")


def error_500(request, *args, **kwargs):
    return render(request, "500.html")
