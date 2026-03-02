from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, StreamingHttpResponse
from django.db.models import Count, Q, Avg
from django.utils import timezone
from datetime import datetime, timedelta
import time
import cv2
import json

from .camera_manager import camera_manager
from .decorators import admin_required, miner_required
from .models import ScanLog, CustomUser
from .detection_utils import SafetyDetector, JPEG_QUALITY


# ─────────────────────────────────────────────
# MODULE-LEVEL SINGLETONS
# ─────────────────────────────────────────────
detector = SafetyDetector()

TARGET_FPS = 30


# ==================== PUBLIC VIEWS ====================

def home(request):
    return render(request, 'detection/home.html')


def user_login(request):
    if request.user.is_authenticated:
        if request.user.is_admin_user():
            return redirect('admin_dashboard')
        return redirect('user_dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            return redirect('admin_dashboard' if user.is_admin_user() else 'user_dashboard')
        else:
            return render(request, 'detection/login.html', {
                'error': 'Invalid username or password. Please try again.'
            })

    return render(request, 'detection/login.html')


def user_logout(request):
    logout(request)
    return redirect('home')


# ==================== MINER/USER VIEWS ====================

@miner_required
def user_dashboard(request):
    total_scans    = ScanLog.objects.filter(user=request.user).count()
    access_granted = ScanLog.objects.filter(user=request.user, access_granted=True).count()
    access_denied  = total_scans - access_granted
    recent_scans   = ScanLog.objects.filter(user=request.user).order_by('-timestamp')[:10]
    compliance_rate = round((access_granted / total_scans) * 100, 1) if total_scans > 0 else 0

    return render(request, 'detection/user_dashboard.html', {
        'user':            request.user,
        'total_scans':     total_scans,
        'access_granted':  access_granted,
        'access_denied':   access_denied,
        'compliance_rate': compliance_rate,
        'recent_scans':    recent_scans,
    })


@miner_required
def user_scan(request):
    if request.method == 'POST':
        try:
            data             = json.loads(request.body)
            equipment_status = data.get('equipment_status', {})

            helmet_ok  = equipment_status.get('helmet',  {}).get('detected', False)
            vest_ok    = equipment_status.get('vest',    {}).get('detected', False)
            goggles_ok = equipment_status.get('goggles', {}).get('detected', False)
            gloves_ok  = equipment_status.get('gloves',  {}).get('detected', False)
            boots_ok   = equipment_status.get('boots',   {}).get('detected', False)

            access_granted = all([helmet_ok, vest_ok, goggles_ok, gloves_ok, boots_ok])

            scan = ScanLog.objects.create(
                user=request.user,
                helmet_detected=helmet_ok,
                helmet_confidence=equipment_status.get('helmet', {}).get('confidence', 0.0),
                vest_detected=vest_ok,
                vest_confidence=equipment_status.get('vest', {}).get('confidence', 0.0),
                goggles_detected=goggles_ok,
                goggles_confidence=equipment_status.get('goggles', {}).get('confidence', 0.0),
                gloves_detected=gloves_ok,
                gloves_confidence=equipment_status.get('gloves', {}).get('confidence', 0.0),
                boots_detected=boots_ok,
                boots_confidence=equipment_status.get('boots', {}).get('confidence', 0.0),
                access_granted=access_granted,
                # admin_confirmed and manual_override stay False — pending admin action
            )

            missing_items = []
            if not helmet_ok:  missing_items.append('Helmet')
            if not vest_ok:    missing_items.append('Vest')
            if not goggles_ok: missing_items.append('Goggles')
            if not gloves_ok:  missing_items.append('Gloves')
            if not boots_ok:   missing_items.append('Boots')

            return JsonResponse({
                'success':        True,
                'scan_id':        scan.id,
                'access_granted': access_granted,
                'message':        'Access Granted' if access_granted else f'Access Denied - Missing: {", ".join(missing_items)}',
                'missing_items':  missing_items,
            })

        except json.JSONDecodeError as e:
            return JsonResponse({'success': False, 'error': f'Invalid JSON: {str(e)}'}, status=400)
        except Exception as e:
            import traceback
            return JsonResponse({
                'success':   False,
                'error':     str(e),
                'traceback': traceback.format_exc(),
            }, status=500)

    return render(request, 'detection/user_scan.html', {'user': request.user})


@miner_required
def user_profile(request):
    total_scans    = ScanLog.objects.filter(user=request.user).count()
    access_granted = ScanLog.objects.filter(user=request.user, access_granted=True).count()
    access_denied  = total_scans - access_granted

    if request.method == 'POST':
        user              = request.user
        user.first_name   = request.POST.get('first_name', '')
        user.last_name    = request.POST.get('last_name', '')
        user.email        = request.POST.get('email', '')
        user.phone_number = request.POST.get('phone_number', '')
        user.save()

        return render(request, 'detection/user_profile.html', {
            'user':           user,
            'success':        'Profile updated successfully!',
            'total_scans':    total_scans,
            'access_granted': access_granted,
            'access_denied':  access_denied,
        })

    return render(request, 'detection/user_profile.html', {
        'user':           request.user,
        'total_scans':    total_scans,
        'access_granted': access_granted,
        'access_denied':  access_denied,
    })


# ==================== ADMIN VIEWS ====================

@admin_required
def admin_dashboard(request):
    import json as _json

    today    = timezone.now().date()
    week_ago = today - timedelta(days=7)

    total_miners = CustomUser.objects.filter(role='miner').count()
    total_scans  = ScanLog.objects.count()

    scans_today          = ScanLog.objects.filter(timestamp__date=today)
    total_scans_today    = scans_today.count()
    access_granted_today = scans_today.filter(access_granted=True).count()
    access_denied_today  = total_scans_today - access_granted_today
    total_scans_week     = ScanLog.objects.filter(timestamp__date__gte=week_ago).count()

    system_compliance = 0
    if total_scans > 0:
        total_granted     = ScanLog.objects.filter(access_granted=True).count()
        system_compliance = round((total_granted / total_scans) * 100, 1)

    equipment_stats = {}
    for item in ('helmet', 'vest', 'goggles', 'gloves', 'boots'):
        detected = ScanLog.objects.filter(**{f'{item}_detected': True}).count()
        rate     = round((detected / total_scans) * 100, 1) if total_scans > 0 else 0
        equipment_stats[item] = {'detected': detected, 'total': total_scans, 'rate': rate}

    recent_scans      = ScanLog.objects.all().select_related('user').order_by('-timestamp')[:20]
    pending_overrides = ScanLog.objects.filter(access_granted=False, manual_override=False).count()

    chart_granted = ScanLog.objects.filter(access_granted=True).count()
    chart_denied  = total_scans - chart_granted

    daily_labels, daily_granted, daily_denied = [], [], []
    for i in range(6, -1, -1):
        day       = today - timedelta(days=i)
        day_scans = ScanLog.objects.filter(timestamp__date=day)
        daily_labels.append(day.strftime('%a %d'))
        daily_granted.append(day_scans.filter(access_granted=True).count())
        daily_denied.append(day_scans.filter(access_granted=False).count())

    equip_labels = ['Helmet', 'Vest', 'Goggles', 'Gloves', 'Boots']
    equip_rates  = [equipment_stats[k]['rate'] for k in ('helmet', 'vest', 'goggles', 'gloves', 'boots')]

    weekly_labels, weekly_compliance = [], []
    for i in range(3, -1, -1):
        week_start = today - timedelta(weeks=i, days=today.weekday())
        week_end   = week_start + timedelta(days=6)
        week_scans = ScanLog.objects.filter(timestamp__date__gte=week_start, timestamp__date__lte=week_end)
        week_total = week_scans.count()
        rate       = round((week_scans.filter(access_granted=True).count() / week_total) * 100, 1) if week_total > 0 else 0
        weekly_labels.append(f'Week {week_start.strftime("%d/%m")}')
        weekly_compliance.append(rate)

    return render(request, 'detection/admin_dashboard.html', {
        'total_miners':         total_miners,
        'total_scans':          total_scans,
        'total_scans_today':    total_scans_today,
        'total_scans_week':     total_scans_week,
        'access_granted_today': access_granted_today,
        'access_denied_today':  access_denied_today,
        'system_compliance':    system_compliance,
        'equipment_stats':      equipment_stats,
        'recent_scans':         recent_scans,
        'pending_overrides':    pending_overrides,
        'chart_granted':        chart_granted,
        'chart_denied':         chart_denied,
        'daily_labels':         _json.dumps(daily_labels),
        'daily_granted':        _json.dumps(daily_granted),
        'daily_denied':         _json.dumps(daily_denied),
        'equip_labels':         _json.dumps(equip_labels),
        'equip_rates':          _json.dumps(equip_rates),
        'weekly_labels':        _json.dumps(weekly_labels),
        'weekly_compliance':    _json.dumps(weekly_compliance),
    })


@admin_required
def admin_miners(request):
    miners = CustomUser.objects.filter(role='miner').annotate(
        total_scans=Count('scans'),
        granted_scans=Count('scans', filter=Q(scans__access_granted=True)),
        denied_scans=Count('scans', filter=Q(scans__access_granted=False)),
        avg_helmet_conf=Avg('scans__helmet_confidence'),
        avg_vest_conf=Avg('scans__vest_confidence'),
    ).order_by('-total_scans')

    for miner in miners:
        miner.compliance_rate = (
            round((miner.granted_scans / miner.total_scans) * 100, 1)
            if miner.total_scans > 0 else 0
        )
        miner.last_scan = ScanLog.objects.filter(user=miner).order_by('-timestamp').first()

    return render(request, 'detection/admin_miners.html', {
        'miners':       miners,
        'total_miners': miners.count(),
    })


@admin_required
def manage_miner(request, miner_id):
    if request.method == 'POST':
        try:
            miner  = get_object_or_404(CustomUser, id=miner_id, role='miner')
            action = request.POST.get('action', '')

            if action == 'activate':
                miner.is_active = True; miner.save()
                return JsonResponse({'success': True, 'message': f'{miner.username} activated.', 'new_status': 'active'})
            elif action == 'deactivate':
                miner.is_active = False; miner.save()
                return JsonResponse({'success': True, 'message': f'{miner.username} deactivated.', 'new_status': 'inactive'})
            elif action == 'delete':
                username = miner.username; miner.delete()
                return JsonResponse({'success': True, 'message': f'{username} deleted.', 'deleted': True})
            else:
                return JsonResponse({'success': False, 'error': 'Invalid action.'}, status=400)
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)

    return JsonResponse({'success': False, 'error': 'Only POST requests allowed.'}, status=405)


