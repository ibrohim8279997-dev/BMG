from django.urls import path

from . import views as v

urlpatterns = [
    path('prorab/me', v.Me.as_view()),
    path('prorab/orders', v.Orders.as_view()),
    path('prorab/ledger', v.Ledger.as_view()),
    path('prorab/payout', v.PayoutView.as_view()),
    path('estimates/<str:token>/order', v.OrderFromEstimate.as_view()),
]
