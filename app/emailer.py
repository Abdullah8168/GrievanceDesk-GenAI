"""Gmail integration (SMTP out, IMAP in) with conversation threading and abuse safeguards.

Threading: every outgoing complainant email carries "[GD-<id>]" in the subject and a Message-ID that is stored.
An incoming email is attached to an existing complaint (never a new ticket) if it matches, in order:
  1. a "[GD-<id>]" / "GD-<id>" tag in the subject,
  2. an In-Reply-To / References header pointing to one of our Message-IDs,
  3. the same sender having exactly one complaint in AWAITING_INFO.
Safeguards: ignore auto-replies (Auto-Submitted, X-Autoreply, Precedence bulk/list/junk), no-reply/daemon senders
and our own address; rate-limit inbound per sender and outbound per recipient; cap outbound mails per thread.
If EMAIL_ENABLED is false, mail is not sent but is recorded (simulation mode) so the workflow can still be demoed."""
import email
import imaplib
import logging
import re
import smtplib
import threading
import time
from datetime import datetime, timedelta, timezone
from email.header import decode_header
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr

from . import config, db

log = logging.getLogger(__name__)
TAG_RE = re.compile(r"\bGD-(\d+)\b", re.I)
NOREPLY_RE = re.compile(r"(no-?reply|do-?not-?reply|mailer-daemon|postmaster|bounce)", re.I)


def _hour_ago() -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(timespec="seconds")


def outbound_blocked(to: str, cid: int | None, kind: str) -> str | None:
    if not to or "@" not in to:
        return "no recipient"
    if config.EMAIL_USER and to.lower() == config.EMAIL_USER.lower():
        return "recipient is our own mailbox (loop guard)"
    if NOREPLY_RE.search(to):
        return "recipient is a no-reply/daemon address"
    if db.rate_count(f"out:{to.lower()}", _hour_ago()) >= config.MAX_OUTBOUND_PER_RECIPIENT_PER_HOUR:
        return "outbound rate limit for recipient"
    if cid and kind == "complainant":
        n = db.one("SELECT COUNT(*) n FROM messages WHERE complaint_id = ? AND direction = 'out' AND channel = 'email'",
                   (cid,))["n"]
        if n >= config.MAX_OUTBOUND_PER_THREAD:
            return "per-thread message cap reached"
    return None


def send_email(to: str, subject: str, body: str, cid: int | None = None, kind: str = "complainant") -> bool:
    """kind: 'complainant' (stored in the public thread) or 'staff' (internal notification)."""
    if cid and f"GD-{cid}" not in subject:
        subject = f"[GD-{cid}] {subject}"
    blocked = outbound_blocked(to, cid, kind)
    if blocked:
        db.audit(cid, "email", "email_blocked", {"to": to, "subject": subject, "reason": blocked})
        return False
    msg_id = make_msgid(domain="grievancedesk.local")
    last_in = db.one("SELECT message_id FROM messages WHERE complaint_id = ? AND direction = 'in' AND message_id != '' "
                     "ORDER BY id DESC LIMIT 1", (cid,)) if cid else None
    sent, mode = True, "simulated"
    if config.EMAIL_ENABLED and config.EMAIL_USER and config.EMAIL_PASS:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"], msg["Message-ID"] = config.EMAIL_USER, to, subject, msg_id
        msg["Auto-Submitted"] = "auto-generated"   # tells other systems not to auto-reply to us
        if last_in:
            msg["In-Reply-To"] = msg["References"] = last_in["message_id"]
        msg.set_content(body)
        try:
            with smtplib.SMTP_SSL(config.SMTP_HOST, 465, timeout=20) as s:
                s.login(config.EMAIL_USER, config.EMAIL_PASS)
                s.send_message(msg)
            mode = "sent"
        except Exception as e:  # noqa: BLE001
            sent, mode = False, f"failed: {str(e)[:150]}"
    db.rate_hit(f"out:{to.lower()}")
    if cid:
        db.add_message(cid, "out", "email", body, sender=config.EMAIL_USER or "grievancedesk", recipient=to,
                       subject=subject, message_id=msg_id, public=kind == "complainant")
    db.audit(cid, "email", f"email_{mode.split(':')[0]}", {"to": to, "subject": subject, "kind": kind,
                                                          **({"error": mode} if not sent else {})})
    return sent


# ----------------------------------------------------------------------------- inbound
def _decode(value: str | None) -> str:
    if not value:
        return ""
    out = []
    for part, enc in decode_header(value):
        out.append(part.decode(enc or "utf-8", errors="replace") if isinstance(part, bytes) else part)
    return "".join(out)


