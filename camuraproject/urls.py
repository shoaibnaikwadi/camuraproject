"""
URL configuration for camuraproject project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from home.sitemaps import StaticViewSitemap, ProductSitemap
from django.contrib.sitemaps.views import sitemap
from django.views.generic import TemplateView
from blog.sitemaps import BlogSitemap
from django.conf import settings
from django.conf.urls.static import static
from home.sitemaps import (
    StaticViewSitemap,
    ProductSitemap,
    JobOpeningSitemap,
)


sitemaps = {
    'static': StaticViewSitemap,
    'products': ProductSitemap,
    'blog': BlogSitemap,
    "jobs": JobOpeningSitemap,

}


urlpatterns = [
    path('shoaibnaikwadi/', admin.site.urls),
    path('', include('home.urls')),
    path("blog/", include("blog.urls")),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django_sitemap'),
    path("robots.txt", TemplateView.as_view(
        template_name="robots.txt",
        content_type="text/plain"
    )),
    path("affiliate/", include("affiliates.urls")),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
