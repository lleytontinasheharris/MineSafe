from django.db import models
from django.contrib.auth.models import AbstractUser

class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('miner', 'Miner'),
        ('admin', 'Admin'),
    )
    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='miner',
        help_text='User role determines dashboard access'
    )
    employee_id = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        help_text='Unique employee identification number'
    )
    phone_number = models.CharField(max_length=15, blank=True)

    def is_admin_user(self):
        return self.role == 'admin' or self.is_superuser

    def is_miner(self):
        return self.role == 'miner'

    class Meta:
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class ScanLog(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='scans'
    )
    timestamp = models.DateTimeField(auto_now_add=True)

    # Detection results
    helmet_detected  = models.BooleanField(default=False)
    vest_detected    = models.BooleanField(default=False)
    goggles_detected = models.BooleanField(default=False)
    gloves_detected  = models.BooleanField(default=False)
    boots_detected   = models.BooleanField(default=False)

    # Confidence scores
    helmet_confidence  = models.FloatField(default=0.0)
    vest_confidence    = models.FloatField(default=0.0)
    goggles_confidence = models.FloatField(default=0.0)
    gloves_confidence  = models.FloatField(default=0.0)
    boots_confidence   = models.FloatField(default=0.0)

    # Access control
    access_granted = models.BooleanField(default=False)

    # Override — set when admin goes AGAINST the system decision
    manual_override = models.BooleanField(
        default=False,
        help_text='True if admin overrode the system decision'
    )
    override_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='overrides_made',
        help_text='Admin who performed the override'
    )
    override_reason = models.TextField(
        blank=True,
        help_text='Reason for manual override'
    )

    # ── NEW FIELDS ────────────────────────────────────────────────────────────
    # admin_confirmed: True when admin clicks "Confirm" (agrees with system).
    # Separate from manual_override so confirmations don't pollute override logs.
    # Scans stay in the live queue until EITHER field is set True.
    admin_confirmed = models.BooleanField(
        default=False,
        help_text='True when admin confirmed the system decision without overriding'
    )
    admin_confirmed_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='confirmations_made',
        help_text='Admin who confirmed the system decision'
    )
    # ─────────────────────────────────────────────────────────────────────────

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Scan Log'
        verbose_name_plural = 'Scan Logs'

    def __str__(self):
        status = "✓ GRANTED" if self.access_granted else "✗ DENIED"
        return f"{self.user.username} - {self.timestamp.strftime('%Y-%m-%d %H:%M')} - {status}"

    def all_equipment_present(self):
        return all([
            self.helmet_detected,
            self.vest_detected,
            self.goggles_detected,
            self.gloves_detected,
            self.boots_detected,
        ])

    def missing_equipment(self):
        missing = []
        if not self.helmet_detected:  missing.append('Helmet')
        if not self.vest_detected:    missing.append('Safety Vest')
        if not self.goggles_detected: missing.append('Goggles')
        if not self.gloves_detected:  missing.append('Gloves')
        if not self.boots_detected:   missing.append('Safety Boots')
        return missing

    def equipment_status_dict(self):
        return {
            'helmet':  self.helmet_detected,
            'vest':    self.vest_detected,
            'goggles': self.goggles_detected,
            'gloves':  self.gloves_detected,
            'boots':   self.boots_detected,
        }

    def equipment_confidence_dict(self):
        return {
            'helmet':  self.helmet_confidence,
            'vest':    self.vest_confidence,
            'goggles': self.goggles_confidence,
            'gloves':  self.gloves_confidence,
            'boots':   self.boots_confidence,
        }