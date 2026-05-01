import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

load_dotenv()

SMTP_HOST     = os.getenv("SMTP_HOST")
SMTP_PORT     = int(os.getenv("SMTP_PORT", 587))
SMTP_USER     = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
FROM_NAME     = os.getenv("FROM_NAME", "MyApp")


def _build_otp_html(otp_code: str, email: str) -> str:
    digits = "".join(
        f"""<span style="
            display:inline-block;
            width:44px;height:52px;
            line-height:52px;
            text-align:center;
            font-size:26px;
            font-weight:600;
            color:#1a1a2e;
            background:#f0f4ff;
            border:1px solid #d0d8f0;
            border-radius:8px;
            margin:0 4px;
            font-family:'Courier New',monospace;
        ">{ch}</span>"""
        for ch in otp_code
    )

    return f"""
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f5f7fb;font-family:'Segoe UI',Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f5f7fb;padding:40px 0;">
    <tr>
      <td align="center">
        <table width="480" cellpadding="0" cellspacing="0"
               style="background:#ffffff;border-radius:12px;overflow:hidden;
                      box-shadow:0 2px 12px rgba(0,0,0,0.08);">
          <tr>
            <td style="background:#1a1a2e;padding:28px 40px;">
              <p style="margin:0;font-size:22px;font-weight:700;color:#ffffff;letter-spacing:-0.5px;">{FROM_NAME}</p>
              <p style="margin:4px 0 0;font-size:13px;color:#9ba4c0;">Email verification</p>
            </td>
          </tr>
          <tr>
            <td style="padding:36px 40px 24px;">
              <p style="margin:0 0 8px;font-size:15px;color:#4a4a68;">Hi there,</p>
              <p style="margin:0 0 28px;font-size:15px;color:#4a4a68;line-height:1.6;">
                We received a request to verify <strong>{email}</strong>.
                Use the code below to complete your registration.
                It expires in <strong>5 minutes</strong>.
              </p>
              <div style="text-align:center;margin:0 0 28px;">{digits}</div>
              <p style="margin:0 0 28px;font-size:13px;color:#9ba4c0;text-align:center;">
                If you didn't request this, you can safely ignore this email.
              </p>
              <hr style="border:none;border-top:1px solid #eef0f6;margin:0 0 24px;">
              <p style="margin:0;font-size:12px;color:#b0b8d0;text-align:center;">
                This code is valid for one use only and expires in 5 minutes.<br>
                Do not share it with anyone.
              </p>
            </td>
          </tr>
          <tr>
            <td style="background:#f8f9fc;padding:16px 40px;border-top:1px solid #eef0f6;">
              <p style="margin:0;font-size:11px;color:#c0c8d8;text-align:center;">
                &copy; 2025 {FROM_NAME}. All rights reserved.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def send_otp_email(to_email: str, otp_code: str) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Your {FROM_NAME} verification code"
    msg["From"]    = f"{FROM_NAME} <{SMTP_USER}>"
    msg["To"]      = to_email

    plain_text = (
        f"Your {FROM_NAME} verification code is: {otp_code}\n\n"
        f"It expires in 5 minutes. Do not share it with anyone."
    )

    msg.attach(MIMEText(plain_text, "plain"))
    msg.attach(MIMEText(_build_otp_html(otp_code, to_email), "html"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, to_email, msg.as_string())
    except smtplib.SMTPException as e:
        print(f"[EMAIL ERROR] Failed to send OTP to {to_email}: {e}")
        raise RuntimeError("Failed to send verification email. Please try again.")