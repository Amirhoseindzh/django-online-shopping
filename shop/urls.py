from django.contrib.auth.views import (
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.urls import path, reverse_lazy

from .views import (
    AccountOrder,
    BrandCategory,
    BrandListView,
    BrandListViewInstock,
    CartView,
    CategoryListView,
    CategoryListViewInstock,
    CheckOutView,
    CompareView,
    KalaListView,
    PostDetailView,
    PostListView,
    SearchKala,
    WishlistView,
    about_us,
    account_dashboard,
    brands,
    check_compare_status,
    check_wishlist_status,
    compare_api,
    compare_toggle,
    contact_us,
    create_comment,
    error_404,
    error_500,
    faq,
    get_cart_items,
    kala_detail_view,
    logout_user,
    terms_and_conditions,
    track_order,
    update_cart_status,
    wishlist_api,
    wishlist_toggle,
)

urlpatterns = [
    path("", KalaListView.as_view(), name="index"),
    path("kala/<slug:kalaslug>/", kala_detail_view, name="KalaDetailView"),
    path(
        "category/<slug:catslug>/", CategoryListView.as_view(), name="CategoryListView"
    ),
    path(
        "category/<slug:catslug>/instock/",
        CategoryListViewInstock.as_view(),
        name="CategoryInstock",
    ),
    path("brands/<slug:brandslug>/", BrandListView.as_view(), name="BrandListView"),
    path(
        "brands/<slug:brandslug>/instock/",
        BrandListViewInstock.as_view(),
        name="BrandListViewInstock",
    ),
    path(
        "category/<slug:catslug>/<slug:brandslug>/",
        BrandCategory.as_view(),
        name="BrandCategory",
    ),
    # Wishlist URLs
    path("wishlist/", WishlistView.as_view(), name="wishlist"),
    path("wishlist/toggle/<int:product_id>/", wishlist_toggle, name="wishlist_toggle"),
    path(
        "wishlist/add/<int:product_id>/", wishlist_toggle, name="wishlist_add_or_remove"
    ),
    path("api/wishlist/", wishlist_api, name="wishlist_api"),
    path(
        "api/wishlist/check/<int:product_id>/",
        check_wishlist_status,
        name="check_wishlist",
    ),
    # Non-API endpoints for website
    path("wishlist_api/", wishlist_api, name="wishlist_api_endpoint"),
    path("compare_api/", compare_api, name="compare_api_endpoint"),
    # Compare URLs
    path("compare/", CompareView.as_view(), name="compare"),
    path("compare/toggle/<int:product_id>/", compare_toggle, name="compare_toggle"),
    path("compare/add/<int:product_id>/", compare_toggle, name="compare_add_or_remove"),
    path("api/compare/", compare_api, name="compare_api"),
    path(
        "api/compare/check/<int:product_id>/",
        check_compare_status,
        name="check_compare",
    ),
    path("search/", SearchKala.as_view(), name="search_kala"),
    path("about_us/", about_us, name="about-us"),
    path("dashboard/", account_dashboard, name="dashboard"),
    path("logout/", logout_user, name="logout"),
    path("orders/", AccountOrder.as_view(), name="orders"),
    path("brands/", brands, name="brands"),
    path("cart/", CartView.as_view(), name="cart"),
    path("update-cart-status/", update_cart_status, name="update_cart_status"),
    path("checkout/", CheckOutView.as_view(), name="checkout"),
    path("contact-us/", contact_us, name="contact-us"),
    path("faq/", faq, name="faq"),
    path("blog/", PostListView.as_view(), name="blog"),
    path("blog/post/<slug:slug>/", PostDetailView.as_view(), name="PostDetailView"),
    path("blog/post/<int:post_id>/comment/", create_comment, name="create_comment"),
    # path('blog/search/', search_post, name='search_post'),
    path("terms_and_conditions/", terms_and_conditions, name="terms_and_conditions"),
    path("track_order/", track_order, name="track_order"),
    path(
        "password_change/",
        PasswordChangeView.as_view(
            template_name="account-password.html",
            success_url=reverse_lazy("password_change_done"),
        ),
        name="change-password",
    ),
    path(
        "password_change/done/",
        PasswordChangeDoneView.as_view(template_name="password_change_done.html"),
        name="password_change_done",
    ),
    path("api/cart/items/", get_cart_items, name="get_cart_items"),
]


handler404 = error_404
handler500 = error_500
