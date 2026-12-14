from django.urls import path

from . import views

urlpatterns = [
    path("service-areas/", views.ServiceAreas.as_view()),
    path("ride-categories/", views.RideCategories.as_view()),
    path("fare-quotes/", views.FareQuotes.as_view()),
    path("rides/", views.Rides.as_view()),
    path("rides/active/", views.ActiveRide.as_view()),
    path("realtime/tickets/", views.RealtimeTicket.as_view()),
    path("rides/<uuid:ride_id>/", views.RideDetail.as_view()),
    path("rides/<uuid:ride_id>/cancel/", views.CancelRide.as_view()),
    path("rides/<uuid:ride_id>/arriving/", views.DriverRideAction.as_view(action="arriving")),
    path("rides/<uuid:ride_id>/arrived/", views.DriverRideAction.as_view(action="arrived")),
    path("rides/<uuid:ride_id>/start/", views.DriverRideAction.as_view(action="start")),
    path("rides/<uuid:ride_id>/complete/", views.DriverRideAction.as_view(action="complete")),
    path("rides/<uuid:ride_id>/receipt/", views.RideReceipt.as_view()),
    path("driver/availability/", views.DriverAvailability.as_view()),
    path("driver/location/", views.DriverLocationView.as_view()),
    path("driver/offers/", views.DriverOffers.as_view()),
    path("driver/offers/<uuid:offer_id>/accept/", views.DriverOfferResponse.as_view(accept=True)),
    path("driver/offers/<uuid:offer_id>/reject/", views.DriverOfferResponse.as_view()),
    path("driver/earnings/", views.DriverEarnings.as_view()),
    path("payments/<uuid:payment_id>/", views.PaymentDetail.as_view()),
    path("payments/<uuid:payment_id>/cash-report/", views.CashReport.as_view()),
]