@admin_required
def admin_logs(request):
    logs = ScanLog.objects.all().select_related('user', 'override_by')

    filter_user      = request.GET.get('user', '')
    filter_status    = request.GET.get('status', '')
    filter_date      = request.GET.get('date', '')
    filter_equipment = request.GET.get('equipment', '')

    if filter_user:
        logs = logs.filter(Q(user__username__icontains=filter_user) | Q(user__employee_id__icontains=filter_user))
    if filter_status == 'granted':
        logs = logs.filter(access_granted=True)
    elif filter_status == 'denied':
        logs = logs.filter(access_granted=False)
    elif filter_status == 'override':
        logs = logs.filter(manual_override=True)
    if filter_date:
        logs = logs.filter(timestamp__date=filter_date)
    if filter_equipment in ('helmet', 'vest', 'goggles', 'gloves', 'boots'):
        logs = logs.filter(**{f'{filter_equipment}_detected': False})

    logs = logs.order_by('-timestamp')
    total_filtered   = logs.count()
    granted_filtered = logs.filter(access_granted=True).count()
    denied_filtered  = total_filtered - granted_filtered
    logs = logs[:200]

    return render(request, 'detection/admin_logs.html', {
        'logs':             logs,
        'filter_user':      filter_user,
        'filter_status':    filter_status,
        'filter_date':      filter_date,
        'filter_equipment': filter_equipment,
        'total_filtered':   total_filtered,
        'granted_filtered': granted_filtered,
        'denied_filtered':  denied_filtered,
    })


