from django.urls import path

from . import accounting as a
from . import crm as c
from . import finance as f
from . import imports as im
from . import orders as o
from . import settings_admin as st
from . import masters_admin as ma
from . import priceindex_admin as pi
from . import prorab_admin as pr
from . import catalog_admin as ca
from . import reports as r
from . import views as v

urlpatterns = [
    path('login', v.AdminLogin.as_view()),
    path('logout', v.AdminLogout.as_view()),
    path('me', v.AdminMe.as_view()),
    path('sellers', v.Sellers.as_view()),
    path('sellers/<int:pk>', v.SellerDetail.as_view()),
    path('sellers/<int:pk>/phone', v.SellerPhone.as_view()),
    path('commission-levels', v.Levels.as_view()),
    path('roles', v.Roles.as_view()),
    path('staff', v.StaffUsers.as_view()),
    path('seller-applications', v.Applications.as_view()),
    path('seller-applications/<int:pk>', v.ApplicationDetail.as_view()),
    path('complaints', v.Complaints.as_view()),
    path('complaints/<int:pk>', v.ComplaintDetail.as_view()),
    path('audit', v.Audit.as_view()),
    path('settings', st.Settings.as_view()),
    path('orders', o.AdminOrders.as_view()),
    path('orders/<int:pk>/refund', o.AdminRefund.as_view()),
    path('orders/<int:pk>/courier-delivered', o.AdminCourierDelivered.as_view()),
    path('catalog/duplicates', ca.Duplicates.as_view()),
    path('masters', ma.Masters.as_view()),
    path('masters/<int:pk>', ma.MasterDetail.as_view()),
    path('price-index/items', pi.Items.as_view()),
    path('price-index/items/<int:pk>', pi.ItemDetail.as_view()),
    path('price-index/run', pi.Run.as_view()),
    path('price-index/post', pi.WeeklyPost.as_view()),
    path('prorabs', pr.Prorabs.as_view()),
    path('prorabs/<int:pk>', pr.ProrabDetail.as_view()),
    path('prorab-payouts', pr.ProrabPayouts.as_view()),
    path('prorab-payouts/<int:pk>', pr.ProrabPayouts.as_view()),
    path('catalog/duplicates/scan', ca.DuplicateScan.as_view()),
    path('catalog/duplicates/<int:pk>', ca.DuplicateDecide.as_view()),
    path('payouts', v.Payouts.as_view()),
    path('payouts/<int:pk>', v.Payouts.as_view()),
    path('ai-usage', v.AIUsageView.as_view()),
    path('legal', v.Legal.as_view()),
    path('categories', v.AdminCategories.as_view()),
    path('norms', v.AdminNorms.as_view()),
    path('categories/<slug:slug>', v.AdminCategoryText.as_view()),
    path('categories/<slug:slug>/describe', v.AdminCategoryDescribe.as_view()),
    path('analytics/revenue', r.Revenue.as_view()),
    path('analytics/sellers', r.SellerQuality.as_view()),
    path('analytics/bypass', r.BypassFlags.as_view()),
    path('analytics/funnel', r.Funnel.as_view()),
    path('reviews', r.AdminReviews.as_view()),
    path('reviews/<int:pk>', r.AdminReviews.as_view()),
    path('export/<slug:kind>', r.Export.as_view()),
    path('overview', r.Overview.as_view()),
    path('accounting/overview', a.Overview.as_view()),
    path('accounting/deals', a.Deals.as_view()),
    path('accounting/deals/<int:pk>/confirm', a.DealConfirm.as_view()),
    path('accounting/payouts', a.PayOut.as_view()),
    path('accounting/documents', a.Documents.as_view()),
    path('accounting/documents/act', a.AgentAct.as_view()),
    path('accounting/documents/<int:pk>', a.DocumentDetail.as_view()),
    path('accounting/documents/<int:pk>/storno', a.DocumentStorno.as_view()),
    path('accounting/documents/<int:pk>/einvoice-status', a.DocumentEinvoice.as_view()),
    path('accounting/documents/<int:pk>/<slug:fmt>', a.DocumentFile.as_view()),
    path('accounting/export/<slug:fmt>', a.Export.as_view()),
    path('accounting/discrepancies', a.Discrepancies.as_view()),
    path('accounting/discrepancies/<int:pk>/resolve', a.DiscrepancyResolve.as_view()),
    path('accounting/settings', a.AccSettings.as_view()),
    path('accounting/sellers', a.SellerRequisites.as_view()),
    path('accounting/sellers/<int:pk>', a.SellerRequisites.as_view()),
    path('model', f.FinancialModel.as_view()),
    path('imports', im.Imports.as_view()),
    path('imports/<int:pk>', im.ImportDetail.as_view()),
    path('imports/<int:pk>/confirm', im.ImportConfirm.as_view()),
    path('imports/<int:pk>/images', im.ImportImages.as_view()),
    path('crm', c.Overview.as_view()),
    path('crm/test', c.TestEvent.as_view()),
    path('crm/events/<int:pk>/resend', c.Resend.as_view()),
]
