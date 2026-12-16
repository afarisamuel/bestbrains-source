"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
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
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from school.sitemaps import (
    AnnouncementSitemap,
    EventSitemap,
    ProgramSitemap,
    StaffSitemap,
    StaticViewSitemap,
)
from school.views import robots_txt

admin.site.site_header = "Best Brains School Administration"
admin.site.site_title = "Best Brains Admin"
admin.site.index_title = "School management"

sitemaps = {
    "static": StaticViewSitemap,
    "events": EventSitemap,
    "announcements": AnnouncementSitemap,
    "programs": ProgramSitemap,
    "staff": StaffSitemap,
}

urlpatterns = [
    path("admin/", admin.site.urls),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("", include("school.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
