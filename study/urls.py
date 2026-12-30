from django.urls import path

from . import views as v

urlpatterns = [
    path('', v.dashboard, name='dashboard'),
    path('register/', v.register, name='register'),
    path('language/', v.set_language, name='set_language'),
    path('profile/', v.profile, name='profile'),
    path('partners/', v.partners, name='partners'),
    path('requests/', v.requests_page, name='requests'),
    path('groups/', v.groups, name='groups'),
    path('groups/<int:pk>/', v.room, name='room'),
    path('groups/<int:pk>/chat/', v.group_chat, name='group_chat'),
    path('groups/<int:pk>/version/', v.group_version, name='group_version'),
    path('partners/<int:pk>/', v.partner_space, name='partner_space'),
    path('partners/<int:pk>/chat/', v.partner_chat, name='partner_chat'),
    path('partners/<int:pk>/version/', v.partner_version, name='partner_version'),
    path('planner/', v.planner, name='planner'),
    path('focus/', v.focus, name='focus'),
    path('focus/together/', v.focus_start, name='focus_start'),
    path('focus/live/<int:pk>/', v.focus_live, name='focus_live'),
    path('focus/live/<int:pk>/state/', v.focus_state, name='focus_state'),
    path('statistics/', v.statistics, name='statistics'),
    path('leaderboard/', v.leaderboard_page, name='leaderboard'),
    path('notifications/', v.notifications, name='notifications'),
    path('notifications/feed/', v.notifications_feed, name='notifications_feed'),
    path('resources/<int:pk>/download/', v.download, name='download'),
]
