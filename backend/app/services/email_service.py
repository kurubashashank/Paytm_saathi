"""
Gmail SMTP Email Automation Service for Paytm Saathi.

Reads SMTP_HOST, SMTP_PORT, SMTP_EMAIL, and SMTP_APP_PASSWORD strictly from `.env`.
Never logs or returns credentials. Gracefully reports failure if SMTP is unreachable.
"""

from __future__ import annotations

import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any

from app.core.config import get_settings

IST = timezone(timedelta(hours=5, minutes=30))


def _mask_mobile(mobile: str) -> str:
    s = (mobile or "").strip()
    if len(s) < 4:
        return "****"
    return f"******{s[-4:]}"


def email_status() -> dict[str, Any]:
    s = get_settings()
    return {
        "configured": s.smtp_configured,
        "smtp_host": s.smtp_host if s.smtp_configured else None,
        "sender_configured": bool(s.smtp_email.strip()),
    }


def send_email(to_email: str, subject: str, text_body: str, html_body: str | None = None) -> dict[str, Any]:
    s = get_settings()

    # 1. Optional HTTPS email API (Resend) — works even when cloud hosts block outbound SMTP ports
    if s.resend_api_key.strip():
        try:
            import httpx

            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {s.resend_api_key.strip()}"},
                json={
                    "from": s.resend_from_email,
                    "to": [to_email],
                    "subject": subject,
                    "text": text_body,
                    **({"html": html_body} if html_body else {}),
                },
                timeout=12.0,
            )
            if resp.status_code in (200, 201):
                return {"sent": True, "to": to_email, "subject": subject, "provider": "resend"}
        except Exception:
            pass

    if not s.smtp_configured:
        return {"sent": False, "reason": "SMTP credentials not configured in .env"}

    msg = EmailMessage()
    msg["From"] = f"Paytm Saathi Security <{s.smtp_email}>"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    app_pw = s.smtp_app_password.replace(" ", "")

    # 2. Try configured SMTP port (default 587 STARTTLS), then fallback to 465 SMTP_SSL
    last_exc: Exception | None = None
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(s.smtp_email, app_pw)
            server.send_message(msg)
        return {"sent": True, "to": to_email, "subject": subject}
    except Exception as exc:
        last_exc = exc

    try:
        with smtplib.SMTP_SSL(s.smtp_host, 465, timeout=10) as server:
            server.login(s.smtp_email, app_pw)
            server.send_message(msg)
        return {"sent": True, "to": to_email, "subject": subject}
    except Exception as exc2:
        return {
            "sent": False,
            "reason": f"SMTP delivery failed: {type(exc2).__name__} (cloud host may block outbound SMTP ports 587/465; configure RESEND_API_KEY for HTTPS email delivery)",
        }


