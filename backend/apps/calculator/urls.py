from django.urls import path

from . import share as sh
from . import views as v

urlpatterns = [
    path('objects', v.Objects.as_view()),
    path('calculate/preview', v.CalculatePreview.as_view()),
    path('calculate/export', v.Export.as_view()),
    path('objects/<int:pk>/calculate', v.Calculate.as_view()),
    path('estimates/share', sh.Shares.as_view()),
    path('estimates/share/<int:pk>', sh.ShareRevoke.as_view()),
    path('estimates/<str:token>', sh.SharedEstimate.as_view()),
]
