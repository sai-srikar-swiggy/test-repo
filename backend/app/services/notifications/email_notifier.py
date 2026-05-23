"""SMTP email notification service."""

import asyncio
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmailNotifier:
    def __init__(self) -> None:
        self.host = settings.smtp_host
        self.port = settings.smtp_port
        self.user = settings.smtp_user
        self.password = settings.smtp_password
        self.to_addr = settings.alert_email_to

    async def send(self, subject: str, body: str, html: bool = False) -> bool:
        if not self.user or not self.to_addr:
            logger.debug("Email not configured, skipping")
            return False

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._send_sync, subject, body, html)

    def _send_sync(self, subject: str, body: str, html: bool) -> bool:
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = f"[Trading Terminal] {subject}"
            msg["From"] = self.user
            msg["To"] = self.to_addr

            content_type = "html" if html else "plain"
            msg.attach(MIMEText(body, content_type))

            with smtplib.SMTP(self.host, self.port) as server:
                server.starttls()
                server.login(self.user, self.password)
                server.sendmail(self.user, self.to_addr, msg.as_string())

            logger.info("Email sent", subject=subject)
            return True
        except Exception as e:
            logger.error("Email send failed", error=str(e))
            return False

    async def send_daily_summary(self, portfolio_name: str, pnl: float, trades: int) -> None:
        subject = f"Daily Summary – {portfolio_name}"
        pnl_sign = "+" if pnl >= 0 else ""
        body = (
            f"Daily Summary for {portfolio_name}\n\n"
            f"Net P&L: {pnl_sign}₹{pnl:,.2f}\n"
            f"Total Trades: {trades}\n"
        )
        await self.send(subject, body)