@admin_required
def export_logs(request):
    import csv
    from django.http import HttpResponse

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="minesafe_scan_logs.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Timestamp', 'Username', 'Full Name', 'Employee ID',
        'Helmet', 'Vest', 'Goggles', 'Gloves', 'Boots',
        'Access Granted', 'Manual Override', 'Override By', 'Override Reason',
        'Admin Confirmed', 'Admin Confirmed By',
    ])
    for log in ScanLog.objects.all().select_related('user', 'override_by', 'admin_confirmed_by').order_by('-timestamp'):
        writer.writerow([
            log.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            log.user.username,
            log.user.get_full_name() or log.user.username,
            log.user.employee_id or 'N/A',
            'Yes' if log.helmet_detected  else 'No',
            'Yes' if log.vest_detected    else 'No',
            'Yes' if log.goggles_detected else 'No',
            'Yes' if log.gloves_detected  else 'No',
            'Yes' if log.boots_detected   else 'No',
            'Yes' if log.access_granted   else 'No',
            'Yes' if log.manual_override  else 'No',
            log.override_by.username if log.override_by else '',
            log.override_reason or '',
            'Yes' if log.admin_confirmed  else 'No',
            log.admin_confirmed_by.username if log.admin_confirmed_by else '',
        ])
    return response


