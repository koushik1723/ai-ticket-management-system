"""
Email notification service for the AI Ticket System.
Uses SMTP to send transactional emails. Falls back to logging if SMTP is not configured.
"""
import os
import sys
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

def _safe_print(msg: str):
    """Print safely on Windows by encoding to UTF-8, replacing unknown chars."""
    try:
        sys.stdout.buffer.write((msg + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()
    except Exception:
        # Fallback: strip non-ASCII chars
        safe = msg.encode("ascii", errors="replace").decode("ascii")
        print(safe)

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM = os.getenv("SMTP_FROM", "noreply@aitickets.com")
SMTP_ENABLED = bool(SMTP_HOST and SMTP_USER and SMTP_PASS)


def _send_email(to_email: str, subject: str, html_body: str):
    """Low-level email sender. Logs instead of sending if SMTP is not configured."""
    if not SMTP_ENABLED:
        logger.info(f"[EMAIL-LOG] To: {to_email} | Subject: {subject}")
        logger.info(f"[EMAIL-LOG] Body: {html_body[:200]}...")
        _safe_print(f"[EMAIL-LOG] To: {to_email} | Subject: {subject}")
        return

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = SMTP_FROM
        msg["To"] = to_email
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.sendmail(SMTP_FROM, to_email, msg.as_string())

        logger.info(f"Email sent to {to_email}: {subject}")
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {e}")
        _safe_print(f"[EMAIL-ERROR] Email send failed: {e}")


def _email_template(title: str, content: str) -> str:
    """Wrap content in a styled HTML email template."""
    return f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; max-width: 600px; margin: 0 auto; background: #f8fafc; border-radius: 12px; overflow: hidden; border: 1px solid #e2e8f0;">
        <div style="background: linear-gradient(135deg, #319795, #2c7a7b); padding: 24px 32px;">
            <h1 style="color: white; margin: 0; font-size: 20px;">🎫 AI Ticket System</h1>
        </div>
        <div style="padding: 32px;">
            <h2 style="color: #1a202c; margin-top: 0;">{title}</h2>
            {content}
        </div>
        <div style="padding: 16px 32px; background: #f1f5f9; text-align: center; color: #718096; font-size: 12px;">
            This is an automated message from AI Ticket Management System.
        </div>
    </div>
    """


def send_ticket_created_email(to_email: str, ticket_title: str, ticket_id: str, submitter_name: str):
    """Send confirmation when a ticket is created."""
    content = f"""
    <p style="color: #4a5568;">Hi <strong>{submitter_name}</strong>,</p>
    <p style="color: #4a5568;">Your support ticket has been successfully submitted and our AI agents are now analyzing it.</p>
    <div style="background: #edf2f7; border-radius: 8px; padding: 16px; margin: 16px 0;">
        <p style="margin: 0; color: #2d3748;"><strong>Ticket:</strong> {ticket_title}</p>
        <p style="margin: 4px 0 0; color: #718096; font-size: 13px;">ID: {ticket_id[:8]}</p>
    </div>
    <p style="color: #4a5568;">You'll receive another email once your ticket has been processed.</p>
    """
    _send_email(to_email, f"Ticket Created: {ticket_title}", _email_template("Ticket Received ✅", content))


def send_ticket_resolved_email(to_email: str, ticket_title: str, ticket_id: str, submitter_name: str, ai_response: str):
    """Send notification when a ticket is resolved."""
    content = f"""
    <p style="color: #4a5568;">Hi <strong>{submitter_name}</strong>,</p>
    <p style="color: #4a5568;">Great news! Your ticket has been <span style="color: #38a169; font-weight: 600;">resolved</span> by our AI system.</p>
    <div style="background: #edf2f7; border-radius: 8px; padding: 16px; margin: 16px 0;">
        <p style="margin: 0; color: #2d3748;"><strong>Ticket:</strong> {ticket_title}</p>
        <p style="margin: 4px 0 0; color: #718096; font-size: 13px;">ID: {ticket_id[:8]}</p>
    </div>
    <div style="background: #f0fff4; border-left: 4px solid #38a169; border-radius: 4px; padding: 16px; margin: 16px 0;">
        <p style="margin: 0; color: #2d3748; font-size: 14px;"><strong>AI Resolution:</strong></p>
        <p style="margin: 8px 0 0; color: #4a5568; font-size: 14px;">{ai_response[:500] if ai_response else 'See portal for details.'}</p>
    </div>
    <p style="color: #4a5568;">If this doesn't resolve your issue, please log in to continue the conversation.</p>
    """
    _send_email(to_email, f"Ticket Resolved: {ticket_title}", _email_template("Ticket Resolved 🎉", content))


def send_ticket_escalated_email(to_email: str, ticket_title: str, ticket_id: str, submitter_name: str, department: str):
    """Send notification when a ticket is escalated to human agents."""
    content = f"""
    <p style="color: #4a5568;">Hi <strong>{submitter_name}</strong>,</p>
    <p style="color: #4a5568;">Your ticket has been <span style="color: #dd6b20; font-weight: 600;">escalated</span> to our specialist team for manual review.</p>
    <div style="background: #edf2f7; border-radius: 8px; padding: 16px; margin: 16px 0;">
        <p style="margin: 0; color: #2d3748;"><strong>Ticket:</strong> {ticket_title}</p>
        <p style="margin: 4px 0 0; color: #718096; font-size: 13px;">ID: {ticket_id[:8]}</p>
        <p style="margin: 4px 0 0; color: #718096; font-size: 13px;">Assigned Department: <strong>{department or 'General Support'}</strong></p>
    </div>
    <p style="color: #4a5568;">A human agent will contact you shortly. You can also log in to chat with them in real-time.</p>
    """
    _send_email(to_email, f"Ticket Escalated: {ticket_title}", _email_template("Ticket Escalated ⚡", content))


def send_agent_assigned_email(agent_email: str, agent_name: str, ticket_title: str, ticket_id: str, submitter_name: str):
    """Notify an agent when a ticket is assigned to them."""
    content = f"""
    <p style="color: #4a5568;">Hi <strong>{agent_name}</strong>,</p>
    <p style="color: #4a5568;">A new ticket has been assigned to you.</p>
    <div style="background: #edf2f7; border-radius: 8px; padding: 16px; margin: 16px 0;">
        <p style="margin: 0; color: #2d3748;"><strong>Ticket:</strong> {ticket_title}</p>
        <p style="margin: 4px 0 0; color: #718096; font-size: 13px;">ID: {ticket_id[:8]}</p>
        <p style="margin: 4px 0 0; color: #718096; font-size: 13px;">Submitted by: {submitter_name}</p>
    </div>
    <p style="color: #4a5568;">Please log in to the portal to review and respond.</p>
    """
    _send_email(agent_email, f"New Assignment: {ticket_title}", _email_template("New Ticket Assigned 📋", content))
