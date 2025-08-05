import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

def send_newsletter_email(
    subject,
    body,
    to_emails,
    pdf_path=None,
    cc_emails=None,
    bcc_emails=None,
):
    smtp_server = os.getenv("SMTP_SERVER", "sxxx.xxx.xxx")
    smtp_port = int(os.getenv("SMTP_PORT", 25))
    smtp_user = os.getenv("SMTP_USER")

    msg = MIMEMultipart()
    msg['From'] = smtp_user
    msg['To'] = ", ".join(to_emails)
    msg['Subject'] = subject

    if cc_emails:
        msg['Cc'] = ", ".join(cc_emails)
    if bcc_emails:
        bcc_list = bcc_emails
    else:
        bcc_list = []

    msg.attach(MIMEText(body, 'plain'))

    if pdf_path:
        with open(pdf_path, "rb") as f:
            part = MIMEApplication(f.read(), Name=os.path.basename(pdf_path))
        part['Content-Disposition'] = f'attachment; filename="{os.path.basename(pdf_path)}"'
        msg.attach(part)

    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.sendmail(
            smtp_user,
            to_emails + (cc_emails if cc_emails else []) + bcc_list,
            msg.as_string()
        )