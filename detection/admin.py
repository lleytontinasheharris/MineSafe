from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, ScanLog

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = (
        'username', 
        'email', 
        'role', 
        'employee_id', 
        'is_active',
        'date_joined'
    )
    list_filter = ('role', 'is_active', 'is_staff', 'date_joined')
    search_fields = ('username', 'email', 'employee_id', 'first_name', 'last_name')
    
    fieldsets = UserAdmin.fieldsets + (
        ('MineSafe Information', {
            'fields': ('role', 'employee_id', 'phone_number')
        }),
    )
    
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('MineSafe Information', {
            'fields': ('role', 'employee_id', 'phone_number')
        }),
    )


@admin.register(ScanLog)
class ScanLogAdmin(admin.ModelAdmin):
    list_display = (
        'user', 
        'timestamp', 
        'helmet_detected',
        'vest_detected',
        'goggles_detected',
        'gloves_detected',
        'boots_detected',
        'access_granted',
        'manual_override'
    )
    list_filter = (
        'access_granted', 
        'manual_override', 
        'timestamp',
        'helmet_detected',
        'vest_detected',
        'goggles_detected',
        'gloves_detected',
        'boots_detected'
    )
    search_fields = ('user__username', 'user__employee_id')
    readonly_fields = ('timestamp',)
    
    fieldsets = (
        ('Scan Information', {
            'fields': ('user', 'timestamp')
        }),
        ('Equipment Detection', {
            'fields': (
                'helmet_detected',
                'vest_detected',
                'goggles_detected',
                'gloves_detected',
                'boots_detected'
            )
        }),
        ('Access Control', {
            'fields': (
                'access_granted',
                'manual_override',
                'override_by',
                'override_reason'
            )
        }),
    )