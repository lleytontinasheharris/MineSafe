from django.urls import path
from . import views

urlpatterns = [
    # Public URLs
    path('', views.home, name='home'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    
    # User/Miner URLs
    path('user/dashboard/', views.user_dashboard, name='user_dashboard'),
    path('user/scan/', views.user_scan, name='user_scan'),
    path('user/profile/', views.user_profile, name='user_profile'),
    path('user/video-feed/', views.video_feed, name='video_feed'),
    path('user/equipment-status/', views.get_equipment_status, name='equipment_status'),  # NEW
    path('user/switch-camera/', views.switch_camera, name='switch_camera'),

    # Admin URLs
    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/miners/', views.admin_miners, name='admin_miners'),
    path('admin/miners/<int:miner_id>/manage/', views.manage_miner, name='manage_miner'),
    path('admin/logs/', views.admin_logs, name='admin_logs'),
    path('admin/override/', views.admin_override, name='admin_override'),
    path('admin/settings/', views.admin_settings, name='admin_settings'),
    path('admin/export-logs/', views.export_logs, name='export_logs'),
    path('admin/monitor/',              views.admin_monitor,              name='admin_monitor'),
    path('admin/monitor/feed/',         views.admin_monitor_feed,         name='admin_monitor_feed'),
    path('admin/monitor/recent-scans/', views.admin_monitor_recent_scans, name='admin_monitor_recent_scans'),
    path('admin/monitor/pending-scans/', views.admin_monitor_pending_scans, name='admin_monitor_pending_scans'),
]