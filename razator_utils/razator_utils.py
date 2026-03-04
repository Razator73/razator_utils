"""Main module."""
import subprocess
import shutil
import re
import requests


def batchify(iterable, n=1):
    iter_len = len(iterable)
    for ndx in range(0, iter_len, n):
        yield iterable[ndx:min(ndx + n, iter_len)]


def camel_to_snake(camel_str):
    import re
    snake_str = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', camel_str)
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', snake_str).lower()


def flatten_dict(d, parent_key='', sep='_'):
    items = {}
    for key, val in d.items():
        new_key = (parent_key + sep + key) if parent_key else key
        if isinstance(val, dict):
            items = {**items, **flatten_dict(val, parent_key=new_key, sep=sep)}
        else:
            items[new_key] = val
    return items


def get_chrome_major_version():
    """
    Detects the major version of Google Chrome installed.
    Returns:
        int: The major version number (e.g., 120), or None if not found.
    """
    # Common executable names for Chrome/Chromium
    chrome_names = [
        "google-chrome",
        "chrome",
        "chromium",
        "chromium-browser",
        "google-chrome-stable",
    ]

    binary = None
    for name in chrome_names:
        binary = shutil.which(name)
        if binary:
            break

    if not binary:
        # Fallback for Windows if not in PATH (common locations)
        # This is a basic check, could be expanded if needed
        import platform
        if platform.system() == "Windows":
            possible_paths = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            ]
            for path in possible_paths:
                if shutil.which(path):
                    binary = path
                    break

    if not binary:
        return None

    try:
        # Run the '--version' command and capture output
        output = subprocess.check_output([binary, "--version"]).decode("utf-8")
        # Extract the major version (e.g., '120' from 'Google Chrome 120.0.xxxx')
        match = re.search(r"(\d+)\.", output)
        if match:
            return int(match.group(1))
    except Exception as e:
        print(f"Could not detect Chrome version: {e}")

    return None


def discord_message(webhook_url, text):
    """
    Sends a message to a Discord webhook.

    Args:
        webhook_url (str): The URL of the Discord webhook.
        text (str): The message content to send.

    Raises:
        Exception: If the request fails.
    """

    payload = {"content": text}
    response = requests.post(webhook_url, json=payload)

    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError as err:
        raise Exception(f"Failed to send Discord message: {err}")


def send_email(recipients, subject, message, logger, attachments=None, is_html=False):
    """
    Sends an email using the SMTP settings from environment variables.

    Required environment variables:
        SMTP_HOST
        SMTP_PORT
        SMTP_USER
        SMTP_TOKEN

    Args:
        recipients (str or list): The recipient(s) of the email.
        subject (str): The subject of the email.
        message (str): The main body of the email.
        logger (logging.Logger): The logger to use for success/failure messages.
        attachments (str, list, dict, or object, optional): File path(s) or objects to attach.
        is_html (bool, optional): Whether the message should be sent as HTML. Defaults to False.
    """
    import os
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    from email.mime.application import MIMEApplication

    smtp_host = os.environ['SMTP_HOST']
    smtp_port = int(os.environ['SMTP_PORT'])
    smtp_user = os.environ['SMTP_USER']
    smtp_token = os.environ['SMTP_TOKEN']

    if isinstance(recipients, str):
        recipients = [recipients]

    msg = MIMEMultipart('alternative' if is_html else 'mixed')
    msg['Subject'] = subject
    msg['From'] = smtp_user
    msg['To'] = ",".join(recipients)

    if is_html:
        part = MIMEText(message, 'html')
    else:
        part = MIMEText(message, 'plain')

    msg.attach(part)

    if attachments:
        if not isinstance(attachments, (list, tuple)):
            attachments = [attachments]

        for attachment in attachments:
            if isinstance(attachment, str) and os.path.isfile(attachment):
                with open(attachment, "rb") as f:
                    part = MIMEApplication(f.read(), Name=os.path.basename(attachment))
                part['Content-Disposition'] = f'attachment; filename="{os.path.basename(attachment)}"'
                msg.attach(part)
            elif isinstance(attachment, dict) and 'filename' in attachment and 'content' in attachment:
                part = MIMEApplication(attachment['content'], Name=attachment['filename'])
                part['Content-Disposition'] = f'attachment; filename="{attachment["filename"]}"'
                msg.attach(part)
            elif hasattr(attachment, 'read'):
                content = attachment.read()
                filename = getattr(attachment, 'name', 'attachment')
                filename = os.path.basename(filename)
                part = MIMEApplication(content, Name=filename)
                part['Content-Disposition'] = f'attachment; filename="{filename}"'
                msg.attach(part)
            else:
                logger.warning(f"Unsupported attachment format: {attachment}")

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            if server.has_extn('STARTTLS'):
                server.starttls()
                server.ehlo()

            if smtp_user and smtp_token:
                server.login(smtp_user, smtp_token)
            server.sendmail(smtp_user, recipients, msg.as_string())
        logger.info(f"Email sent successfully to {recipients}.")
    except Exception as e:
        logger.exception(f"Failed to send email to {recipients}: {e}")