@admin_required
def admin_override(request):
    """
    Handles both override and confirmation actions from the live monitor.

    Frontend sends is_override='1' for genuine overrides (going against system),
    and is_override='0' (or omits it) for confirmations (agreeing with system).

    Override:     reason required, manual_override=True recorded in DB.
    Confirmation: reason optional, admin_confirmed=True recorded in DB.

    A scan leaves the live queue once EITHER manual_override OR admin_confirmed is True.
    """
    if request.method == 'POST':
        scan_id     = request.POST.get('scan_id')
        action      = request.POST.get('action')
        reason      = request.POST.get('reason', '').strip()
        is_override = request.POST.get('is_override', '0').strip().lower() in ('1', 'true', 'yes')

        if is_override and not reason:
            return JsonResponse(
                {'success': False, 'error': 'A reason is required for every override.'},
                status=400,
            )

        if action not in ('grant', 'deny'):
            return JsonResponse(
                {'success': False, 'error': 'Invalid action. Must be "grant" or "deny".'},
                status=400,
            )

        try:
            scan = ScanLog.objects.get(id=scan_id)

            if is_override:
                # Admin going against the system — record as override
                scan.manual_override = True
                scan.override_by     = request.user
                scan.override_reason = reason
                scan.access_granted  = (action == 'grant')
            else:
                # Admin confirming the system's decision — mark as actioned
                # access_granted is NOT changed — system decision stands
                scan.admin_confirmed    = True
                scan.admin_confirmed_by = request.user

            scan.save()

            action_word = 'granted' if scan.access_granted else 'denied'
            miner_name  = scan.user.get_full_name() or scan.user.username
            return JsonResponse({
                'success':            True,
                'message':            f'Access {action_word} for {miner_name}',
                'scan_id':            scan.id,
                'new_access_granted': scan.access_granted,
                'was_override':       is_override,
            })

        except ScanLog.DoesNotExist:
            return JsonResponse({'success': False, 'error': 'Scan not found.'}, status=404)
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)

    return render(request, 'detection/admin_override.html', {
        'pending_scans': ScanLog.objects.filter(
            manual_override=False,
            admin_confirmed=False,
        ).select_related('user').order_by('-timestamp')[:50],
        'recent_overrides': ScanLog.objects.filter(
            manual_override=True,
        ).select_related('user', 'override_by').order_by('-timestamp')[:20],
    })


