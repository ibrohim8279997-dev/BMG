from django.urls import path

from . import views as v

urlpatterns = [
    path('price-index', v.Index.as_view()),
    path('price-index/<slug:slug>', v.IndexItemView.as_view()),
    path('seller/price-position', v.SellerPosition.as_view()),
]