def _body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition")):
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", errors="replace")
        return ""
    payload = msg.get_payload(decode=True)
    return payload.decode(msg.get_content_charset() or "utf-8", errors="replace") if payload else ""


def strip_quoted(text: str) -> str:
    """Remove quoted previous messages so only the new reply text is kept."""
    lines = []
    for line in text.splitlines():
        if line.startswith(">") or re.match(r"^On .+ wrote:$", line.strip()) or line.strip() == "--":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def is_auto_reply(msg: email.message.Message, sender: str) -> str | None:
    auto = (msg.get("Auto-Submitted") or "no").lower()
    if auto != "no":
        return f"Auto-Submitted: {auto}"
    if msg.get("X-Autoreply") or msg.get("X-Autorespond") or msg.get("X-Auto-Response-Suppress"):
        return "auto-responder header"
    if (msg.get("Precedence") or "").lower() in {"bulk", "list", "junk", "auto_reply"}:
        return "Precedence bulk/list/junk"
    if NOREPLY_RE.search(sender):
        return "no-reply / daemon sender"
    if config.EMAIL_USER and sender.lower() == config.EMAIL_USER.lower():
        return "message from our own mailbox"
    return None


def match_complaint(subject: str, in_reply_to: str, references: str, sender: str) -> int | None:
    m = TAG_RE.search(subject or "")
    if m and db.one("SELECT id FROM complaints WHERE id = ?", (int(m.group(1)),)):
        return int(m.group(1))
    for ref in re.findall(r"<[^>]+>", f"{in_reply_to} {references}"):
        row = db.one("SELECT complaint_id FROM messages WHERE message_id = ?", (ref,))
        if row:
            return row["complaint_id"]
    waiting = db.query("SELECT id FROM complaints WHERE lower(sender_email) = ? AND status = 'AWAITING_INFO'",
                       (sender.lower(),))
    return waiting[0]["id"] if len(waiting) == 1 else None


def handle_inbound(msg: email.message.Message, on_new, on_reply) -> str:
    """Route one inbound email. Returns a short outcome string (used by tests and logs)."""
    name, sender = parseaddr(_decode(msg.get("From")))
    subject = _decode(msg.get("Subject"))
    reason = is_auto_reply(msg, sender)
    if reason:
        db.audit(None, "email", "inbound_ignored", {"from": sender, "subject": subject, "reason": reason})
        return f"ignored: {reason}"
    if db.rate_count(f"in:{sender.lower()}", _hour_ago()) >= config.MAX_INBOUND_PER_SENDER_PER_HOUR:
        db.audit(None, "email", "inbound_rate_limited", {"from": sender, "subject": subject})
        return "ignored: rate limit"
    db.rate_hit(f"in:{sender.lower()}")
    text = strip_quoted(_body(msg)) or subject
    cid = match_complaint(subject, msg.get("In-Reply-To", ""), msg.get("References", ""), sender)
    message_id = msg.get("Message-ID", "") or ""
    if cid:
        on_reply(cid=cid, text=text[:4000], sender=sender, message_id=message_id, channel="email")
        return f"reply:{cid}"
    cid = on_new(text=text[:4000], source="email", sender_name=name, sender_email=sender, message_id=message_id)
    return f"new:{cid}"


def poll_inbox_once(on_new, on_reply) -> int:
    n = 0
    with imaplib.IMAP4_SSL(config.IMAP_HOST) as imap:
        imap.login(config.EMAIL_USER, config.EMAIL_PASS)
        imap.select("INBOX")
        # new complaints must say "complaint" in the subject; replies carry our GD- tag
        ids = set()
        for crit in ('(UNSEEN SUBJECT "complaint")', '(UNSEEN SUBJECT "GD-")'):
            _, data = imap.search(None, crit)
            ids.update(data[0].split())
        for num in sorted(ids):
            _, msg_data = imap.fetch(num, "(RFC822)")
            log.info("inbound email: %s", handle_inbound(email.message_from_bytes(msg_data[0][1]), on_new, on_reply))
            imap.store(num, "+FLAGS", "\\Seen")
            n += 1
    return n


def start_inbox_poller(on_new, on_reply) -> None:
    if not (config.EMAIL_ENABLED and config.EMAIL_USER and config.EMAIL_PASS):
        log.info("inbox polling disabled (EMAIL_ENABLED=false or credentials missing)")
        return

    def loop():
        while True:
            try:
                poll_inbox_once(on_new, on_reply)
            except Exception as e:  # noqa: BLE001
                log.exception("inbox poll failed: %s", e)
            time.sleep(config.IMAP_POLL_SECONDS)

    threading.Thread(target=loop, daemon=True, name="imap-poller").start()
    log.info("polling inbox every %ss", config.IMAP_POLL_SECONDS)