@admin_required
def admin_settings(request):
    if request.method == 'POST':
        return JsonResponse({'success': True, 'message': 'Settings updated successfully'})

    import sys
    total_scans = ScanLog.objects.count()
    return render(request, 'detection/admin_settings.html', {
        'total_users':       CustomUser.objects.count(),
        'total_scans':       total_scans,
        'total_admins':      CustomUser.objects.filter(role='admin').count(),
        'total_miners':      CustomUser.objects.filter(role='miner').count(),
        'estimated_db_size': round(total_scans * 0.5 / 1024, 2),
        'python_version':    sys.version,
    })


# ==================== ADMIN LIVE MONITOR ====================

@admin_required
def admin_monitor(request):
    today       = timezone.now().date()
    scans_today = ScanLog.objects.filter(timestamp__date=today)
    return render(request, 'detection/admin_monitor.html', {
        'access_granted_today': scans_today.filter(access_granted=True).count(),
        'access_denied_today':  scans_today.filter(access_granted=False).count(),
        'recent_scans':         scans_today.select_related('user').order_by('-timestamp')[:15],
    })


@admin_required
def admin_monitor_feed(request):
    return StreamingHttpResponse(
        generate_frames(request),
        content_type='multipart/x-mixed-replace; boundary=frame',
    )


@admin_required
def admin_monitor_recent_scans(request):
    today       = timezone.now().date()
    scans_today = ScanLog.objects.filter(timestamp__date=today)
    recent      = scans_today.select_related('user', 'override_by').order_by('-timestamp')[:15]

    return JsonResponse({
        'success':       True,
        'today_granted': scans_today.filter(access_granted=True).count(),
        'today_denied':  scans_today.filter(access_granted=False).count(),
        'scans': [
            {
                'name':           s.user.get_full_name() or s.user.username,
                'time':           s.timestamp.strftime('%H:%M:%S'),
                'access_granted': s.access_granted,
                'is_override':    s.manual_override,
                'override_by':    s.override_by.username if s.override_by else '',
            }
            for s in recent
        ],
    })


@admin_required
def admin_monitor_pending_scans(request):
    """
    Returns scans from the last 30 minutes that have not yet been actioned
    by an admin — i.e. neither manually overridden nor explicitly confirmed.

    A scan leaves this queue as soon as the admin clicks Confirm or Override.
    """
    cutoff = timezone.now() - timedelta(minutes=30)

    pending = (
        ScanLog.objects
        .filter(
            timestamp__gte=cutoff,
            manual_override=False,
            admin_confirmed=False,    # uses the new field — requires migration
        )
        .select_related('user')
        .order_by('-timestamp')[:10]
    )

    scans_data = []
    for scan in pending:
        equipment = {
            'helmet':  {'detected': scan.helmet_detected,  'confidence': round(scan.helmet_confidence,  2)},
            'vest':    {'detected': scan.vest_detected,    'confidence': round(scan.vest_confidence,    2)},
            'goggles': {'detected': scan.goggles_detected, 'confidence': round(scan.goggles_confidence, 2)},
            'gloves':  {'detected': scan.gloves_detected,  'confidence': round(scan.gloves_confidence,  2)},
            'boots':   {'detected': scan.boots_detected,   'confidence': round(scan.boots_confidence,   2)},
        }
        missing = [
            label for key, label in (
                ('helmet', 'Helmet'), ('vest', 'Vest'), ('goggles', 'Goggles'),
                ('gloves', 'Gloves'), ('boots', 'Boots'),
            )
            if not equipment[key]['detected']
        ]
        scans_data.append({
            'id':             scan.id,
            'name':           scan.user.get_full_name() or scan.user.username,
            'employee_id':    getattr(scan.user, 'employee_id', None) or 'N/A',
            'time':           scan.timestamp.strftime('%H:%M:%S'),
            'system_granted': scan.access_granted,
            'equipment':      equipment,
            'missing':        missing,
        })

    return JsonResponse({'success': True, 'scans': scans_data})