def send_otp_email(to_email: str, otp_code: str, role: str) -> dict[str, Any]:
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    role_label = "Gig Worker" if role == "GIG_WORKER" else "Personal User"
    subject = f"{otp_code} is your Paytm Saathi verification code"
    text_body = (
        f"Hello,\n\n"
        f"Your 6-digit verification code for Paytm Saathi ({role_label}) is:\n\n"
        f"    {otp_code}\n\n"
        f"Requested at: {now_ist}\n"
        "This code expires in 10 minutes and can only be used once.\n\n"
        "SAFETY WARNING: Never share this code, your Saathi App PIN, UPI PIN, or OTP with anyone.\n\n"
        "Paytm Saathi Security"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden">
      <div style="background:#002970;color:#ffffff;padding:18px 24px">
        <h2 style="margin:0;font-size:19px">Paytm Saathi Verification Code</h2>
        <p style="margin:4px 0 0;font-size:12px;color:#00BAF2">{role_label} Portal</p>
      </div>
      <div style="padding:24px;color:#0f172a;font-size:14px;line-height:1.5">
        <p>Use this one-time code to verify your Gmail address:</p>
        <div style="background:#f0f9ff;border:2px dashed #00BAF2;border-radius:10px;padding:16px;text-align:center;font-size:32px;font-weight:800;letter-spacing:8px;color:#002970;margin:16px 0">
          {otp_code}
        </div>
        <p style="font-size:12px;color:#475569">Requested at {now_ist}. Expires in <strong>10 minutes</strong>.</p>
        <p style="background:#fef3c7;border:1px solid #fde68a;padding:10px 12px;border-radius:8px;font-size:12px;color:#78350f">
          <strong>Safety Notice:</strong> Never share this verification code, your Saathi App PIN, or your UPI PIN with anyone.
        </p>
      </div>
    </div>
    """
    return send_email(to_email, subject, text_body, html_body)


def send_welcome_email(to_email: str, display_name: str, role: str, mobile: str) -> dict[str, Any]:
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    role_label = "Gig Worker" if role == "GIG_WORKER" else "Personal User"
    masked = _mask_mobile(mobile)
    subject = f"Welcome to Paytm Saathi — {role_label} Account Created"
    text_body = (
        f"Hello {display_name},\n\n"
        f"Your Paytm Saathi {role_label} account has been registered on {now_ist}.\n"
        f"Registered Mobile: {masked}\n\n"
        "IMPORTANT SAFETY NOTICE:\n"
        "- Your 4-digit Paytm Saathi App Safety PIN is permanently locked and cannot be changed.\n"
        "- Never share your Saathi App PIN, UPI PIN, OTP, or banking password with anyone.\n"
        "- Paytm Saathi never connects to live bank accounts or reverses payments in this MVP.\n\n"
        "Stay financially aware and protected,\n"
        "Paytm Saathi Team"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden">
      <div style="background:#002970;color:#ffffff;padding:20px 24px">
        <h2 style="margin:0;font-size:20px">Paytm Saathi</h2>
        <p style="margin:4px 0 0;font-size:12px;color:#00BAF2">Trust-First Financial Safety Companion</p>
      </div>
      <div style="padding:24px;color:#0f172a;font-size:14px;line-height:1.5">
        <p>Hello <strong>{display_name}</strong>,</p>
        <p>Your <strong>{role_label}</strong> account was created on <strong>{now_ist}</strong>.</p>
        <p style="background:#f8fafc;border:1px solid #e2e8f0;padding:12px;border-radius:8px;font-size:13px">
          <strong>Account Type:</strong> {role_label}<br/>
          <strong>Mobile:</strong> {masked}<br/>
          <strong>Safety PIN Status:</strong> Permanently Locked (cannot be changed)
        </p>
        <p style="background:#fef3c7;border:1px solid #fde68a;padding:12px;border-radius:8px;font-size:12px;color:#78350f">
          <strong>Safety Reminder:</strong> Never share your Saathi App PIN, UPI PIN, OTP, or banking password with anyone. Saathi will never ask for your UPI PIN.
        </p>
      </div>
    </div>
    """
    return send_email(to_email, subject, text_body, html_body)


def send_login_alert_email(to_email: str, display_name: str, role: str, mobile: str) -> dict[str, Any]:
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    role_label = "Gig Worker" if role == "GIG_WORKER" else "Personal User"
    masked = _mask_mobile(mobile)
    subject = f"Paytm Saathi Login Alert — {now_ist}"
    text_body = (
        f"Hello {display_name},\n\n"
        f"A login occurred on your Paytm Saathi {role_label} account ({masked}) on {now_ist}.\n\n"
        "If this was you, no action is needed. If you did not log in, contact official support immediately.\n"
        "Reminder: Never share your Saathi App PIN, UPI PIN, or OTP.\n\n"
        "Paytm Saathi Security"
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden">
      <div style="background:#002970;color:#ffffff;padding:16px 24px">
        <h3 style="margin:0;font-size:18px">Paytm Saathi — Login Alert</h3>
      </div>
      <div style="padding:20px 24px;color:#0f172a;font-size:14px;line-height:1.5">
        <p>Hello <strong>{display_name}</strong>,</p>
        <p>Your <strong>{role_label}</strong> account (<strong>{masked}</strong>) was accessed on <strong>{now_ist}</strong>.</p>
        <p style="font-size:12px;color:#475569">If this was you, you can safely ignore this email. Never share your Saathi App PIN, UPI PIN, or OTP with anyone.</p>
      </div>
    </div>
    """
    return send_email(to_email, subject, text_body, html_body)
