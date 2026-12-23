
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse

from allauth.socialaccount.models import SocialToken, SocialApp

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from django.utils import timezone
from datetime import datetime, timezone as dt_timezone

from Email_Reader.models import Email, Queries

import base64


def home(request):
    return render(request, "home.html")


def logout_view(request):
    logout(request)
    return redirect("/")


@login_required
def dashboard(request):
    emails = Email.objects.filter(
        received_for=request.user.email,
        is_hidden=False
    )
    return render(request, "dashboard.html", {"emails": emails})


def get_attachments(service, user_id, msg_id):
    message = service.users().messages().get(
        userId=user_id,
        id=msg_id,
        format='full'
    ).execute()

    parts = message['payload'].get('parts', [])

    for part in parts:
        if part.get('filename', '').lower().endswith('.pdf'):

            if 'data' in part['body']:
                data = part['body']['data']

            elif 'attachmentId' in part['body']:
                att_id = part['body']['attachmentId']

                att = service.users().messages().attachments().get(
                    userId=user_id,
                    messageId=msg_id,
                    id=att_id
                ).execute()

                data = att['data']

            else:
                continue

            file_data = base64.urlsafe_b64decode(
                data.encode('UTF-8')
            )

            return file_data

    return None


@login_required
def fetch_emails(request):

    token = SocialToken.objects.get(
        account__user=request.user,
        account__provider='google'
    )
    app = SocialApp.objects.get(provider='google')

    credentials = Credentials(
        token=token.token,
        refresh_token=token.token_secret,
        token_uri='https://oauth2.googleapis.com/token',
        client_id=app.client_id,
        client_secret=app.secret,
    )

    service = build('gmail', 'v1', credentials=credentials)

    now = timezone.now()
    start_of_month = now.replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    start_timestamp = int(start_of_month.timestamp())

    queries = Queries.objects.filter(
        received_for=request.user.email
    )

    default_queries = [
        {
            "subject": "", # THE EMAIL SUBJECT
            "sender": "" #SENDER EMAIL
        }
    ]

    for item in queries:
        default_queries.append({
            "subject": item.subject,
            "sender": item.sender
        })

    messages = []

    for item in default_queries:
        search_terms = []

        if item['subject']:
            search_terms.append(f"subject:{item['subject']}")

        if item['sender']:
            search_terms.append(f"from:{item['sender']}")

        if not search_terms:
            continue

        query = f"after:{start_timestamp} {' '.join(search_terms)}"

        gmail_request = service.users().messages().list(
            userId='me',
            q=query
        )

        while gmail_request is not None:
            response = gmail_request.execute()
            messages.extend(response.get('messages', []))
            gmail_request = service.users().messages().list_next(
                gmail_request, response
            )

    for msg in messages:

        if Email.objects.filter(
            gmail_id=msg['id'],
            received_for=request.user.email
        ).exists():
            continue

        msg_data = service.users().messages().get(
            userId='me',
            id=msg['id'],
            format='full'
        ).execute()

        timestamp_ms = int(msg_data['internalDate'])

        received_at = timezone.localtime(
            datetime.fromtimestamp(
                timestamp_ms / 1000.0,
                tz=dt_timezone.utc
            )
        )

        headers = msg_data.get('payload', {}).get('headers', [])

        subject = next(
            (h['value'] for h in headers if h['name'] == 'Subject'),
            'No Subject'
        )

        sender = next(
            (h['value'] for h in headers if h['name'] == 'From'),
            'Unknown sender'
        )

        email_url = f"https://mail.google.com/mail/u/0/#all/{msg['id']}"

        file_data = get_attachments(service, 'me', msg['id'])

        Email.objects.create(
            gmail_id=msg['id'],
            received_for=request.user.email,
            subject=subject,
            sender=sender,
            received_at=received_at,
            gmail_url=email_url,
            attachment=file_data
        )

    return redirect('dashboard')


@login_required
def view_pdf(request, email_id):
    email = get_object_or_404(
        Email,
        id=email_id,
        received_for=request.user.email
    )

    if not email.attachment:
        return HttpResponse("No PDF found.")

    response = HttpResponse(
        bytes(email.attachment),
        content_type='application/pdf'
    )

    response['Content-Disposition'] = 'inline'

    return response


@login_required
def button_click_view(request):
    if request.method == "POST":
        gmail_id = request.POST.get("gmail_id")

        Email.objects.filter(
            gmail_id=gmail_id,
            received_for=request.user.email
        ).update(is_hidden=True)

    return redirect("dashboard")


@login_required
def add_query(request):
    if request.method == "POST":
        subject = request.POST.get("subject", "")
        sender = request.POST.get("sender", "")

        Queries.objects.create(
            subject=subject,
            sender=sender,
            received_for=request.user.email
        )

    return redirect("dashboard")
