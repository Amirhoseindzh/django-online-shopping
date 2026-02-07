import uuid

class CartIDMiddleware:
    COOKIE_NAME = "cart_id"
    COOKIE_AGE = 3600 * 24 * 30  # 30 days

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        cart_id = request.COOKIES.get(self.COOKIE_NAME)

        if not cart_id:
            cart_id = f"guest_{uuid.uuid4().hex}"
            request.new_cart_id = cart_id
        
        request.cart_id = cart_id

        response = self.get_response(request)

        if hasattr(request, "new_cart_id"):
            response.set_cookie(
                self.COOKIE_NAME,
                request.new_cart_id,
                max_age=self.COOKIE_AGE,
                httponly=True,
                samesite="Lax"
            )

        return response
