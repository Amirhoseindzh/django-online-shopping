from .models import Post
from django.views.generic.base import ContextMixin


class LatestPostsMixin(ContextMixin):
    """Mixin to add latest posts to context"""

    def get_context_data(self, **kwargs):
        context = super(LatestPostsMixin, self).get_context_data(**kwargs)
        try:
            context["latest_posts_list"] = Post.objects.all()
        except Exception:
            context["latest_posts_list"] = []
        return context
