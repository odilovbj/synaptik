"""Sends one message by SMTP, or writes it to a folder during development."""
import email.message, email.utils, pathlib, smtplib, ssl, time
from .config import Settings


def send(s: Settings, to: str, subject: str, text: str) -> str:
    m = email.message.EmailMessage()
    m["From"] = s.smtp_from or "Synaptik <synaptik@localhost>"
    m["To"], m["Subject"], m["Date"], m["Message-ID"] = to, subject.replace("\n", " "), email.utils.formatdate(), email.utils.make_msgid(domain="synaptik")
    m.set_content(text)
    if s.smtp_host:
        kind = smtplib.SMTP_SSL if s.smtp_tls == "ssl" else smtplib.SMTP
        with kind(s.smtp_host, s.smtp_port, timeout=20) as x:
            if s.smtp_tls == "starttls":
                x.starttls(context=ssl.create_default_context())
            if s.smtp_user:
                x.login(s.smtp_user, s.smtp_password)
            x.send_message(m)
        return "sent"
    if s.mail_dir:
        d = pathlib.Path(s.mail_dir)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{time.time_ns()}.eml").write_bytes(bytes(m))
        return "written to a folder"
    raise RuntimeError("E-mail is not set up on this server.")
