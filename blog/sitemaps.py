from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import BlogPost


class BlogSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8
    protocol = "https"

    def items(self):
        return BlogPost.objects.all().order_by("-updated_at")

    def location(self, obj):
        return reverse(
            "blog_detail",
            kwargs={"slug": obj.slug}
        )

    def lastmod(self, obj):
        return obj.updated_at