# ==================== CAMERA VIEWS ====================

def generate_frames(request=None):
    """
    MJPEG frame generator.

    BUG FIXED: removed the hardcoded cv2.ROTATE_90_COUNTERCLOCKWISE that
    was applied to ALL phone streams unconditionally. This was doubling the
    rotation — the user's session rotation was then applied on top, making
    portrait streams appear in an unexpected orientation.

    Now: only the session rotation is applied. If the phone stream arrives
    landscape and the user wants portrait, they click Rotate once (90° CW).
    """
    if not camera_manager.is_running:
        if not camera_manager.start():
            yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n\r\n'
            return

    rotation = 0
    if request and hasattr(request, 'session'):
        rotation = request.session.get('feed_rotation', 0)

    frame_interval = 1.0 / TARGET_FPS
    last_yield     = 0.0

    while True:
        now     = time.time()
        elapsed = now - last_yield
        if elapsed < frame_interval:
            time.sleep(frame_interval - elapsed)

        ret, frame = camera_manager.read_frame()
        if not ret or frame is None:
            time.sleep(0.01)
            continue

        # Apply ONLY the user-requested rotation (no hardcoded phone rotation)
        if rotation == 90:
            frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif rotation == 180:
            frame = cv2.rotate(frame, cv2.ROTATE_180)
        elif rotation == 270:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)

        # YOLO runs on every frame
        equipment_status, annotated_frame = detector.detect_equipment(frame)
        camera_manager.set_equipment_status(equipment_status)

        final_frame = detector.draw_status_overlay(
            annotated_frame,
            equipment_status['person']['detected'],
            equipment_status,
        )

        ok, buffer = cv2.imencode(
            '.jpg', final_frame,
            [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY],
        )
        if not ok:
            continue

        last_yield = time.time()
        yield (
            b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n'
            + buffer.tobytes()
            + b'\r\n'
        )


@miner_required
def video_feed(request):
    return StreamingHttpResponse(
        generate_frames(request),
        content_type='multipart/x-mixed-replace; boundary=frame',
    )


@miner_required
def get_equipment_status(request):
    equipment_status = camera_manager.get_equipment_status()

    if equipment_status is None:
        return JsonResponse({
            'success': False,
            'error':   'No detection data available. Please ensure camera is active.',
        }, status=503)

    return JsonResponse({
        'success':          True,
        'person_detected':  equipment_status['person']['detected'],
        'equipment': {
            item: {
                'detected':   equipment_status[item]['detected'],
                'confidence': round(equipment_status[item]['confidence'], 2),
            }
            for item in ('helmet', 'vest', 'goggles', 'gloves', 'boots')
        },
        'violations':            equipment_status.get('violations', []),
        'all_equipment_present': all(
            equipment_status[item]['detected']
            for item in ('helmet', 'vest', 'goggles', 'gloves', 'boots')
        ),
    })


@miner_required
def switch_camera(request):
    if request.method == 'POST':
        try:
            data        = json.loads(request.body)
            source_type = data.get('source_type', 'laptop')
            ip_address  = data.get('ip_address', '')
            rotation    = data.get('rotation', 0)

            request.session['feed_rotation'] = rotation

            camera_manager.release()
            source  = f"http://{ip_address}:8080/video" if (source_type == 'mobile' and ip_address) else 0
            success = camera_manager.start(source)

            return JsonResponse({
                'success':  success,
                'message':  f'Switched to {source_type} camera' if success else 'Failed to connect',
                'source':   str(source),
                'rotation': rotation,
            })
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)}, status=500)

    return JsonResponse({'success': False, 'error': 'POST required'}, status=405)